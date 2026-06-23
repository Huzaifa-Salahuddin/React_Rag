import logging
import re
import threading

from rank_bm25 import BM25Okapi

from . import vectorstore

logger = logging.getLogger("bm25_index")

_lock = threading.Lock()
_state = {"bm25": None, "ids": [], "documents": [], "metadatas": []}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def build_index() -> None:
    """Rebuild the keyword index from whatever is currently in the vector
    store. Cheap enough to call after every document sync -- this is pure
    in-memory Python, no model calls involved."""
    ids, documents, metadatas = vectorstore.get_all()
    tokenized = [_tokenize(doc) for doc in documents]
    bm25 = BM25Okapi(tokenized) if tokenized else None

    with _lock:
        _state["bm25"] = bm25
        _state["ids"] = ids
        _state["documents"] = documents
        _state["metadatas"] = metadatas

    logger.info("BM25 index rebuilt over %d chunks", len(documents))


def search(query: str, top_k: int) -> list[dict]:
    with _lock:
        bm25 = _state["bm25"]
        ids, documents, metadatas = _state["ids"], _state["documents"], _state["metadatas"]

    if bm25 is None or not documents:
        return []

    scores = bm25.get_scores(_tokenize(query))
    ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

    return [
        {"id": ids[i], "document": documents[i], "metadata": metadatas[i] or {}}
        for i in ranked
        if scores[i] > 0  # skip chunks that share literally no keywords with the query
    ]
