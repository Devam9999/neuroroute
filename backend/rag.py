"""Lightweight local TF-IDF / keyword-overlap retriever over backend/data/docs/."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

from config import settings

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_STOPWORDS = {
    "the",
    "is",
    "a",
    "an",
    "and",
    "or",
    "of",
    "to",
    "in",
    "for",
    "on",
    "with",
    "at",
    "by",
    "from",
    "what",
    "how",
    "when",
    "many",
    "are",
    "our",
    "we",
    "do",
    "does",
    "can",
    "if",
    "be",
    "this",
    "that",
    "but",
    "get",
    "was",
    "were",
    "have",
    "has",
    "had",
    "year",
    "years",
    "month",
    "months",
    "week",
    "weeks",
    "much",
    "many",
    "will",
    "next",
    "per",
    "time",
}


@dataclass(frozen=True)
class RetrievedChunk:
    doc_id: str
    title: str
    score: float
    snippet: str


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for t in _TOKEN_RE.findall(text.lower()):
        if t in _STOPWORDS or len(t) <= 1 or t.isdigit():
            continue
        if len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        tokens.append(t)
    return tokens


class LocalRAGRetriever:
    """In-memory TF-IDF + keyword-overlap retriever for local Markdown docs."""

    def __init__(self, docs_dir: Path | None = None) -> None:
        self.docs_dir = docs_dir or settings.docs_dir
        self._chunks: list[tuple[str, str, str, list[str]]] = []
        self._idf: dict[str, float] = {}
        self.reload()

    def reload(self) -> None:
        self._chunks.clear()
        self._idf.clear()
        if not self.docs_dir.exists():
            return

        doc_paths = sorted(
            p
            for p in self.docs_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".md", ".txt"}
        )
        for path in doc_paths:
            raw = path.read_text(encoding="utf-8").strip()
            if not raw:
                continue
            lines = [line.strip() for line in raw.splitlines() if line.strip()]
            title = lines[0].lstrip("# ").strip() if lines else path.stem
            # Split into compact paragraph/bullet chunks for clean citations
            body_lines = lines[1:] if len(lines) > 1 else lines
            chunk_size = 3
            for i in range(0, len(body_lines), chunk_size):
                snippet = " ".join(body_lines[i : i + chunk_size])
                tokens = _tokenize(f"{title} {snippet}")
                if tokens:
                    self._chunks.append((path.name, title, snippet, tokens))

        total_docs = max(1, len(self._chunks))
        df: dict[str, int] = {}
        for _, _, _, tokens in self._chunks:
            for tok in set(tokens):
                df[tok] = df.get(tok, 0) + 1
        self._idf = {
            tok: math.log((total_docs + 1) / (freq + 1)) + 1.0
            for tok, freq in df.items()
        }

    def list_documents(self) -> list[dict[str, object]]:
        if not self.docs_dir.exists():
            return []
        chunk_counts: dict[str, int] = {}
        for doc_id, _, _, _ in self._chunks:
            chunk_counts[doc_id] = chunk_counts.get(doc_id, 0) + 1
        docs: list[dict[str, object]] = []
        for path in sorted(
            p
            for p in self.docs_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".md", ".txt"}
        ):
            raw = path.read_text(encoding="utf-8", errors="replace")
            docs.append(
                {
                    "filename": path.name,
                    "size_bytes": path.stat().st_size,
                    "char_count": len(raw),
                    "chunk_count": chunk_counts.get(path.name, 0),
                }
            )
        return docs

    def retrieve(
        self,
        query: str,
        top_k: int = 2,
        domain_keywords: set[str] | frozenset[str] | None = None,
    ) -> list[RetrievedChunk]:
        if not self._chunks:
            self.reload()
        q_tokens = _tokenize(query)
        if not q_tokens or not self._chunks:
            return []

        q_tf: dict[str, float] = {}
        for tok in q_tokens:
            q_tf[tok] = q_tf.get(tok, 0.0) + 1.0

        scored: list[RetrievedChunk] = []
        for doc_id, title, snippet, c_tokens in self._chunks:
            c_tf: dict[str, float] = {}
            for tok in c_tokens:
                c_tf[tok] = c_tf.get(tok, 0.0) + 1.0

            dot = 0.0
            q_norm = 0.0
            c_norm = 0.0
            for tok, tf in q_tf.items():
                w_q = tf * self._idf.get(tok, 1.0)
                q_norm += w_q * w_q
                if tok in c_tf:
                    w_c = c_tf[tok] * self._idf.get(tok, 1.0)
                    dot += w_q * w_c
            for tok, tf in c_tf.items():
                w_c = tf * self._idf.get(tok, 1.0)
                c_norm += w_c * w_c

            cosine = dot / (math.sqrt(q_norm) * math.sqrt(c_norm)) if q_norm and c_norm else 0.0
            overlap_tokens = set(q_tokens) & set(c_tokens)
            overlap_count = len(overlap_tokens)
            if overlap_count < 2:
                if not (
                    domain_keywords
                    and overlap_count == 1
                    and next(iter(overlap_tokens)) in domain_keywords
                ):
                    continue
            overlap_bonus = overlap_count / max(1, len(set(q_tokens)))
            final_score = round(min(0.99, 0.7 * cosine + 0.3 * overlap_bonus), 3)
            if final_score > 0.05:
                scored.append(
                    RetrievedChunk(
                        doc_id=doc_id,
                        title=title,
                        score=final_score,
                        snippet=snippet,
                    )
                )

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:top_k]


rag_retriever = LocalRAGRetriever()
