"""Evidence formatting and citation validation (spec §8.4–8.5).

The model is given numbered sources [S1]..[Sn] and must cite them inline. After
generation we keep only markers that point at supplied sources. An answer with no valid
citation is replaced by the standard "not found" message, because an uncited claim
cannot be checked against an official document.
"""
import re

NOT_FOUND = "I could not find this information in the approved sources available to me."
_MARK = re.compile(r"\[S(\d{1,2})\]")


def format_evidence(passages: list[dict]) -> str:
    blocks = []
    for i, p in enumerate(passages, start=1):
        head = f"[S{i}] {p['title']} — {p['issuer']}"
        if p.get("version_label") or p.get("publication_date"):
            head += f" (version {p.get('version_label') or '-'}, published {p.get('publication_date') or 'date not stated'})"
        if p.get("page"):
            head += f", page {p['page']}"
        if p.get("section"):
            head += f", section: {p['section']}"
        blocks.append(f"<source id=\"S{i}\">\n{head}\n{p['text']}\n</source>")
    return "\n\n".join(blocks)


def _quote(text: str, max_words: int = 40) -> str:
    words = text.split()
    return " ".join(words[:max_words]) + (" …" if len(words) > max_words else "")


def to_citation(p: dict) -> dict:
    return {"document_id": p["document_id"], "document_version_id": p["document_version_id"],
            "chunk_id": p["chunk_id"], "title": p["title"], "issuer": p["issuer"],
            "version_label": p.get("version_label"), "publication_date": p.get("publication_date"),
            "page": p.get("page"), "section": p.get("section"), "quote": _quote(p["text"]), "url": p.get("url")}


def validate_answer(answer: str, passages: list[dict]) -> dict:
    """Return {"answer", "citations", "grounded", "message"}."""
    text = (answer or "").strip()
    if not text or NOT_FOUND.lower() in text.lower():
        return {"answer": NOT_FOUND, "citations": [], "grounded": False, "message": "NO_EVIDENCE"}
    used: list[int] = []

    def keep(m: re.Match) -> str:
        n = int(m.group(1))
        if 1 <= n <= len(passages):
            if n not in used:
                used.append(n)
            return f"[{used.index(n) + 1}]"
        return ""  # drop markers that point at nothing
    cleaned = _MARK.sub(keep, text).strip()
    if not used:
        return {"answer": NOT_FOUND, "citations": [], "grounded": False, "message": "UNCITED_ANSWER_REJECTED"}
    return {"answer": cleaned, "citations": [to_citation(passages[n - 1]) for n in used], "grounded": True,
            "message": None}
