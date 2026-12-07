"""Heading-aware chunking that never crosses a page, so every chunk has one exact page
number for citations (spec §7.3). Section headings carry across pages."""
import math
import re
from dataclasses import dataclass

_HEADING = re.compile(
    r"^(\d+(\.\d+)*[.)]?\s+\S.{0,90}|[A-Z][A-Z0-9 ,&/()\-]{3,80}|(Annexure|Chapter|Section|Part)\b.{0,80})$")
_SENT = re.compile(r"(?<=[.!?।])\s+")


def count_tokens(text: str) -> int:
    """Approximation (~1.33 tokens per word). Close enough for chunk sizing."""
    return math.ceil(len(text.split()) * 1.33)


def is_heading(line: str) -> bool:
    line = line.strip()
    if not line or len(line) > 100 or line.endswith((".", ",", ";")):
        return False
    return bool(_HEADING.match(line)) or (line.endswith(":") and len(line.split()) <= 8)


@dataclass
class Chunk:
    chunk_index: int
    text: str
    page_number: int
    section_title: str | None
    token_count: int
    is_ocr: bool


def _blocks(text: str) -> list[tuple[str, str]]:
    """Split page text into ("heading"|"para", text) blocks; lists and table rows stay together."""
    out: list[tuple[str, str]] = []
    para: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            if para:
                out.append(("para", "\n".join(para)))
                para = []
        elif is_heading(line):
            if para:
                out.append(("para", "\n".join(para)))
                para = []
            out.append(("heading", line.strip().rstrip(":")))
        else:
            para.append(line)
    if para:
        out.append(("para", "\n".join(para)))
    return out


def _split_long(text: str, max_tokens: int) -> list[str]:
    if count_tokens(text) <= max_tokens:
        return [text]
    pieces, cur = [], ""
    for sent in _SENT.split(text):
        cand = f"{cur} {sent}".strip()
        if cur and count_tokens(cand) > max_tokens:
            pieces.append(cur)
            cur = sent
        else:
            cur = cand
    if cur:
        pieces.append(cur)
    final = []
    step = max(1, int(max_tokens / 1.33))
    for p in pieces:
        if count_tokens(p) <= max_tokens:
            final.append(p)
            continue
        if "\n" in p:  # table-like text: split on line boundaries so rows stay whole
            cur: list[str] = []
            for line in p.splitlines():
                if cur and count_tokens("\n".join(cur + [line])) > max_tokens:
                    final.append("\n".join(cur))
                    cur = []
                cur.append(line)
            if cur:
                final.append("\n".join(cur))
            continue
        words = p.split()  # one huge sentence: hard split by words
        final.extend(" ".join(words[i:i + step]) for i in range(0, len(words), step))
    return final


def _tail(text: str, tokens: int) -> str:
    words = text.split()
    keep = int(tokens / 1.33)
    return " ".join(words[-keep:]) if keep and len(words) > keep else ""


def chunk_pages(pages: list[dict], target_tokens: int = 650, overlap_tokens: int = 100) -> list[Chunk]:
    chunks: list[Chunk] = []
    section: str | None = None
    for page in pages:
        buf: list[str] = []
        prev_tail = ""

        def flush():
            nonlocal buf, prev_tail
            body = "\n\n".join(buf).strip()
            if body:
                text = f"{prev_tail}\n\n{body}".strip() if prev_tail else body
                chunks.append(Chunk(len(chunks), text, page["page"], section, count_tokens(text), page.get("ocr", False)))
                prev_tail = _tail(body, overlap_tokens)
            buf = []

        for kind, text in _blocks(page.get("text", "")):
            if kind == "heading":
                flush()
                prev_tail = ""  # do not carry overlap across sections
                section = text[:500]
                continue
            for piece in _split_long(text, target_tokens):
                if buf and count_tokens("\n\n".join(buf + [piece])) > target_tokens:
                    flush()
                buf.append(piece)
        flush()
    return chunks
