"""Suggested scheme fields for the extraction-review screen (spec §3.3).

Plain pattern matching, with page references and warnings. Suggestions are only shown
to an admin, who decides what to copy into the scheme record; nothing is auto-applied.
"""
import re

from app.rag.chunking import is_heading

SECTION_KEYS = {
    "eligibility": r"eligib|who can apply|criteria|पात्रता",
    "benefits": r"benefit|assistance|financial aid|लाभ|सहायता",
    "required_documents": r"document|आवश्यक दस्तावेज|दस्तावेज़",
    "application_steps": r"how to apply|application procedure|apply|procedure|आवेदन",
}
_URL = re.compile(r"https?://[^\s)>\]]+|www\.[^\s)>\]]+")
_AMOUNT = re.compile(r"(₹|rs\.?|inr)\s?[\d,]+(\.\d+)?(\s?(lakh|crore))?|[\d,]+\s?(lakh|crore)", re.I)
_AGE = re.compile(r"\b(\d{1,2})\s*(years?|yrs?)\b|\bage[^.\n]{0,40}?\b(\d{1,2})\b|(\d{1,2})\s*वर्ष", re.I)


def suggest_fields(pages: list[dict]) -> dict:
    sections: dict[str, dict] = {}
    current: str | None = None
    for p in pages:
        for line in p.get("text", "").splitlines():
            s = line.strip()
            if not s:
                continue
            if is_heading(s):
                current = next((k for k, pat in SECTION_KEYS.items() if re.search(pat, s, re.I)), None)
                if current and current not in sections:
                    sections[current] = {"heading": s, "page": p["page"], "lines": []}
                continue
            if current and current in sections and len(sections[current]["lines"]) < 40:
                sections[current]["lines"].append(s)

    found = {"urls": [], "amounts": [], "ages": []}
    for p in pages:
        text = p.get("text", "")
        for m in _URL.finditer(text):
            found["urls"].append({"value": m.group(0).rstrip(".,;"), "page": p["page"]})
        for m in _AMOUNT.finditer(text):
            found["amounts"].append({"value": m.group(0).strip(), "page": p["page"]})
        for m in _AGE.finditer(text):
            found["ages"].append({"value": m.group(0).strip(), "page": p["page"]})
    for k in found:
        seen, uniq = set(), []
        for item in found[k]:
            key = (item["value"].lower(), item["page"])
            if key not in seen:
                seen.add(key)
                uniq.append(item)
        found[k] = uniq[:30]

    warnings = []
    for key in SECTION_KEYS:
        if key not in sections:
            warnings.append(f"No '{key.replace('_', ' ')}' section heading found; check the document manually.")
    return {"sections": {k: {"heading": v["heading"], "page": v["page"], "text": "\n".join(v["lines"])}
                         for k, v in sections.items()},
            "found": found, "warnings": warnings,
            "note": "Automatic suggestions. Verify every value against the original document before use."}
