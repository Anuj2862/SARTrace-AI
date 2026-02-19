"""
Module 6: RAG Knowledge Layer
ChromaDB-backed retrieval for AML regulatory context.
"""
import os
import chromadb
from chromadb.config import Settings
from typing import List
from dotenv import load_dotenv

load_dotenv()

CHROMA_HOST = os.getenv("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", 8000))
COLLECTION_NAME = "sar_knowledge_base"

_client = None
_collection = None


def get_client():
    global _client
    if _client is None:
        try:
            _client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
        except Exception:
            # Fallback to in-memory client
            _client = chromadb.Client()
    return _client


def get_collection():
    global _collection
    if _collection is None:
        client = get_client()
        _collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"}
        )
    return _collection


def retrieve_context(query: str, n_results: int = 3) -> str:
    """Retrieve relevant regulatory context for a query."""
    try:
        collection = get_collection()
        if collection.count() == 0:
            return ""
        results = collection.query(query_texts=[query], n_results=min(n_results, collection.count()))
        docs = results.get("documents", [[]])[0]
        return "\n\n".join(docs)
    except Exception as e:
        print(f"[RAG] Retrieval error: {e}")
        return ""


def add_documents(documents: List[str], ids: List[str], metadatas: List[dict] = None):
    """Add documents to the knowledge base."""
    collection = get_collection()
    collection.add(
        documents=documents,
        ids=ids,
        metadatas=metadatas or [{}] * len(documents),
    )


def get_collection_count() -> int:
    try:
        return get_collection().count()
    except Exception:
        return 0
