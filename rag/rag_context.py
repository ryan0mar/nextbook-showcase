"""
RAG (Retrieval-Augmented Generation) context builder.

Chunks book text into semantic pieces and retrieves only the most relevant
chunks using Gemini embeddings with cosine similarity.

Showcase note: without GOOGLE_API_KEY/GEMINI_API_KEY the original returned no
context. Here it falls back to a small local embedder (hashed character
trigrams) so the demo runs offline. Retrieval quality is lower than Gemini's.

Benefits over raw text injection:
1. Only relevant content reaches the LLM (better quality)
2. Less raw textbook content is sent externally (data minimization)
3. Token usage is more efficient (smaller, focused contexts)
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

_CACHE_DIR = Path(os.getenv("RAG_CACHE_DIR", ".rag_cache"))
_LOCAL_DIM = 768
_CHUNK_SIZE = 800
_CHUNK_OVERLAP = 150
_MAX_RESULTS = 8


def _chunk_text(text: str, chunk_size: int = _CHUNK_SIZE, overlap: int = _CHUNK_OVERLAP) -> list[str]:
    """Split text into overlapping chunks at paragraph boundaries."""
    if not text or len(text) < chunk_size // 2:
        return [text] if text else []

    paragraphs = re.split(r"\n{2,}", text)
    chunks: list[str] = []
    current_chunk: list[str] = []
    current_len = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        if current_len + len(para) > chunk_size and current_chunk:
            chunks.append("\n\n".join(current_chunk))
            overlap_text = "\n\n".join(current_chunk)
            overlap_start = max(0, len(overlap_text) - overlap)
            overlap_content = overlap_text[overlap_start:]
            current_chunk = [overlap_content] if overlap_content.strip() else []
            current_len = len(overlap_content)

        current_chunk.append(para)
        current_len += len(para)

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))

    return chunks


def _content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def _local_embeddings(texts: list[str]) -> list[list[float]]:
    """Offline stand-in for the demo: hashed character trigrams (raw counts)."""
    vectors = []
    for text in texts:
        vec = [0.0] * _LOCAL_DIM
        words = re.findall(r"\w+", text.lower())
        for word in words:
            padded = f" {word} "
            for i in range(len(padded) - 2):
                h = int(hashlib.md5(padded[i:i + 3].encode()).hexdigest(), 16)
                vec[h % _LOCAL_DIM] += 1.0
        vectors.append(vec)
    return vectors


def embedding_backend() -> str:
    return "gemini" if (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")) else "local"


def _get_embeddings(texts: list[str]) -> list[list[float]]:
    """Get embeddings using Gemini's gemini-embedding-001 model (local fallback without key)."""
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key:
        return _local_embeddings(texts)

    from google import genai

    client = genai.Client(api_key=api_key)
    embeddings = []

    for i in range(0, len(texts), 20):
        batch = texts[i:i + 20]
        try:
            result = client.models.embed_content(
                model="gemini-embedding-001",
                contents=batch,
            )
            for emb in result.embeddings:
                embeddings.append(emb.values)
        except Exception as e:
            logger.warning(f"Embedding batch failed: {e}")
            embeddings.extend([[0.0] * 768] * len(batch))

    return embeddings


def _get_cache_path(course_code: str) -> Path:
    _CACHE_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^a-zA-Z0-9_-]", "_", course_code)
    return _CACHE_DIR / f"{safe}.{embedding_backend()}.json"


def _load_cache(course_code: str) -> dict:
    path = _get_cache_path(course_code)
    if path.exists():
        try:
            return json.loads(path.read_text())
        except Exception:
            pass
    return {"chunks": {}}


def _save_cache(course_code: str, cache: dict) -> None:
    path = _get_cache_path(course_code)
    path.write_text(json.dumps(cache, ensure_ascii=False))


def index_book_text(
    course_code: str,
    chapter_key: str,
    text: str,
) -> int:
    """
    Chunk and embed book text, storing results in a local JSON cache.

    Returns the number of new chunks indexed.
    """
    if not text or len(text) < 50:
        return 0

    chunks = _chunk_text(text)
    if not chunks:
        return 0

    cache = _load_cache(course_code)
    new_chunks = []
    new_ids = []

    for i, chunk in enumerate(chunks):
        chunk_id = f"{chapter_key}_{_content_hash(chunk)}_{i}"
        if chunk_id not in cache["chunks"]:
            new_chunks.append(chunk)
            new_ids.append(chunk_id)

    if not new_chunks:
        return 0

    embeddings = _get_embeddings(new_chunks)

    for chunk_id, chunk, embedding in zip(new_ids, new_chunks, embeddings):
        cache["chunks"][chunk_id] = {
            "text": chunk,
            "embedding": embedding,
            "chapter_key": chapter_key.split("_")[0] if "_" in chapter_key else chapter_key,
            "course_code": course_code,
        }

    _save_cache(course_code, cache)
    logger.debug(f"Indexed {len(new_chunks)} new chunks for {course_code}/{chapter_key}")
    return len(new_chunks)


def retrieve_context(
    course_code: str,
    query: str,
    *,
    chapter_key: Optional[str] = None,
    max_results: int = _MAX_RESULTS,
) -> str:
    results = retrieve_scored(course_code, query, chapter_key=chapter_key, max_results=max_results)
    return "\n\n---\n\n".join(r["text"] for r in results) if results else ""


def retrieve_scored(
    course_code: str,
    query: str,
    *,
    chapter_key: Optional[str] = None,
    max_results: int = _MAX_RESULTS,
    min_similarity: float = 0.3,
) -> list[dict]:
    """
    Retrieve relevant text chunks using semantic similarity.

    Args:
        course_code: Course to search in
        query: Natural language query
        chapter_key: Optional filter to boost matching chapter
        max_results: Maximum chunks to return

    Returns:
        List of {"score", "chapter_key", "text"}, best match first
    """
    cache = _load_cache(course_code)
    if not cache["chunks"]:
        return []

    query_embeddings = _get_embeddings([query])
    if not query_embeddings or not query_embeddings[0]:
        return []

    query_emb = query_embeddings[0]

    scored: list[tuple[float, str, str]] = []
    for chunk_id, data in cache["chunks"].items():
        emb = data.get("embedding", [])
        if not emb:
            continue

        sim = _cosine_similarity(query_emb, emb)

        if chapter_key and data.get("chapter_key") == chapter_key:
            sim += 0.1

        scored.append((sim, data["text"], data.get("chapter_key", "")))

    scored.sort(key=lambda x: x[0], reverse=True)

    seen = set()
    results = []
    for sim, text, key in scored[:max_results]:
        text_hash = _content_hash(text)
        if text_hash not in seen and sim > min_similarity:
            seen.add(text_hash)
            results.append({"score": sim, "chapter_key": key, "text": text})

    return results
