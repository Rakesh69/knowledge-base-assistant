"""Rerank retrieved chunks by blending vector score with keyword overlap."""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Protocol

from app.rag.types import RetrievedChunk

_STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "my",
        "of",
        "on",
        "or",
        "our",
        "that",
        "the",
        "their",
        "there",
        "this",
        "to",
        "was",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "you",
        "your",
    ]
)
_WORD = re.compile(r"[a-z0-9]+")


def keywords(text: str) -> set[str]:
    return {word for word in _WORD.findall(text.lower()) if word not in _STOPWORDS}


class Reranker(Protocol):
    def rerank(self, query: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]: ...


class NoopReranker:
    """Keeps the vector order."""

    def rerank(self, query: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]:
        return sorted(candidates, key=lambda c: c.vector_score, reverse=True)


class HybridReranker:
    """`score = w * vector_similarity + (1 - w) * keyword_coverage`."""

    def __init__(self, vector_weight: float = 0.7) -> None:
        self._weight = vector_weight

    def rerank(self, query: str, candidates: list[RetrievedChunk]) -> list[RetrievedChunk]:
        terms = keywords(query)
        rescored = []
        for candidate in candidates:
            coverage = len(terms & keywords(candidate.content)) / len(terms) if terms else 0.0
            score = self._weight * candidate.vector_score + (1 - self._weight) * coverage
            rescored.append(replace(candidate, score=round(score, 6)))
        return sorted(rescored, key=lambda c: c.score, reverse=True)
