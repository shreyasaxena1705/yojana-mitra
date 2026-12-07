"""PDF text extraction with per-page OCR fallback (spec §7.2 steps 3–5).

PyMuPDF is the primary extractor. If it is not installed, pypdf is used (no OCR in that
case, and pages needing OCR are reported as warnings, never silently skipped).
"""
import logging
import re
from collections import Counter
from dataclasses import dataclass, field

log = logging.getLogger("yojana.extract")

PDF_MAGIC = b"%PDF-"


class ExtractionError(Exception):
    pass


@dataclass
class ExtractResult:
    pages: list[dict]  # [{"page": 1, "text": "...", "ocr": False}]
    warnings: list[str] = field(default_factory=list)
    extractor: str = ""


def is_pdf(head: bytes) -> bool:
    return head.startswith(PDF_MAGIC)


def _ocr_available() -> bool:
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _ocr_page_pymupdf(page, lang: str) -> str:
    import io

    import pytesseract
    from PIL import Image
    pix = page.get_pixmap(dpi=300)
    img = Image.open(io.BytesIO(pix.tobytes("png")))
    return pytesseract.image_to_string(img, lang=lang)


def _ocr_langs() -> str:
    try:
        import pytesseract
        langs = set(pytesseract.get_languages(config=""))
        return "+".join(x for x in ("eng", "hin") if x in langs) or "eng"
    except Exception:
        return "eng"


def extract_pdf(path: str, min_chars: int = 40) -> ExtractResult:
    with open(path, "rb") as fh:
        if not is_pdf(fh.read(5)):
            raise ExtractionError("File is not a PDF.")
    try:
        import fitz  # PyMuPDF
    except ImportError:
        fitz = None

    warnings: list[str] = []
    pages: list[dict] = []
    if fitz is not None:
        try:
            doc = fitz.open(path)
        except Exception as e:
            raise ExtractionError(f"Could not open PDF: {e}") from e
        if doc.needs_pass:
            raise ExtractionError("PDF is password protected.")
        ocr_ok, lang = None, None
        for i, page in enumerate(doc, start=1):
            text = page.get_text("text") or ""
            used_ocr = False
            if len(text.strip()) < min_chars:
                if ocr_ok is None:
                    ocr_ok = _ocr_available()
                    lang = _ocr_langs() if ocr_ok else None
                if ocr_ok:
                    try:
                        text, used_ocr = _ocr_page_pymupdf(page, lang), True
                    except Exception as e:
                        warnings.append(f"Page {i}: OCR failed ({e}).")
                else:
                    warnings.append(f"Page {i}: little or no text found and OCR is not available.")
            pages.append({"page": i, "text": text, "ocr": used_ocr})
        return ExtractResult(pages, warnings, "pymupdf")

    from pypdf import PdfReader
    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise ExtractionError("PDF is password protected.")
        for i, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if len(text.strip()) < min_chars:
                warnings.append(f"Page {i}: little or no text found; install PyMuPDF + Tesseract for OCR.")
            pages.append({"page": i, "text": text, "ocr": False})
    except ExtractionError:
        raise
    except Exception as e:
        raise ExtractionError(f"Could not read PDF: {e}") from e
    return ExtractResult(pages, warnings, "pypdf")


_WS = re.compile(r"[ \t ]+")
_PAGE_NUM = re.compile(r"^\s*(page\s*)?\d+\s*(of\s*\d+)?\s*$", re.I)


def clean_pages(pages: list[dict]) -> list[dict]:
    """Normalise whitespace and drop header/footer lines repeated on most pages.
    Page mapping is preserved: output has the same page numbers."""
    split = [[_WS.sub(" ", ln).strip() for ln in p["text"].splitlines()] for p in pages]
    edge_counts: Counter = Counter()
    for lines in split:
        non_empty = [ln for ln in lines if ln]
        for ln in set(non_empty[:2] + non_empty[-2:]):
            edge_counts[ln] += 1
    threshold = max(3, int(0.6 * len(pages)))
    repeated = {ln for ln, c in edge_counts.items() if c >= threshold and len(ln) < 120}
    out = []
    for p, lines in zip(pages, split):
        kept = [ln for ln in lines if ln not in repeated and not _PAGE_NUM.match(ln)]
        text = "\n".join(kept)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        out.append({**p, "text": text})
    return out
