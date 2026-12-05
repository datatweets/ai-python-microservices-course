"""Embeddings the LangChain way. Given code (Lesson 3.2).

LangChain's `Embeddings` interface has two methods, `embed_documents(texts)` and
`embed_query(text)`, and every vector store and retriever accepts it. Two of them here:

- `LocalLangChainEmbeddings` wraps Class 2's LocalEmbedder: free, offline, lexical.
- `build_gemini_embeddings` gives `GoogleGenerativeAIEmbeddings` at 768 dimensions with
  our cost rules (timeout, no silent SDK retries, corporate TLS). Live calls cost money.

The app's retriever doesn't use these directly: it follows Class 2's offline rule
(shipped query cache first, then local vectors), which needs two vector columns.
"""

from __future__ import annotations

from langchain_core.embeddings import Embeddings
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from app.config import Settings
from app.services.embeddings import EMBEDDING_DIM, LocalEmbedder


class LocalLangChainEmbeddings(Embeddings):
    """Class 2's LocalEmbedder behind LangChain's Embeddings interface (adapter pattern)."""

    def __init__(self, dim: int = EMBEDDING_DIM) -> None:
        self.local = LocalEmbedder(dim)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """One vector (a list of floats) per text."""
        return [vector.tolist() for vector in self.local.embed_documents(texts)]

    def embed_query(self, text: str) -> list[float]:
        """One vector for a search query."""
        return self.local.embed_query(text).tolist()


def build_gemini_embeddings(
    settings: Settings, task_type: str = "RETRIEVAL_QUERY"
) -> GoogleGenerativeAIEmbeddings:
    """Live Gemini embeddings at `embedding_dim` (768), using our cost-safe client."""
    from app.services.genai_client import build_genai_client

    client = build_genai_client(settings)  # raises a clear error when there is no key
    embeddings = GoogleGenerativeAIEmbeddings(
        model=settings.embedding_model,
        task_type=task_type,  # RETRIEVAL_DOCUMENT for chunks, RETRIEVAL_QUERY for questions
        output_dimensionality=settings.embedding_dim,
        google_api_key=settings.google_api_key,
        vertexai=settings.google_use_vertex,
        project=settings.google_cloud_project,
        location=settings.google_cloud_location,
    )
    # Swap in our client: 20 s timeout, one attempt, the corporate CA (ARCHITECTURE §9).
    embeddings.client = client
    return embeddings
