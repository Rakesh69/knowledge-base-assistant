"""Offline "demo" providers: no API key, no network. NOT for production use.

* `HashingEmbeddings` maps words to vector slots (bag of words), so texts sharing words get
  similar vectors. It has no understanding of meaning or synonyms.
* `ExtractiveChatModel` answers by quoting the most relevant context passage.

They let you run the whole app (and the test-suite) without OpenAI or Gemini credentials.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterator
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from app.rag.reranker import keywords


def _stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


class HashingEmbeddings(Embeddings):
    def __init__(self, dimensions: int) -> None:
        self._dimensions = dimensions

    def embed_query(self, text: str) -> list[float]:
        vector = [0.0] * self._dimensions
        for word in keywords(text):
            digest = hashlib.md5(_stem(word).encode(), usedforsecurity=False).digest()
            vector[int.from_bytes(digest[:4], "big") % self._dimensions] += 1.0
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [v / norm for v in vector]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


_PASSAGE = re.compile(r"\[(\d+)\] \(source: [^)]*\)\n(.*?)(?=\n\n\[\d+\] \(source:|\Z)", re.S)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


class ExtractiveChatModel(BaseChatModel):
    """Replies with the best-matching passage from the prompt's context, with a citation."""

    @property
    def _llm_type(self) -> str:
        return "demo-extractive"

    @staticmethod
    def _reply(messages: list[BaseMessage]) -> str:
        prompt = str(messages[-1].content)
        context, _, tail = prompt.partition("\n\nQuestion:")
        question = tail.split("\n\nAnswer:")[0].strip()
        passages = [(int(n), text.strip()) for n, text in _PASSAGE.findall(context)]
        if not passages:
            return "I don't know based on the available documents."
        terms = {_stem(w) for w in keywords(question)}

        def overlap(text: str) -> int:
            return len(terms & {_stem(w) for w in keywords(text)})

        number, text = max(passages, key=lambda p: overlap(p[1]))
        body = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
        sentences = [s.strip() for s in _SENTENCE.split(re.sub(r"[*_`>]+", "", body)) if s.strip()]
        best = sorted(sentences, key=overlap, reverse=True)[:2]
        ordered = [s for s in sentences if s in best]
        return f"{' '.join(ordered)} [{number}]"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        message = AIMessage(content=self._reply(messages))
        return ChatResult(generations=[ChatGeneration(message=message)])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        for word in re.findall(r"\S+\s*", self._reply(messages)):
            yield ChatGenerationChunk(message=AIMessageChunk(content=word))
