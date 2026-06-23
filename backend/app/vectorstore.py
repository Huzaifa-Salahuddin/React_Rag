import chromadb
from chromadb.config import Settings

from . import config

_client = chromadb.PersistentClient(
    path=str(config.CHROMA_DIR),
    settings=Settings(anonymized_telemetry=False),
)
_collection = _client.get_or_create_collection(name="org_documents")


def upsert_chunks(ids, embeddings, documents, metadatas):
    _collection.upsert(ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas)


def delete_by_source(source: str):
    """Remove every chunk that belongs to a given source file (used before
    re-indexing a changed file, and when a file is deleted from disk)."""
    try:
        _collection.delete(where={"source": source})
    except Exception:
        # Nothing to delete yet -- safe to ignore.
        pass


def query(embedding: list[float], top_k: int):
    return _collection.query(query_embeddings=[embedding], n_results=top_k)


def get_all():
    """Fetch every stored chunk (ids, text, metadata) -- used to build the
    in-memory BM25 keyword index alongside the vector index."""
    data = _collection.get(include=["documents", "metadatas"])
    return data.get("ids", []), data.get("documents", []), data.get("metadatas", [])


def count() -> int:
    return _collection.count()
