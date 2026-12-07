"""Document ingestion as a LangGraph state machine (spec §7.2, §12.4).

extract -> clean -> chunk -> embed -> index -> suggest -> compare -> review
Each node is a plain function so it can be unit-tested; the graph adds ordered,
observable stages. The pipeline ends in NEEDS_REVIEW: a human must approve the version
before any citizen-facing answer can use it.
"""
import logging
from typing import Any, Callable, TypedDict

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Document, DocumentChunk, DocumentVersion
from app.rag.chunking import chunk_pages
from app.rag.embeddings import embed_texts, model_name
from app.rag.extraction import ExtractionError, clean_pages, extract_pdf
from app.rag.suggest import suggest_fields

log = logging.getLogger("yojana.ingest")


class IngestState(TypedDict, total=False):
    version_id: Any
    raw_pages: list[dict]
    pages: list[dict]
    chunks: list
    vectors: list
    warnings: list[str]


def build_nodes(db: Session, step: Callable[[str], None]) -> list[tuple[str, Callable[[IngestState], dict]]]:
    def version(state) -> DocumentVersion:
        return db.get(DocumentVersion, state["version_id"])

    def extract(state):
        step("EXTRACT")
        v = version(state)
        v.extraction_status = "PROCESSING"
        db.commit()
        res = extract_pdf(v.file_path, settings.ocr_min_chars_per_page)
        if not any(p["text"].strip() for p in res.pages):
            raise ExtractionError("No text could be extracted from any page (scanned PDF without OCR?).")
        return {"raw_pages": res.pages, "warnings": res.warnings}

    def clean(state):
        step("CLEAN")
        return {"pages": clean_pages(state["raw_pages"])}

    def chunk(state):
        step("CHUNK")
        chunks = chunk_pages(state["pages"], settings.chunk_target_tokens, settings.chunk_overlap_tokens)
        if not chunks:
            raise ExtractionError("Document produced no text chunks.")
        return {"chunks": chunks}

    def embed(state):
        step("EMBED")
        texts = [(f"{c.section_title}\n{c.text}" if c.section_title else c.text) for c in state["chunks"]]
        vectors: list = []
        for i in range(0, len(texts), 64):
            vectors.extend(embed_texts(texts[i:i + 64]))
        return {"vectors": vectors}

    def index(state):
        step("INDEX")
        v = version(state)
        doc = db.get(Document, v.document_id)
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_version_id == v.id))  # idempotent retry
        emb_model = model_name()
        for c, vec in zip(state["chunks"], state["vectors"]):
            db.add(DocumentChunk(document_version_id=v.id, scheme_id=doc.scheme_id, chunk_index=c.chunk_index,
                                 text=c.text, page_number=c.page_number, page_end=c.page_number,
                                 section_title=c.section_title, token_count=c.token_count, is_ocr=c.is_ocr,
                                 embedding=vec, embedding_model=emb_model))
        v.page_count = len(state["pages"])
        v.extracted_pages = state["pages"]
        db.commit()
        return {}

    def suggest(state):
        step("SUGGEST")
        v = version(state)
        s = suggest_fields(state["pages"])
        v.suggested_fields = s
        ocr_pages = [p["page"] for p in state["raw_pages"] if p.get("ocr")]
        warnings = list(state.get("warnings", [])) + s["warnings"]
        if ocr_pages:
            warnings.append(f"OCR was used on page(s) {ocr_pages}; check numbers and names carefully.")
        v.warnings = warnings
        db.commit()
        return {"warnings": warnings}

    def compare(state):
        step("COMPARE")
        from app.workflows.policy_change_graph import detect_changes
        detect_changes(db, state["version_id"])
        return {}

    def review(state):
        step("REVIEW")
        v = version(state)
        v.extraction_status = "NEEDS_REVIEW"
        db.commit()
        return {}

    return [("extract", extract), ("clean", clean), ("chunk", chunk), ("embed", embed), ("index", index),
            ("suggest", suggest), ("compare", compare), ("review", review)]


def run_document_ingestion(db: Session, version_id, step: Callable[[str], None]) -> IngestState:
    nodes = build_nodes(db, step)
    state: IngestState = {"version_id": version_id}
    try:
        from langgraph.graph import END, START, StateGraph
    except ImportError:  # keeps the pipeline usable if langgraph is missing; logged loudly
        log.warning("langgraph not installed; running ingestion nodes sequentially")
        for _, fn in nodes:
            state.update(fn(state) or {})
        return state

    graph = StateGraph(IngestState)
    for name, fn in nodes:
        graph.add_node(name, fn)
    graph.add_edge(START, nodes[0][0])
    for (a, _), (b, _) in zip(nodes, nodes[1:]):
        graph.add_edge(a, b)
    graph.add_edge(nodes[-1][0], END)
    return graph.compile().invoke(state)
