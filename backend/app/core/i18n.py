"""Language resolution helpers for bilingual (English / Hindi) API responses."""
from fastapi import Request

SUPPORTED_LANGS = ("en", "hi")


def normalize_lang(val: str | None) -> str:
    if not val:
        return "en"
    v = val.strip().lower()
    if v.startswith("hi"):
        return "hi"
    return "en"


def request_lang(request: Request, lang: str | None = None, user=None) -> str:
    """Resolve response language: explicit ?lang= > Accept-Language header > user preference > 'en'."""
    if lang:
        return normalize_lang(lang)
    header = request.headers.get("accept-language")
    if header:
        primary = header.split(",")[0].split(";")[0].strip()
        if primary.lower().startswith(("hi", "en")):
            return normalize_lang(primary)
    if user is not None:
        return normalize_lang(getattr(user, "preferred_language", None))
    return "en"
