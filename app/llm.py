"""Chat and embeddings through the OpenAI-compatible API, for both Ollama and OpenAI."""
from collections.abc import Iterator
from functools import lru_cache

from openai import OpenAI

from . import tracing  # noqa: F401 - sets up Langfuse before its OpenAI client is used
from .config import settings


@lru_cache
def get_client() -> OpenAI:
    if settings.langfuse_enabled:
        # The same client, but every call is traced.
        from langfuse.openai import OpenAI as Client
    else:
        Client = OpenAI
    if settings.llm_provider == "openai":
        return Client(api_key=settings.openai_api_key)
    # Ollama serves an OpenAI-compatible API; the key is required by the SDK but not checked.
    return Client(base_url=settings.ollama_base_url, api_key="ollama")


def embed(texts: list[str]) -> list[list[float]]:
    response = get_client().embeddings.create(model=settings.embed_model, input=texts)
    return [item.embedding for item in response.data]


def chat(messages: list[dict], temperature: float = 0.1) -> str:
    response = get_client().chat.completions.create(
        model=settings.chat_model, messages=messages, temperature=temperature
    )
    return response.choices[0].message.content or ""


def chat_stream(messages: list[dict], temperature: float = 0.1) -> Iterator[str]:
    """Like chat(), but yields the text piece by piece while the model writes it."""
    stream = get_client().chat.completions.create(
        model=settings.chat_model, messages=messages, temperature=temperature, stream=True
    )
    for part in stream:
        # Some parts carry no text, for example the last one.
        if part.choices and part.choices[0].delta.content:
            yield part.choices[0].delta.content
