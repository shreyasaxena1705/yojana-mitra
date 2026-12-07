"""Embedding providers. One fixed model per deployment; its name is stored on every chunk.

local_hash is a deterministic hashed bag-of-words vector. It needs no API key and keeps
the pipeline runnable offline, but it is lexical, not semantic. Use a real embedding
model (EMBEDDING_PROVIDER=openai) for the pilot's retrieval-quality evaluation.
"""
import hashlib
import math
import re

_TOKEN = re.compile(r"[\wऀ-ॿ]+", re.UNICODE)


class EmbeddingError(RuntimeError):
    pass


def model_name() -> str:
    from app.core.config import settings
    if settings.embedding_provider == "local_hash":
        return f"local-hash-v1-{settings.embedding_dim}"
    return f"{settings.embedding_provider}:{settings.embedding_model}"


def hash_embed(text: str, dim: int) -> list[float]:
    vec = [0.0] * dim
    words = [w.lower() for w in _TOKEN.findall(text)]
    feats = words + [f"{a} {b}" for a, b in zip(words, words[1:])]
    for f in feats:
        h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
        vec[h % dim] += 1.0 if (h >> 63) & 1 else -1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def embed_texts(texts: list[str]) -> list[list[float]]:
    from app.core.config import settings
    if not texts:
        return []
    provider = settings.embedding_provider
    if provider == "local_hash":
        return [hash_embed(t, settings.embedding_dim) for t in texts]
    if provider == "openai":
        if not settings.embedding_api_key:
            raise EmbeddingError("EMBEDDING_API_KEY is not set.")
        from langchain_openai import OpenAIEmbeddings
        kwargs = {"model": settings.embedding_model, "api_key": settings.embedding_api_key}
        if settings.embedding_model.startswith("text-embedding-3"):
            kwargs["dimensions"] = settings.embedding_dim
        if settings.llm_base_url and settings.llm_provider == "openai":
            kwargs["base_url"] = settings.llm_base_url
        vectors = OpenAIEmbeddings(**kwargs).embed_documents(texts)
    else:
        raise EmbeddingError(f"Unsupported EMBEDDING_PROVIDER '{provider}'.")
    if any(len(v) != settings.embedding_dim for v in vectors):
        raise EmbeddingError(f"Embedding size does not match EMBEDDING_DIM={settings.embedding_dim}.")
    return vectors


def embed_query(text: str) -> list[float]:
    return embed_texts([text])[0]
