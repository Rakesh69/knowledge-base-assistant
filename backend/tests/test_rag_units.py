"""Pure RAG components (no database)."""

from __future__ import annotations

from pathlib import Path

import pytest
from langchain_core.documents import Document

from app.core.config import INSECURE_JWT_SECRET, Settings
from app.core.errors import ConfigurationError, DocumentLoadError, UnsupportedFileTypeError
from app.rag.chunking import split_documents
from app.rag.demo import ExtractiveChatModel, HashingEmbeddings
from app.rag.loaders import file_type_for, load_documents
from app.rag.prompts import ANSWER_PROMPT, format_context
from app.rag.providers import build_chat_model, build_embeddings
from app.rag.reranker import HybridReranker, NoopReranker, keywords
from app.rag.types import RetrievedChunk
from tests.helpers import LEAVE_POLICY, make_docx, make_pdf


def _chunk(content: str, vector_score: float, **extra) -> RetrievedChunk:
    values = dict(
        chunk_id=1,
        document_id=1,
        filename="a.md",
        category=None,
        chunk_index=0,
        content=content,
        section=None,
        page=None,
        vector_score=vector_score,
        score=vector_score,
    )
    return RetrievedChunk(**{**values, **extra})


# ---------------------------------------------------------------------------------- loaders
@pytest.mark.parametrize(
    ("name", "expected"),
    [("a.PDF", "pdf"), ("b.docx", "docx"), ("c.txt", "txt"), ("d.md", "md"), ("e.markdown", "md")],
)
def test_file_type_for(name: str, expected: str) -> None:
    assert file_type_for(name) == expected


def test_file_type_rejects_unknown_extension() -> None:
    with pytest.raises(UnsupportedFileTypeError):
        file_type_for("malware.exe")


def test_load_text_and_markdown(tmp_path: Path) -> None:
    path = tmp_path / "note.md"
    path.write_bytes(LEAVE_POLICY)
    docs = load_documents(path, "md")
    assert len(docs) == 1
    assert "24 days" in docs[0].page_content


def test_load_pdf_keeps_page_numbers(tmp_path: Path) -> None:
    path = tmp_path / "doc.pdf"
    path.write_bytes(make_pdf(["First page about leave", "Second page about equipment"]))
    docs = load_documents(path, "pdf")
    assert [d.metadata["page"] for d in docs] == [1, 2]
    assert "equipment" in docs[1].page_content


def test_load_docx(tmp_path: Path) -> None:
    path = tmp_path / "doc.docx"
    path.write_bytes(make_docx(["Remote work is allowed", "Three days per week"]))
    text = load_documents(path, "docx")[0].page_content
    assert "Remote work is allowed" in text
    assert "Three days per week" in text


def test_load_rejects_empty_and_corrupt_files(tmp_path: Path) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_text("   \n")
    with pytest.raises(DocumentLoadError):
        load_documents(empty, "txt")

    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not a pdf")
    with pytest.raises(DocumentLoadError):
        load_documents(broken, "pdf")


# -------------------------------------------------------------------------------- chunking
def test_markdown_chunks_carry_their_section() -> None:
    doc = Document(page_content=LEAVE_POLICY.decode())
    chunks = split_documents([doc], file_type="md", chunk_size=1000, chunk_overlap=0)
    sections = {c.metadata.get("section") for c in chunks}
    assert "Leave Policy > Annual Leave" in sections
    assert "Leave Policy > Sick Leave" in sections


def test_pdf_chunks_keep_page_and_respect_size() -> None:
    doc = Document(page_content="word " * 400, metadata={"page": 3})
    chunks = split_documents([doc], file_type="pdf", chunk_size=200, chunk_overlap=20)
    assert len(chunks) > 1
    assert all(len(c.page_content) <= 200 for c in chunks)
    assert all(c.metadata["page"] == 3 for c in chunks)


# ---------------------------------------------------------------------------------- rerank
def test_keywords_drop_stopwords() -> None:
    assert keywords("What is the leave policy?") == {"leave", "policy"}


def test_hybrid_reranker_promotes_keyword_matches() -> None:
    semantic = _chunk("Employees may take time off work.", vector_score=0.60, chunk_id=1)
    exact = _chunk("The VPN must be used on public wifi.", vector_score=0.55, chunk_id=2)
    ranked = HybridReranker(vector_weight=0.5).rerank("when to use the VPN", [semantic, exact])
    assert ranked[0].chunk_id == 2
    assert ranked[0].vector_score == 0.55  # original similarity is preserved


def test_noop_reranker_orders_by_vector_score() -> None:
    low, high = _chunk("x", 0.2, chunk_id=1), _chunk("y", 0.9, chunk_id=2)
    assert [c.chunk_id for c in NoopReranker().rerank("q", [low, high])] == [2, 1]


# ------------------------------------------------------------------------- demo + prompts
def test_hashing_embeddings_are_normalised_and_similar_for_shared_words() -> None:
    emb = HashingEmbeddings(256)
    a = emb.embed_query("annual leave days")
    b = emb.embed_query("how many days of annual leave")
    c = emb.embed_query("corporate vpn security")
    dot = lambda x, y: sum(i * j for i, j in zip(x, y, strict=True))  # noqa: E731
    assert abs(dot(a, a) - 1.0) < 1e-6
    assert dot(a, b) > dot(a, c)


def test_prompt_and_context_format() -> None:
    chunk = _chunk("24 days of leave.", 0.9, filename="leave.md", section="Leave > Annual", page=2)
    context = format_context([chunk])
    assert context.startswith("[1] (source: leave.md, section: Leave > Annual, page 2)")
    messages = ANSWER_PROMPT.format_messages(context=context, question="How many days?")
    assert "ONLY" in messages[0].content
    assert "How many days?" in messages[1].content


def test_extractive_model_cites_the_best_passage() -> None:
    context = (
        "[1] (source: remote.md)\nThe VPN is required for company data.\n\n"
        "[2] (source: leave.md)\nEmployees receive 24 days of annual leave per year."
    )
    prompt = f"Context:\n{context}\n\nQuestion: How many days of annual leave?\n\nAnswer:"
    reply = ExtractiveChatModel().invoke(prompt).content
    assert "24 days" in reply
    assert reply.endswith("[2]")


# -------------------------------------------------------------------------------- providers
def _settings(**overrides) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[call-arg]


def test_openai_provider_requires_a_key() -> None:
    settings = _settings(embedding_provider="openai", llm_provider="openai", openai_api_key=None)
    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        build_embeddings(settings)
    with pytest.raises(ConfigurationError, match="OPENAI_API_KEY"):
        build_chat_model(settings)


def test_gemini_provider_requires_a_key() -> None:
    settings = _settings(embedding_provider="gemini", llm_provider="gemini", gemini_api_key=None)
    with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
        build_embeddings(settings)
    with pytest.raises(ConfigurationError, match="GEMINI_API_KEY"):
        build_chat_model(settings)


def test_openai_models_are_built_with_a_key() -> None:
    settings = _settings(
        openai_api_key="sk-test",
        embedding_provider="openai",
        llm_provider="openai",
        embedding_dimensions=768,
    )
    embeddings = build_embeddings(settings)
    assert embeddings.dimensions == 768  # type: ignore[attr-defined]
    assert build_chat_model(settings).model_name == settings.openai_chat_model  # type: ignore[attr-defined]


def test_settings_validation() -> None:
    with pytest.raises(ValueError, match="CHUNK_OVERLAP"):
        _settings(chunk_size=100, chunk_overlap=100)
    with pytest.raises(ValueError, match="JWT_SECRET"):
        _settings(environment="production", jwt_secret=INSECURE_JWT_SECRET)
    assert _settings(database_url="postgresql://u:p@h/db").database_url.startswith(
        "postgresql+psycopg://"
    )
