"""Unit tests for chunking, cleaning, fusion, citations, suggestions, embeddings and extraction.
Fixture text is invented for tests only."""
import os
import tempfile

import pytest

from app.rag.chunking import chunk_pages, count_tokens, is_heading
from app.rag.citations import NOT_FOUND, format_evidence, validate_answer
from app.rag.extraction import ExtractionError, clean_pages, extract_pdf
from app.rag.fusion import rrf
from app.rag.suggest import suggest_fields

PAGES = [
    {"page": 1, "text": "Department of Testing\nSample Guidelines\n\n1. Introduction\nThis is a test scheme used only in tests.\n\nPage 1", "ocr": False},
    {"page": 2, "text": "Department of Testing\nELIGIBILITY\nApplicant must be at least 18 years old.\nAnnual family income must not exceed Rs. 2,50,000.\n\nPage 2", "ocr": False},
    {"page": 3, "text": "Department of Testing\nDocuments Required:\nIncome certificate\nResidence proof\nApply at https://example.invalid/apply\n\nPage 3", "ocr": False},
]


def test_clean_removes_repeated_header_and_page_numbers():
    cleaned = clean_pages(PAGES)
    assert all("Department of Testing" not in p["text"] for p in cleaned)
    assert all("Page " not in p["text"] for p in cleaned)
    assert [p["page"] for p in cleaned] == [1, 2, 3]


def test_headings():
    assert is_heading("ELIGIBILITY") and is_heading("1. Introduction") and is_heading("Documents Required:")
    assert not is_heading("Applicant must be at least 18 years old.")


def test_chunks_keep_page_and_section():
    chunks = chunk_pages(clean_pages(PAGES))
    by_page = {c.page_number: c for c in chunks}
    assert by_page[2].section_title == "ELIGIBILITY"
    assert "2,50,000" in by_page[2].text
    assert by_page[3].section_title == "Documents Required"
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_long_page_splits_with_overlap_and_stays_on_page():
    text = "Rules\n" + " ".join(f"Sentence number {i} explains a detail." for i in range(400))
    chunks = chunk_pages([{"page": 7, "text": text}], target_tokens=200, overlap_tokens=40)
    assert len(chunks) > 3
    assert all(c.page_number == 7 for c in chunks)
    assert all(c.token_count <= 200 + 60 for c in chunks)
    first_tail = chunks[0].text.split()[-5:]
    assert " ".join(first_tail) in chunks[1].text


def test_table_rows_stay_together():
    rows = "\n".join(f"Row {i} | Category {i} | ₹{i * 1000}" for i in range(300))
    chunks = chunk_pages([{"page": 1, "text": rows}], target_tokens=150, overlap_tokens=0)
    for c in chunks:
        for line in c.text.splitlines():
            assert line.startswith("Row ") and "|" in line and "₹" in line


def test_count_tokens():
    assert count_tokens("one two three") == 4


def test_rrf_merges_and_dedupes():
    fused = rrf([["a", "b", "c"], ["c", "a", "d"]])
    assert [x for x, _ in fused][:2] == ["a", "c"]
    assert len(fused) == 4


PASSAGES = [{"chunk_id": "c1", "document_id": "d1", "document_version_id": "v1", "title": "Test Guidelines",
             "issuer": "Test Dept", "page": 2, "section": "ELIGIBILITY", "text": "Applicant must be 18.",
             "version_label": "v1", "publication_date": "2026-01-01", "url": None}]


def test_citation_validation_keeps_valid_markers():
    r = validate_answer("You must be 18 or older [S1].", PASSAGES)
    assert r["grounded"] and r["answer"] == "You must be 18 or older [1]."
    assert r["citations"][0]["page"] == 2


def test_citation_validation_rejects_uncited_and_invalid():
    assert validate_answer("You get ₹50,000.", PASSAGES)["grounded"] is False
    r = validate_answer("Made up [S9].", PASSAGES)
    assert r["grounded"] is False and r["answer"] == NOT_FOUND


def test_not_found_passthrough():
    assert validate_answer(NOT_FOUND, PASSAGES)["message"] == "NO_EVIDENCE"


def test_evidence_is_wrapped_as_untrusted_source():
    ev = format_evidence(PASSAGES)
    assert ev.startswith('<source id="S1">') and "page 2" in ev


def test_suggestions_find_sections_and_values():
    s = suggest_fields(clean_pages(PAGES))
    assert "eligibility" in s["sections"] and s["sections"]["eligibility"]["page"] == 2
    assert "required_documents" in s["sections"]
    assert any("2,50,000" in a["value"] for a in s["found"]["amounts"])
    assert s["found"]["urls"][0]["page"] == 3


def test_hash_embeddings_are_normalised_and_deterministic():
    from app.rag.embeddings import hash_embed
    a, b = hash_embed("income limit", 64), hash_embed("income limit", 64)
    assert a == b and abs(sum(x * x for x in a) - 1) < 1e-9


def _make_pdf(path: str, pages: list[str]) -> None:
    """Write a minimal valid PDF with one text line per page (no external libraries)."""
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", None]
    kids = []
    for i, text in enumerate(pages):
        page_id, content_id = 3 + 2 * i, 4 + 2 * i
        kids.append(f"{page_id} 0 R")
        stream = f"BT /F1 12 Tf 50 750 Td ({text}) Tj ET"
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content_id} 0 R "
                    f"/Resources << /Font << /F1 {3 + 2 * len(pages)} 0 R >> >> >>")
        objs.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(pages)} >>"
    objs.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out, offsets = "%PDF-1.4\n", []
    for n, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{n} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    with open(path, "w", encoding="latin-1") as f:
        f.write(out)


def test_extract_pdf_pages_and_scanned_page_warning():
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "t.pdf")
        long_line = "Applicant must be a resident and at least eighteen years old to apply here"
        _make_pdf(path, [long_line, ""])
        res = extract_pdf(path, min_chars=20)
        assert [p["page"] for p in res.pages] == [1, 2]
        assert "eighteen" in res.pages[0]["text"]
        assert any("Page 2" in w for w in res.warnings) or res.pages[1]["ocr"]


def test_extract_rejects_non_pdf():
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
        f.write(b"MZ\x90\x00 not a pdf")
    try:
        with pytest.raises(ExtractionError):
            extract_pdf(f.name)
    finally:
        os.unlink(f.name)
