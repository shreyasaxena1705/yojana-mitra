from fastapi import APIRouter, Request

from app.core import vocab
from app.core.config import settings
from app.core.i18n import request_lang
from app.core.responses import ok

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/vocab")
def get_vocab(request: Request, lang: str | None = None):
    return ok(vocab.all_vocab(request_lang(request, lang)))


@router.get("/status")
def status():
    """What is configured, so the UI can say so honestly instead of pretending."""
    return ok({"llm_configured": settings.llm_provider != "none" and bool(settings.llm_api_key and settings.llm_model),
               "embedding_provider": settings.embedding_provider,
               "semantic_embeddings": settings.embedding_provider != "local_hash",
               "email_configured": False, "max_upload_mb": settings.max_upload_mb})
