import os
from pathlib import Path

# backend/app/config.py -> backend/
BASE_DIR = Path(__file__).resolve().parent.parent

DOCUMENTS_DIR = BASE_DIR / "documents"
DATA_DIR = BASE_DIR / "data"
CHROMA_DIR = DATA_DIR / "chroma"
SQLITE_PATH = DATA_DIR / "memory.db"
INDEX_STATE_PATH = DATA_DIR / "index_state.json"

# Ollama connection + models (override via environment variables if needed)
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
CHAT_MODEL = os.environ.get("CHAT_MODEL", "qwen2.5:1.5b")
# CHAT_MODEL = os.environ.get("CHAT_MODEL", "qwen3:4b")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")

# Chunking (characters, not tokens -- simple and dependency-free, sentence-aware)
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200

# Retrieval
TOP_K = 4                     # final number of chunks sent to the model as context
RETRIEVAL_CANDIDATES = 15     # how many candidates each of vector-search/BM25 pulls before fusion
RERANK_CANDIDATES = 10        # how many fused candidates get sent to the LLM reranker
RELEVANCE_THRESHOLD = 4       # 0-10 scale from the reranker; below this a chunk is dropped as not relevant
ENABLE_RERANKING = False                               # (this is what stops the model answering from weak/irrelevant context)

# Generation
CHAT_TEMPERATURE = 0.2        # low temperature for factual, less "creative" answers

# Conversation memory: how many past turns (user+assistant pairs) to replay to the model
HISTORY_TURNS = 6

# How often (seconds) to re-scan the documents folder for new/changed/removed PDFs
REINDEX_INTERVAL_SECONDS = 30

DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)
