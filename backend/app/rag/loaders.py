"""Multi-format document loaders (PDF, DOCX, TXT, Markdown) producing LangChain documents."""

from __future__ import annotations

from pathlib import Path

import docx2txt
from langchain_core.documents import Document
from pypdf import PdfReader

from app.core.errors import DocumentLoadError, UnsupportedFileTypeError

EXTENSION_TO_TYPE = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
}
SUPPORTED_EXTENSIONS = tuple(sorted(EXTENSION_TO_TYPE))


def file_type_for(filename: str) -> str:
    """Map a filename to one of `pdf | docx | txt | md`, or raise `UnsupportedFileTypeError`."""
    suffix = Path(filename).suffix.lower()
    try:
        return EXTENSION_TO_TYPE[suffix]
    except KeyError:
        allowed = ", ".join(SUPPORTED_EXTENSIONS)
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{suffix or filename}'. Allowed: {allowed}"
        ) from None


def _load_pdf(path: Path) -> list[Document]:
    reader = PdfReader(str(path))
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            pages.append(Document(page_content=text, metadata={"page": number}))
    return pages


def _load_docx(path: Path) -> list[Document]:
    text = (docx2txt.process(str(path)) or "").strip()
    return [Document(page_content=text)] if text else []


def _load_text(path: Path) -> list[Document]:
    text = path.read_text(encoding="utf-8-sig", errors="replace").strip()
    return [Document(page_content=text)] if text else []


_LOADERS = {"pdf": _load_pdf, "docx": _load_docx, "txt": _load_text, "md": _load_text}


def load_documents(path: Path, file_type: str) -> list[Document]:
    """Read a file into one or more documents. Raises `DocumentLoadError` if it has no text."""
    try:
        documents = _LOADERS[file_type](path)
    except KeyError:
        raise UnsupportedFileTypeError(f"Unsupported file type '{file_type}'") from None
    except Exception as exc:  # parsers raise many unrelated exception types
        raise DocumentLoadError(f"Could not read the {file_type.upper()} file: {exc}") from exc
    if not documents:
        hint = (
            " (scanned PDFs without a text layer are not supported)" if file_type == "pdf" else ""
        )
        raise DocumentLoadError(f"No text could be extracted{hint}.")
    return documents
