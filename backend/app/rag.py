import json
import logging
import re

from . import bm25_index, config, database, ollama_client, vectorstore

logger = logging.getLogger("rag")

SYSTEM_PROMPT = (
    "You are a helpful assistant for this organization's internal documents. "
    "If asked who or what you are, simply say you are a helpful assistant -- "
    "do not mention models, companies, or technical details. "
    "Answer the user's question using ONLY the information in the Context section "
    "below, plus the recent conversation for continuity. If the context does not "
    "contain the answer, say clearly that the documents don't cover it instead of "
    "guessing or using outside knowledge. Be concise and direct. When useful, mention "
    "which document the information came from."
)

# A short, friendly identity prompt used for greetings/small talk, where
# pulling in document search would be both pointless and slow.
IDENTITY_PROMPT = (
    "You are a helpful assistant. Keep greetings and small talk brief and friendly, "
    "in the same language/style the user used. If asked who or what you are, simply "
    "say you are a helpful assistant -- do not mention models, companies, or technical "
    "details. Do not discuss documents unless the user actually asks a real question."
)

RERANK_PROMPT = """Score how relevant each passage is to the question, from 0 (irrelevant) to 10 (directly answers it).

Question: {question}

Passages:
{passages}

Respond with ONLY a JSON array of objects with "id" and "score", and nothing else. Example:
[{{"id": "abc", "score": 8}}, {{"id": "def", "score": 2}}]"""

# Common greetings / small talk that should never trigger document retrieval.
# Deliberately anchored (^...$) so a greeting attached to a real question
# ("hi, what's the leave policy?") still falls through to full RAG.
_SMALLTALK_RE = re.compile(
    r"^("
    r"hi+|hello+|hey+|yo|hiya|salam|assalam.?o?.?alaikum|asalam.?o?.?alaikum|"
    r"good\s*(morning|afternoon|evening|night)|"
    r"thanks?( you)?|thank\s*u|shukriya|"
    r"ok(ay)?|cool|nice|great|alright|"
    r"bye|goodbye|see\s*you|alvida|"
    r"how are you|what'?s up|kaise ho|kya hal hai|kya haal hai|"
    r"who are you|what are you|tum kaun ho|tum kon ho|aap kaun hain|aap kon hain"
    r")[\s!?.,]*$",
    re.IGNORECASE,
)


def _is_smalltalk(text: str) -> bool:
    return bool(_SMALLTALK_RE.match(text.strip()))


def _vector_search(query: str, top_k: int) -> list[dict]:
    embedding = ollama_client.embed(query)
    results = vectorstore.query(embedding, top_k)
    ids = results.get("ids", [[]])[0]
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    return [{"id": i, "document": d, "metadata": m or {}} for i, d, m in zip(ids, docs, metas)]


def _reciprocal_rank_fusion(*ranked_lists, k: int = 60) -> list:
    """Merge several ranked result lists (e.g. vector search + keyword search)
    using Reciprocal Rank Fusion. RRF only needs each list's rank order, not
    comparable raw scores, which is exactly the situation with cosine
    distance vs. BM25 score -- two numbers that mean different things."""
    scored = {}
    for results in ranked_lists:
        for rank, item in enumerate(results):
            entry = scored.setdefault(item["id"], {"item": item, "score": 0.0})
            entry["score"] += 1.0 / (k + rank + 1)
    fused = sorted(scored.values(), key=lambda e: e["score"], reverse=True)
    return [f["item"] for f in fused]


def _extract_json_array(text: str) -> str:
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        raise ValueError("No JSON array found in model output")
    return text[start : end + 1]


def _rerank(question: str, candidates: list) -> list:
    """Ask the chat model to score each candidate chunk's relevance, then
    keep only chunks above the relevance threshold. This is what stops the
    model from answering off a weakly-related chunk that merely scored well
    on similarity -- if nothing scores high enough, no context is passed at
    all, and the model is instructed to say the documents don't cover it."""
    if not candidates:
        return []

    passages = "\n\n".join(f'id: "{c["id"]}"\ntext: {c["document"][:600]}' for c in candidates)
    prompt = RERANK_PROMPT.format(question=question, passages=passages)

    try:
        raw = ollama_client.chat_once([{"role": "user", "content": prompt}], temperature=0, json_mode=True)
        scores = json.loads(_extract_json_array(raw))
        score_map = {s["id"]: float(s.get("score", 0)) for s in scores if "id" in s}
    except Exception:
        logger.warning("Reranker call failed or returned unparseable output; falling back to fused order")
        return candidates[: config.TOP_K]

    for c in candidates:
        c["relevance"] = score_map.get(c["id"], 0.0)
    candidates.sort(key=lambda c: c["relevance"], reverse=True)

    relevant = [c for c in candidates if c["relevance"] >= config.RELEVANCE_THRESHOLD]
    return relevant[: config.TOP_K]


def build_context(question: str):
    vector_results = _vector_search(question, config.RETRIEVAL_CANDIDATES)
    keyword_results = bm25_index.search(question, config.RETRIEVAL_CANDIDATES)

    fused = _reciprocal_rank_fusion(vector_results, keyword_results)

    if config.ENABLE_RERANKING:
        final = _rerank(question, fused[:config.RERANK_CANDIDATES])
    else:
        final = fused[:config.TOP_K]

    if not final:
        return "No relevant context found in the indexed documents.", []

    sources, context_parts = [], []
    for c in final:
        meta = c.get("metadata") or {}
        source_name = meta.get("source", "unknown")
        page = meta.get("page")
        context_parts.append(f"[{source_name}, page {page}]\n{c['document']}")
        sources.append({"source": source_name, "page": page})

    return "\n\n---\n\n".join(context_parts), sources


def build_messages(session_id: str, question: str):
    # Short-term conversational memory
    history = database.get_messages(session_id)[-(config.HISTORY_TURNS * 2):]

    if _is_smalltalk(question):
        # Return None to skip Ollama entirely for greetings -- instant response
        return None, []
    
    context_text, sources = build_context(question)

    messages = [{"role": "system", "content": f"{SYSTEM_PROMPT}\n\nContext:\n{context_text}"}]
    for m in history:
        messages.append({"role": m["role"], "content": m["content"]})
    messages.append({"role": "user", "content": question})

    return messages, sources
