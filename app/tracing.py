"""Optional tracing with Langfuse, switched on by LANGFUSE_ENABLED=true.

A trace shows for one question which passages were found, the full prompt, the answer, token counts
and how long each step took. When it is off, langfuse is not imported and does not need to be installed.
Traces contain questions and document text, so for confidential documents use a self-hosted Langfuse.
"""
from collections.abc import Callable

from .config import settings

if settings.langfuse_enabled:
    from langfuse import Langfuse
    from langfuse import observe as _observe

    # Registers the default client that the decorator and the traced OpenAI client use.
    Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        base_url=settings.langfuse_base_url,
    )


def observe(name: str, as_type: str = "span") -> Callable:
    """Decorator that records a function call as one step of the trace. Does nothing when tracing is off."""
    if not settings.langfuse_enabled:
        return lambda func: func
    # Inputs are not captured because they include the whole Retriever; the prompt shows the question.
    return _observe(name=name, as_type=as_type, capture_input=False)
