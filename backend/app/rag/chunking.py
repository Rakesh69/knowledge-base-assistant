"""Chunking with metadata (section for Markdown, page for PDF)."""

from __future__ import annotations

from typing import Any

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

_HEADERS = [("#", "h1"), ("##", "h2"), ("###", "h3")]


def _section(metadata: dict[str, Any]) -> str | None:
    parts = [str(metadata[key]) for key in ("h1", "h2", "h3") if metadata.get(key)]
    return " > ".join(parts) or None


def _split_markdown_sections(documents: list[Document]) -> list[Document]:
    splitter = MarkdownHeaderTextSplitter(headers_to_split_on=_HEADERS, strip_headers=False)
    sections: list[Document] = []
    for document in documents:
        for part in splitter.split_text(document.page_content):
            metadata = {**document.metadata}
            if section := _section(part.metadata):
                metadata["section"] = section
            sections.append(Document(page_content=part.page_content, metadata=metadata))
    return sections


def split_documents(
    documents: list[Document], *, file_type: str, chunk_size: int, chunk_overlap: int
) -> list[Document]:
    """Split loaded documents into overlapping chunks that keep `page` / `section` metadata."""
    if file_type == "md":
        documents = _split_markdown_sections(documents)
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    chunks = splitter.split_documents(documents)
    return [chunk for chunk in chunks if chunk.page_content.strip()]
