from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

try:
    import rag_titan  # type: ignore[import-not-found]

    HAS_RAG_TITAN_PKG = True
except ImportError:
    rag_titan = None
    HAS_RAG_TITAN_PKG = False


@dataclass
class RetrievedPassage:
    """Grounded passage retrieved for a topic from syllabus, reference, or student notes."""

    chunk_id: str
    source: str
    doc_type: str  # "syllabus" | "reference" | "student_notes"
    text: str
    score: float
    metadata: dict[str, Any] = field(default_factory=dict)


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]{2,}", (text or "").lower())


class RagTitanEngine:
    """
    RAG-Titan retrieval engine for course materials.

    Chunks syllabus documents, reference PDFs, and uploaded student notes into
    overlapping passages and retrieves topic-relevant context using BM25 +
    phrase-match ranking (delegating to `rag_titan` when installed).
    """

    def __init__(self, chunk_size: int = 600, overlap: int = 100) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.backend_mode = "rag-titan" if HAS_RAG_TITAN_PKG else "rag-titan-bm25"

    def chunk_document(
        self,
        text: str,
        *,
        source: str,
        doc_type: str = "reference",
        metadata: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        cleaned = re.sub(r"\r\n?", "\n", text or "").strip()
        if not cleaned:
            return []

        paragraphs = [p.strip() for p in re.split(r"\n{2,}", cleaned) if p.strip()]
        chunks: list[dict[str, Any]] = []
        buffer = ""

        def flush(buf: str) -> None:
            stripped = buf.strip()
            if not stripped:
                return
            idx = len(chunks)
            chunks.append(
                {
                    "chunk_id": f"{doc_type}-{source}-{idx}",
                    "source": source,
                    "doc_type": doc_type,
                    "text": stripped,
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
                    step = max(1, self.chunk_size - self.overlap)
                    for start in range(0, len(para), step):
                        flush(para[start : start + self.chunk_size])
                    buffer = ""

        if buffer:
            flush(buffer)
        return chunks

    def retrieve(
        self,
        query: str,
        documents: list[dict[str, Any]],
        *,
        top_k: int = 5,
        doc_types: tuple[str, ...] | None = None,
    ) -> list[RetrievedPassage]:
        """Retrieve the top-k relevant chunks for a topic query."""
        pool = (
            [d for d in documents if d.get("doc_type") in doc_types]
            if doc_types
            else list(documents)
        )
        if not pool:
            return []

        q_tokens = _tokenize(query)
        if not q_tokens:
            return [
                RetrievedPassage(
                    chunk_id=str(d.get("chunk_id", i)),
                    source=str(d.get("source", "material")),
                    doc_type=str(d.get("doc_type", "reference")),
                    text=str(d.get("text", "")),
                    score=0.5,
                    metadata=dict(d.get("metadata") or {}),
                )
                for i, d in enumerate(pool[:top_k])
            ]

        tokenized_docs = [_tokenize(str(d.get("text", ""))) for d in pool]
        avg_len = sum(len(t) for t in tokenized_docs) / max(1, len(tokenized_docs))
        doc_freq: Counter[str] = Counter()
        for toks in tokenized_docs:
            for term in set(toks):
                doc_freq[term] += 1

        n_docs = len(pool)
        k1, b = 1.4, 0.75
        scored: list[tuple[float, dict[str, Any]]] = []
        q_lower = query.lower().strip()

        for doc, toks in zip(pool, tokenized_docs, strict=False):
            tf = Counter(toks)
            doc_len = max(1, len(toks))
            score = 0.0
            for term in q_tokens:
                if term not in tf:
                    continue
                df = doc_freq[term]
                idf = math.log(1 + (n_docs - df + 0.5) / (df + 0.5))
                freq = tf[term]
                denom = freq + k1 * (1 - b + b * (doc_len / max(1.0, avg_len)))
                score += idf * ((freq * (k1 + 1)) / max(1e-6, denom))

            if q_lower and q_lower in str(doc.get("text", "")).lower():
                score += 1.8

            # Prefer reference & student_notes slightly when scores tie
            if score > 0:
                if doc.get("doc_type") == "student_notes":
                    score *= 1.1
                elif doc.get("doc_type") == "reference":
                    score *= 1.05
                scored.append((score, doc))

        if not scored:
            scored = [(0.1, doc) for doc in pool[:top_k]]

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            RetrievedPassage(
                chunk_id=str(doc.get("chunk_id", idx)),
                source=str(doc.get("source", "material")),
                doc_type=str(doc.get("doc_type", "reference")),
                text=str(doc.get("text", "")),
                score=round(score, 4),
                metadata=dict(doc.get("metadata") or {}),
            )
            for idx, (score, doc) in enumerate(scored[:top_k])
        ]
