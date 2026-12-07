"""Hybrid retrieval over approved, current document versions only (spec §8.2)."""
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Document, DocumentChunk, DocumentVersion
from app.rag.embeddings import embed_query
from app.rag.fusion import rrf


_STOP = {"the", "and", "for", "what", "which", "who", "how", "are", "is", "this", "that", "with", "from", "can",
         "does", "do", "will", "about", "scheme", "yojana", "please", "tell", "me", "my", "kya", "hai", "ke", "ki"}


def keyword_terms(question: str) -> list[str]:
    """Word tokens for an OR keyword query. Only [\\w] characters survive, so input is safe for to_tsquery."""
    words = [w.lower() for w in re.findall(r"[\w\u0900-\u097F]+", question)]
    out = []
    for w in words:
        w = w.replace("_", "")
        if len(w) > 2 and w not in _STOP and w not in out:
            out.append(w)
    return out[:12]


def _approved_filter(stmt, scheme_id):
    stmt = (stmt.join(DocumentVersion, DocumentChunk.document_version_id == DocumentVersion.id)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(DocumentVersion.approval_status == "APPROVED",
                   Document.current_version_id == DocumentVersion.id,  # current approved version only
                   Document.status == "ACTIVE"))
    if scheme_id:
        stmt = stmt.where(DocumentChunk.scheme_id == scheme_id)
    return stmt


def retrieve(db: Session, question: str, scheme_id=None, k: int | None = None, final_k: int | None = None) -> list[dict]:
    k = k or settings.retrieval_top_k
    final_k = final_k or settings.answer_context_k

    vec = embed_query(question)
    vector_ids = [str(x) for x in db.scalars(
        _approved_filter(select(DocumentChunk.id), scheme_id)
        .where(DocumentChunk.embedding.is_not(None))
        .order_by(DocumentChunk.embedding.cosine_distance(vec)).limit(k))]

    terms = keyword_terms(question)
    keyword_ids: list[str] = []
    if terms:
        tsq = func.to_tsquery("simple", " | ".join(terms))
        keyword_ids = [str(x) for x in db.scalars(
            _approved_filter(select(DocumentChunk.id), scheme_id)
            .where(DocumentChunk.tsv.op("@@")(tsq))
            .order_by(func.ts_rank_cd(DocumentChunk.tsv, tsq).desc()).limit(k))]

    fused = rrf([vector_ids, keyword_ids], limit=final_k)
    if not fused:
        return []
    ids = [cid for cid, _ in fused]
    rows = db.execute(
        select(DocumentChunk, DocumentVersion, Document)
        .join(DocumentVersion, DocumentChunk.document_version_id == DocumentVersion.id)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(DocumentChunk.id.in_(ids))
    ).all()
    by_id = {str(c.id): (c, v, d) for c, v, d in rows}
    out = []
    for cid, score in fused:
        if cid not in by_id:
            continue
        c, v, d = by_id[cid]
        out.append({
            "chunk_id": cid, "document_id": str(d.id), "document_version_id": str(v.id), "title": d.title,
            "issuer": d.issuer, "version_label": v.version_label,
            "publication_date": v.publication_date.isoformat() if v.publication_date else None,
            "page": c.page_number, "section": c.section_title, "text": c.text,
            "url": v.source_url or d.official_url, "score": round(score, 5),
            "scheme_id": str(c.scheme_id) if c.scheme_id else None,
        })
    return out
