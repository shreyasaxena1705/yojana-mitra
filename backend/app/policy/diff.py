"""Deterministic comparison of two extracted document versions (spec §9).

Produces change candidates with old/new text, page references, a category and an impact
level. It can also *propose* a structured-rule edit when a number in an eligibility
passage changes and the active rule uses the old number. Nothing here publishes
anything: every candidate goes to human review.
"""
import difflib
import re
from dataclasses import dataclass, field

CATEGORY_KEYWORDS = [
    ("ELIGIBILITY", r"\b(eligib\w*|criteria|age|aged|years? old|income|resident|domicile|annual|exclusion|"
                    r"not eligible|ineligible|must be|should be|applicant)\b|पात्र|आयु|आय"),
    ("BENEFIT", r"(₹|\brs\.?|\binr\b|rupees|amount|assistance|benefit|instal+ment|subsidy|grant|stipend|"
                r"scholarship|per annum|per month)|लाभ|राशि"),
    ("DOCUMENTS", r"\b(document|certificate|proof|card|photograph|affidavit|copy of)\b|दस्तावेज|प्रमाण"),
    ("DATES", r"\b(last date|deadline|valid (till|until|from)|w\.e\.f|with effect|from \d|till \d|"
              r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4})\b|अंतिम तिथि"),
    ("PROCESS", r"\b(apply|application|portal|submit|procedure|process|register|registration|online|offline|"
                r"verification|sanction)\b|आवेदन"),
    ("CONTACT_LINK", r"(https?://|www\.|helpline|toll[- ]free|e-?mail|phone|contact)"),
]
_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d+(?:\.\d+)?)(?![\w])")
_UNIT_SPLIT = re.compile(r"\n\s*\n|(?<=[.;।])\s+(?=[A-Z0-9(•\-ऀ-ॿ])")


@dataclass
class Unit:
    text: str
    page: int
    norm: str = field(init=False)

    def __post_init__(self):
        self.norm = re.sub(r"\s+", " ", self.text.lower()).strip()


_ABBR = re.compile(r"\b(Rs|No|Nos|Sr|Dr|Mr|Mrs|Smt|Shri|Govt|Dept|viz|etc|e\.g|i\.e|w\.e\.f)\.\s+", re.I)
_JOIN = "\u2060"  # word joiner: not whitespace, so the sentence splitter ignores it


def units_from_pages(pages: list[dict]) -> list[Unit]:
    """Comparable units: each heading on its own, then sentences/paragraphs, with page numbers."""
    from app.rag.chunking import is_heading
    units: list[Unit] = []
    for p in pages:
        blocks: list[str] = []
        buf: list[str] = []
        for line in p.get("text", "").splitlines():
            if not line.strip() or is_heading(line):
                if buf:
                    blocks.append("\n".join(buf))
                    buf = []
                if line.strip():
                    blocks.append(line.strip())
            else:
                buf.append(line)
        if buf:
            blocks.append("\n".join(buf))
        for block in blocks:
            text = _ABBR.sub(lambda m: m.group(1) + "." + _JOIN, block)
            for piece in _UNIT_SPLIT.split(text):
                piece = re.sub(r"\s+", " ", piece.replace(_JOIN, " ")).strip()
                if len(piece) >= 3:
                    units.append(Unit(piece, p["page"]))
    return units


def numbers(text: str) -> list[float]:
    return [float(n.replace(",", "")) for n in _NUM.findall(text)]


def categorize(text: str) -> str:
    low = text.lower()
    for cat, pattern in CATEGORY_KEYWORDS:
        if re.search(pattern, low):
            return cat
    return "OTHER"


def impact(category: str, old: str, new: str) -> str:
    if numbers(old) != numbers(new):
        return "HIGH" if category in ("ELIGIBILITY", "BENEFIT") else "MEDIUM"
    if category in ("ELIGIBILITY", "BENEFIT"):
        return "MEDIUM" if (not old or not new) else "LOW"
    if category in ("DOCUMENTS", "DATES", "PROCESS"):
        return "MEDIUM" if (not old or not new) else "LOW"
    return "LOW"


def _ref(units: list[Unit]) -> str | None:
    pages = sorted({u.page for u in units})
    if not pages:
        return None
    return f"p{pages[0]}" if len(pages) == 1 else f"p{pages[0]}-{pages[-1]}"


def _wording_only(old: str, new: str) -> bool:
    a, b = re.sub(r"[^\w\s]", "", old.lower()).split(), re.sub(r"[^\w\s]", "", new.lower()).split()
    return a == b


def compare(old_pages: list[dict], new_pages: list[dict]) -> list[dict]:
    old_u, new_u = units_from_pages(old_pages), units_from_pages(new_pages)
    sm = difflib.SequenceMatcher(a=[u.norm for u in old_u], b=[u.norm for u in new_u], autojunk=False)
    changes = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        olds, news = old_u[i1:i2], new_u[j1:j2]
        old_text = " ".join(u.text for u in olds)
        new_text = " ".join(u.text for u in news)
        if old_text and new_text and _wording_only(old_text, new_text):
            continue  # punctuation/case only
        category = categorize(f"{old_text} {new_text}")
        level = impact(category, old_text, new_text)
        if tag == "replace":
            kind = "changed"
        elif tag == "delete":
            kind = "removed"
        else:
            kind = "added"
        summary = f"{category.replace('_', ' ').title()} text {kind}"
        on, nn = numbers(old_text), numbers(new_text)
        if on != nn and on and nn:
            summary += f" (numbers {', '.join(_fmt(x) for x in on[:4])} → {', '.join(_fmt(x) for x in nn[:4])})"
        changes.append({
            "change_type": category, "summary": summary, "old_text": old_text or None, "new_text": new_text or None,
            "old_source_ref": _ref(olds), "new_source_ref": _ref(news), "impact_level": level,
        })
    return changes


def _fmt(x: float) -> str:
    return f"{int(x):,}" if x == int(x) else str(x)


_FIELD_HINTS = {"age_years": r"\b(age|aged|years? old|year)\b|आयु",
                "annual_family_income": r"(income|₹|\brs\.?|rupees|lakh)|आय"}


def propose_rule_change(change: dict, active_rule: dict | None) -> dict | None:
    """If a number used by the active rule changed in an eligibility passage, propose the
    same rule with the new number. Returned rule is a suggestion for the reviewer."""
    if not active_rule or change["change_type"] != "ELIGIBILITY":
        return None
    old_text, new_text = change.get("old_text") or "", change.get("new_text") or ""
    old_nums, new_nums = numbers(old_text), numbers(new_text)
    if not old_nums or not new_nums or len(old_nums) != len(new_nums):
        return None
    mapping = {o: n for o, n in zip(old_nums, new_nums) if o != n}
    if not mapping:
        return None
    edits: list[dict] = []

    def walk(node: dict) -> dict:
        node = dict(node)
        if "conditions" in node:
            node["conditions"] = [walk(c) for c in node["conditions"]]
            return node
        fld = node.get("field")
        hint = _FIELD_HINTS.get(fld)
        if not hint or not re.search(hint, (old_text + " " + new_text).lower()):
            return node
        val = node.get("value")
        if isinstance(val, (int, float)) and not isinstance(val, bool) and float(val) in mapping:
            new_val = mapping[float(val)]
            new_val = int(new_val) if new_val == int(new_val) else new_val
            edits.append({"condition_id": node.get("id"), "field": fld, "old_value": val, "new_value": new_val})
            node["value"] = new_val
            node["source_ref"] = change.get("new_source_ref") or node.get("source_ref")
        elif isinstance(val, list) and len(val) == 2 and all(isinstance(x, (int, float)) for x in val):
            if any(float(x) in mapping for x in val):
                new_val = [mapping.get(float(x), x) for x in val]
                new_val = [int(x) if x == int(x) else x for x in new_val]
                edits.append({"condition_id": node.get("id"), "field": fld, "old_value": val, "new_value": new_val})
                node["value"] = new_val
        return node

    proposed = walk(active_rule)
    if not edits:
        return None
    proposed.pop("rule_version", None)
    return {"edits": edits, "rule_json": proposed,
            "note": "Suggested automatically from changed numbers. A reviewer must confirm against the source."}
