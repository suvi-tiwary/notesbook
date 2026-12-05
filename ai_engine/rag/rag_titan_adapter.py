from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

try:
    import rag_titan  # type: ignore[import-not-found]

    HAS_RAG_TITAN = True
except ImportError:
    rag_titan = None
    HAS_RAG_TITAN = False


@dataclass
class RetrievedChunk:
    """Single retrieved context snippet with relevance score."""

    chunk_id: str
    source: str
    text: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]{2,}", text.lower())


class RagTitanAdapter:
    """
    RAG-Titan retrieval adapter.

    Chunks syllabus, PYQ, and supporting documents into indexed passages and
    retrieves only topic-relevant context for grounded LLM generation.
    """

    def __init__(self, chunk_size: int = 520, overlap: int = 80) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.engine_name = "rag-titan" if HAS_RAG_TITAN else "rag-titan-compatible"

    def chunk_document(
        self,
        text: str,
        *,
        source: str,
        doc_type: str = "syllabus",
        metadata: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Split a document into overlapping passage chunks."""
        cleaned = re.sub(r"\r\n?", "\n", text or "").strip()
        if not cleaned:
            return []

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
        chunks: list[dict[str, Any]] = []
        buffer = ""

        def flush(buf: str) -> None:
            if not buf.strip():
                return
            idx = len(chunks)
            chunks.append(
                {
                    "chunk_id": f"{doc_type}-{idx}",
                    "source": source,
                    "doc_type": doc_type,
                    "text": buf.strip(),
                    "metadata": metadata or {},
                }
            )

        for para in paragraphs:
            if len(buffer) + len(para) + 2 <= self.chunk_size:
                buffer = f"{buffer}\n\n{para}".strip()
            else:
                if buffer:
                    flush(buffer)
                    tail = buffer[-self.overlap :] if self.overlap > 0 else ""
                    buffer = f"{tail}\n\n{para}".strip()
                else:
                    # Single paragraph longer than chunk_size
                    for start in range(0, len(para), max(1, self.chunk_size - self.overlap)):
                        piece = para[start : start + self.chunk_size]
                        flush(piece)
                    buffer = ""

        if buffer:
            flush(buffer)

        return chunks

    def retrieve(
        self,
        query: str,
        documents: list[dict[str, Any]],
        top_k: int = 4,
    ) -> list[RetrievedChunk]:
        """Rank chunks against the topic query using BM25-style scoring."""
        if not documents:
            return []

        query_tokens = _tokenize(query)
        if not query_tokens:
            return [
                RetrievedChunk(
                    chunk_id=str(doc.get("chunk_id", idx)),
                    source=str(doc.get("source", "syllabus")),
                    text=str(doc.get("text", "")),
                    score=0.5,
                    metadata=dict(doc.get("metadata") or {}),
                )
                for idx, doc in enumerate(documents[:top_k])
            ]

        tokenized_docs = [_tokenize(str(doc.get("text", ""))) for doc in documents]
        avg_len = sum(len(toks) for toks in tokenized_docs) / max(1, len(tokenized_docs))

        doc_freq: Counter[str] = Counter()
        for toks in tokenized_docs:
            for term in set(toks):
                doc_freq[term] += 1

        n_docs = len(documents)
        k1 = 1.4
        b = 0.75

        scored: list[tuple[float, dict[str, Any]]] = []
        for doc, toks in zip(documents, tokenized_docs, strict=False):
            tf = Counter(toks)
            doc_len = max(1, len(toks))
            score = 0.0
            for term in query_tokens:
                if term not in tf:
                    continue
                df = doc_freq[term]
                idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
                freq = tf[term]
                denom = freq + k1 * (1 - b + b * (doc_len / max(1.0, avg_len)))
                score += idf * ((freq * (k1 + 1)) / max(1e-6, denom))

            # Slight boost if query phrase appears verbatim
            text_lower = str(doc.get("text", "")).lower()
            if query.lower() in text_lower:
                score += 1.5

            if score > 0:
                scored.append((score, doc))

        if not scored:
            scored = [(0.1, doc) for doc in documents[:top_k]]

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            RetrievedChunk(
                chunk_id=str(doc.get("chunk_id", idx)),
                source=str(doc.get("source", "syllabus")),
                text=str(doc.get("text", "")),
                score=round(score, 4),
                metadata=dict(doc.get("metadata") or {}),
            )
            for idx, (score, doc) in enumerate(scored[:top_k])
        ]
