import ollama

from . import config

_client = ollama.Client(host=config.OLLAMA_HOST)


def embed(text: str) -> list[float]:
    """Get an embedding vector for a piece of text using the local embedding model."""
    response = _client.embeddings(model=config.EMBED_MODEL, prompt=text)
    return response["embedding"]


def chat_stream(messages: list[dict], temperature: float | None = None):
    """Stream a chat completion from the local chat model.

    Yields plain text tokens/fragments as they are generated, so the caller
    can forward them to the client immediately instead of waiting for the
    full response.
    """
    options = {"temperature": config.CHAT_TEMPERATURE if temperature is None else temperature}
    stream = _client.chat(model=config.CHAT_MODEL, messages=messages, stream=True, options=options)
    for chunk in stream:
        content = chunk.get("message", {}).get("content", "")
        if content:
            yield content
        if chunk.get("done"):
            break


def chat_once(messages: list[dict], temperature: float | None = None, json_mode: bool = False) -> str:
    """Non-streaming single-shot call, used for the reranker (and anything
    else that needs one short structured response rather than a live reply)."""
    options = {"temperature": config.CHAT_TEMPERATURE if temperature is None else temperature}
    response = _client.chat(
        model=config.CHAT_MODEL,
        messages=messages,
        stream=False,
        options=options,
        format="json" if json_mode else None,
    )
    return response.get("message", {}).get("content", "")

