# Document ingestion and RAG

**Ingestion** (LangGraph, `workflows/document_ingestion_graph.py`), one job per document version:
1. Upload: PDF extension + `%PDF-` magic bytes, size ≤ `MAX_UPLOAD_MB`, SHA-256, stored read-only outside the web root.
2. Extract with PyMuPDF; pages under `OCR_MIN_CHARS_PER_PAGE` characters are OCR'd (Tesseract eng+hin) and flagged.
3. Clean: whitespace, page numbers, headers/footers repeated on ≥60% of pages. Page numbers preserved.
4. Chunk: headings first, then paragraphs, ~650 tokens, ~100 overlap; **never crosses a page**; tables split on row boundaries.
5. Embed (one configured model; name stored per chunk) and index (pgvector + tsvector).
6. Suggest scheme fields (sections, amounts, ages, URLs with pages) for the review screen.
7. Compare with the current approved version → policy change candidates.
8. Status NEEDS_REVIEW. Only after an admin approves does the version become `current_version_id`.

Failures set the job and version to FAILED with the step and message; **Reprocess** is idempotent.

**Answering** (`services/chat_service.py`): retrieve top 12 vector + 12 keyword (OR query) candidates **from
approved current versions only**, fuse with Reciprocal Rank Fusion, keep top 5, send to the LLM with the spec
§8.4 system prompt (document text wrapped as untrusted `<source>` blocks), temperature 0. The answer must cite
`[S1]…`; invalid markers are dropped and an answer with no valid citation is replaced with *"I could not find this
information in the approved sources available to me."* No reranker is configured (spec: only if available).

Not done yet: the 50–100 question evaluation set (spec §15.3) needs real approved documents; see PROJECT_PROGRESS.md.
