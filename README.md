# Org Knowledge Chatbot (Local RAG with Ollama)

A fully local chatbot for your organization's documents. PDFs go into a
backend folder (no upload UI), get embedded automatically on startup and on
a timer, and questions are answered using only that content. Conversations
are saved and survive a restart, and replies stream in token-by-token like
a normal chat app instead of appearing all at once.

Everything runs on your machine: Ollama for the chat + embedding models,
ChromaDB for the vector store (just a local folder, no server to install),
and SQLite for chat history.

## How it fits together

```
backend/documents/*.pdf  --(on startup + every 30s)-->  chunk + embed (nomic-embed-text)
                                                              |
                                                              v
                                                ChromaDB (vectors) + BM25 (keywords)
                                                              |
your question --> vector search ┐
                                  ├─> fuse (RRF) --> LLM reranks + filters --> llama3.2 (streamed) --> your screen
                  BM25 keyword search ┘
                                                              |
                                                  saved to SQLite (memory.db)
```

Retrieval is hybrid and reranked, not a single similarity search:

- **Vector search** (ChromaDB) finds chunks that are semantically similar to the question.
- **BM25 keyword search** finds chunks that share exact words/terms with the question (catches names, codes, numbers that embeddings can miss).
- Both ranked lists are merged with **Reciprocal Rank Fusion** — a chunk that shows up in both lists is trusted more than one that only shows up in one.
- The fused candidates are then sent to the chat model itself for **reranking**: it scores each one's actual relevance to the question (0–10).
- Anything scoring below the relevance threshold is **dropped before it ever reaches the final answer** — if nothing clears the bar, the model is told there's no relevant context, so it says the documents don't cover it instead of guessing.
- The final answer is generated at a **low temperature** (0.2) to keep it factual rather than creative.

This adds roughly 1–2 seconds of latency per question (for the reranking call) in exchange for noticeably fewer wrong/irrelevant answers.

## 1. Prerequisites

- [Ollama](https://ollama.com) installed and running (`ollama serve`, or it
  already runs in the background after installing).
- The two models you'll use, pulled once:
  ```bash
  ollama pull llama3.2
  ollama pull nomic-embed-text
  ```
- Python 3.10+
- Node.js 18+

## 2. Add your documents

Copy your organization's PDFs into:

```
backend/documents/
```

That's it — no upload step anywhere in the UI. The backend scans this
folder when it starts, and again every 30 seconds while it's running, so
dropping a new PDF in (or replacing one) is picked up automatically without
restarting anything. Removing a PDF from the folder removes it from the
index too.

## 3. Run the backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

First run will log how many files/chunks it indexed. Leave this running —
it's serving the API on `http://localhost:8000`.

A couple of things you'll see in the logs that are safe to ignore:
- A "Failed to send telemetry event" message from ChromaDB — it's a known
  cosmetic bug in that library's analytics call, not a real error.

### Useful endpoints

- `GET /api/health` — quick check that the server and configured models are reachable
- `GET /api/documents` — which PDFs are currently indexed and how many chunks each produced
- `POST /api/documents/sync` — force an immediate re-scan instead of waiting for the 30s timer

## 4. Run the frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open the URL it prints (usually `http://localhost:5173`). The dev server
proxies `/api/*` calls to the backend on port 8000, so both need to be
running.

To build a production bundle instead: `npm run build`, then serve the
`frontend/dist` folder with any static file server.

## 5. Using it

- Start typing — a chat session is created automatically on your first
  message, and shows up in the left sidebar with past conversations.
- Conversation history is stored in `backend/data/memory.db` (SQLite), so
  closing the browser or restarting the backend doesn't lose anything.
- Assistant replies stream in as they're generated, and show small chips
  underneath naming the source PDF and page each part of the answer came
  from.
- A **Stop** button appears while a reply is generating — it cancels both
  the browser-side stream and the model call on the backend, instead of
  just hiding tokens that keep getting generated anyway.
- Plain greetings and small talk ("hi", "thanks", "who are you") skip
  document retrieval entirely and get an instant reply — only real
  questions trigger the full search + rerank pipeline.
- If a question isn't covered by the indexed documents, the model is
  instructed to say so rather than guess.

## Configuration

All of these can be set as environment variables before starting the
backend, instead of editing code:

| Variable | Default | Purpose |
|---|---|---|
| `OLLAMA_HOST` | `http://localhost:11434` | Where Ollama is running |
| `CHAT_MODEL` | `llama3.2` | Model used to answer questions |
| `EMBED_MODEL` | `nomic-embed-text` | Model used to embed chunks/questions |

Chunk size, overlap, how many chunks are retrieved per question, the
relevance threshold used by the reranker, how much conversation history is
replayed, and the re-scan interval are in `backend/app/config.py` if you
want to tune them. The ones most worth knowing about:

| Setting | Default | Effect |
|---|---|---|
| `RELEVANCE_THRESHOLD` | `4` (of 10) | Raise this if you're still seeing answers from weakly-related chunks; lower it if good answers are being thrown away |
| `TOP_K` | `4` | How many chunks actually get sent as context after reranking |
| `RETRIEVAL_CANDIDATES` | `15` | How many candidates each of vector/keyword search pulls before fusion |
| `CHAT_TEMPERATURE` | `0.2` | Lower = more literal/factual, higher = more freely worded |

## Upgrading an existing install

If you already had this running before hybrid search/reranking were added:

```bash
cd backend
venv\Scripts\activate          # or source venv/bin/activate on Mac/Linux
pip install -r requirements.txt   # picks up the new rank-bm25 dependency
```

Then just restart `uvicorn`. No need to delete `backend/data` or re-add your
PDFs — the embeddings themselves haven't changed, only how they're searched
and filtered, so existing indexed documents work as-is.

## Project layout

```
backend/
  app/
    main.py        FastAPI app, startup + periodic indexing, all routes
    indexer.py      Scans backend/documents, chunks + embeds new/changed PDFs
    vectorstore.py   ChromaDB wrapper
    ollama_client.py Embeddings + streaming chat against Ollama
    rag.py            Builds the retrieval-augmented prompt
    database.py       SQLite: sessions + message history
    config.py          All tunables in one place
  documents/        <- put your org's PDFs here
  data/             <- chroma db, memory.db, index state (auto-created)
frontend/
  src/
    App.jsx, api.js, components/   React chat UI
```

## Swapping models or document types later

- Different chat model: `ollama pull <model>` then set `CHAT_MODEL=<model>`.
- Different embedding model: same idea, but you'll need to delete
  `backend/data/chroma` and `backend/data/index_state.json` afterwards so
  everything gets re-embedded with the new model (embeddings from different
  models aren't compatible with each other).
- Other file types (.docx, .txt, etc.): `indexer.py` currently only reads
  `.pdf` files via `pypdf`. Adding another loader is a matter of extending
  `_extract_pages`-style logic for that format and including it in the
  `config.DOCUMENTS_DIR.glob(...)` scan.
