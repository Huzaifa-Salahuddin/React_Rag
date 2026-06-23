import hashlib
import json
import logging
import re
from pathlib import Path

from pypdf import PdfReader

from . import bm25_index, config, ollama_client, vectorstore

logger = logging.getLogger("indexer")

# Splits on sentence-ending punctuation followed by whitespace + a capital
# letter/digit/quote -- a reasonable, dependency-free approximation of real
# sentence boundaries (it isn't perfect with abbreviations, but it keeps
# chunks from being cut mid-sentence, which is what actually hurts retrieval).
_SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9"\'])')


def _load_state() -> dict:
    if config.INDEX_STATE_PATH.exists():
        try:
            return json.loads(config.INDEX_STATE_PATH.read_text())
        except json.JSONDecodeError:
            logger.warning("index_state.json was corrupt, starting fresh")
            return {}
    return {}


def _save_state(state: dict) -> None:
    config.INDEX_STATE_PATH.write_text(json.dumps(state, indent=2))


def _file_hash(path: Path) -> str:
    digest = hashlib.md5()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def _extract_pages(path: Path) -> list[str]:
    reader = PdfReader(str(path))
    return [page.extract_text() or "" for page in reader.pages]


def _split_sentences(text: str) -> list[str]:
    text = " ".join(text.split())
    if not text:
        return []
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]


def _chunk_text(text: str, size: int, overlap: int) -> list[str]:
    """Group whole sentences into chunks up to `size` characters, carrying
    the trailing sentences of each chunk into the next one as overlap. This
    avoids the old approach of cutting mid-sentence/mid-word, which loses
    meaning right at chunk boundaries and hurts retrieval."""
    sentences = _split_sentences(text)
    if not sentences:
        return []

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        sentence_len = len(sentence) + 1
        if current and current_len + sentence_len > size:
            chunks.append(" ".join(current))
            # Carry trailing sentences (up to `overlap` chars) into the next chunk.
            carried, carried_len = [], 0
            for s in reversed(current):
                if carried_len + len(s) > overlap:
                    break
                carried.insert(0, s)
                carried_len += len(s) + 1
            current, current_len = carried, carried_len
        current.append(sentence)
        current_len += sentence_len

    if current:
        chunks.append(" ".join(current))

    # Safety net: an unusually long single sentence (e.g. a giant table row)
    # could still exceed `size` on its own -- hard-slice it so nothing is lost.
    final_chunks = []
    for chunk in chunks:
        if len(chunk) <= size * 1.5:
            final_chunks.append(chunk)
        else:
            start = 0
            while start < len(chunk):
                end = min(start + size, len(chunk))
                final_chunks.append(chunk[start:end])
                if end == len(chunk):
                    break
                start = end - overlap
    return final_chunks


def _embed_and_store(filename: str, pages: list[str]) -> int:
    # Wipe any previous chunks for this file first, in case it shrank.
    vectorstore.delete_by_source(filename)

    ids, embeddings, documents, metadatas = [], [], [], []
    for page_num, page_text in enumerate(pages, start=1):
        for chunk_idx, chunk in enumerate(_chunk_text(page_text, config.CHUNK_SIZE, config.CHUNK_OVERLAP)):
            ids.append(f"{filename}::p{page_num}::c{chunk_idx}")
            embeddings.append(ollama_client.embed(chunk))
            documents.append(chunk)
            metadatas.append({"source": filename, "page": page_num})

    if ids:
        vectorstore.upsert_chunks(ids, embeddings, documents, metadatas)
    return len(ids)


def sync_documents() -> dict:
    """Scan backend/documents for PDFs and bring the vector store up to date.

    - New files are embedded.
    - Changed files (different content hash) are re-embedded.
    - Unchanged files are skipped (cheap, just a hash check).
    - Files removed from disk have their chunks removed from the index too.

    This is called once on startup and then on a timer, so simply dropping a
    PDF into backend/documents is enough -- no manual step, no frontend upload.
    """
    state = _load_state()
    current_files = {p.name: p for p in config.DOCUMENTS_DIR.glob("*.pdf")}

    added, updated, removed, failed = [], [], [], []

    for filename, path in current_files.items():
        try:
            file_hash = _file_hash(path)
        except OSError:
            continue

        old_entry = state.get(filename)
        if old_entry and old_entry.get("hash") == file_hash:
            continue  # unchanged, nothing to do

        try:
            pages = _extract_pages(path)
            chunk_count = _embed_and_store(filename, pages)
            state[filename] = {"hash": file_hash, "chunks": chunk_count}
            (updated if old_entry else added).append(filename)
        except Exception:
            logger.exception("Failed to index %s", filename)
            failed.append(filename)

    for filename in list(state.keys()):
        if filename not in current_files:
            vectorstore.delete_by_source(filename)
            del state[filename]
            removed.append(filename)

    _save_state(state)

    # Keep the keyword index in lockstep with the vector store. This runs on
    # every sync (not just when something changed) because the BM25 index is
    # in-memory only and needs rebuilding from scratch after every restart.
    bm25_index.build_index()

    summary = {
        "added": added,
        "updated": updated,
        "removed": removed,
        "failed": failed,
        "total_documents": len(current_files),
        "total_chunks": vectorstore.count(),
    }
    if added or updated or removed or failed:
        logger.info("Index sync: %s", summary)
    return summary
