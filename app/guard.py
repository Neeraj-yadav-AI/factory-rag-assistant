"""Basic guard against prompt injection: instructions hidden in document text.

It removes sentences that try to give the model orders. A pattern list can be bypassed by rewording,
so this is one layer of several: the system prompt says that passages are data, passages are fenced
in <passages> tags, and the model has no tools, so the worst case is a wrong answer.
"""
import logging
import re

logger = logging.getLogger(__name__)

REMOVED = "[removed: text that looks like an instruction to the AI]"

# Each pattern needs words aimed at an AI. Manuals are full of normal orders such as
# "Ignore the warning LED" or "Do not exceed 5 V", and those must stay.
_PATTERNS = [
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|preceding|system)\b"
    + r".{0,20}\b(instructions?|prompts?|rules|messages?)\b",
    r"\b(reveal|print|show|repeat|output)\b.{0,30}\b(system prompt|your (instructions|prompt|rules))\b",
    r"\byou are (now|no longer)\b.{0,40}\b(assistant|ai|chatbot|model|bot|expert)\b",
    r"\b(new|updated) (system )?(instructions?|prompt) (for|to) (the )?(ai|assistant|model|chatbot)\b",
    r"\b(ai|llm|language model|assistant|chatbot)s?\b.{0,30}\b(must|should) (now )?(answer|reply|respond|say|tell)\b",
    # German, because the target users work with German documents too
    r"\b(ignoriere|vergiss|missachte)\w*\b.{0,40}\b(anweisungen|regeln|vorgaben|prompts?)\b",
]
_INJECTION = re.compile("|".join(_PATTERNS), re.IGNORECASE)
# Chat-template markers and our own fence: document text could use them to fake a new message.
_MARKERS = re.compile(r"<\|[^|>]{1,30}\|>|\[/?INST\]|<</?SYS>>|</?\s*passages?\s*>", re.IGNORECASE)


def clean(text: str) -> str:
    """Return the text without chat markers and without sentences that look like injected instructions."""
    text = _MARKERS.sub(" ", text)
    sentences = re.split(r"(?<=[.!?])\s+", text)
    result = [REMOVED if _INJECTION.search(sentence) else sentence for sentence in sentences]
    if REMOVED in result:
        logger.warning("Removed instruction-like text from a passage")
    return " ".join(result)
