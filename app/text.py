"""Small text normalisers shared by the answer cache and the frame choice."""

from __future__ import annotations

import re

_PUNCTUATION = re.compile(r"[^\w\s]")
_SPACES = re.compile(r"\s+")


def normalize_question(question: str) -> str:
    """Lowercase, drop punctuation and collapse whitespace.

    The answer cache keys on this form. Any other per-question choice must use
    the same form, or two questions that share a cache entry could compose
    different prompts (#370 review).
    """
    return _SPACES.sub(" ", _PUNCTUATION.sub(" ", question.lower())).strip()
