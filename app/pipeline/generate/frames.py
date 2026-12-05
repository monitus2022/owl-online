"""Reviewed split-frame voice bank (#370).

The split-frame prompt keeps the grounded core neutral and wraps it in a short,
reviewed persona opener and closer. The frames carry voice only: no facts, no
numbers, no names, no citations and no claim about the world. They live in
`config/voice_frames.toml`, so a frame edit is a reviewed content change with one
owner rather than a prompt change buried in code.

A claim in the frame is expensive: the lesson faithfulness judge counts an
unsupported claim as unfaithful even when the body cites the notes. That is why
the loader and the reviewed bank prefer imperatives, prohibitions and questions.


The lesson route and the corpus answer route read the frame. Practice and
feedback keep the integrated card until their own slice is measured.
"""

from __future__ import annotations

import hashlib
import re
import tomllib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from app.text import normalize_question

if TYPE_CHECKING:
    from app.agent.persona import Persona

REPO_ROOT = Path(__file__).resolve().parents[3]
FRAMES_PATH = REPO_ROOT / "config" / "voice_frames.toml"
FRAME_VERSION = "voice-frames-v4"
FRAME_TEMPLATE_VERSION = "frame-templates-v1"
MIN_FRAMES = 2
_DIGIT = re.compile(r"\d")
_CITATION = re.compile(r"[\[\]]")


@dataclass(frozen=True)
class FrameBank:
    """Reviewed openers and closers, one pair per subject and choice."""

    version: str
    openers: dict[str, tuple[str, ...]]
    closers: dict[str, tuple[str, ...]]

    def subjects(self) -> tuple[str, ...]:
        return tuple(sorted(set(self.openers) & set(self.closers)))

    def scope(self, subject: str) -> str:
        """A short fingerprint of one subject's frames for the answer cache.

        A frame edit changes the answer prompt, so it must invalidate a cached
        corpus answer the same way a model or index change does.
        """
        openers = self.openers.get(subject, ())
        closers = self.closers.get(subject, ())
        payload = "\n".join((self.version, *openers, *closers))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]

    def pick(self, subject: str, choice: int = 0) -> tuple[str, str]:
        """The frame pair for one subject and choice.

        A missing subject fails loudly: a room without a frame would silently
        fall back to a generic voice and hide the gap.
        """
        openers = self.openers.get(subject) or ()
        closers = self.closers.get(subject) or ()
        if not openers or not closers:
            raise ValueError(f"no reviewed voice frame for subject {subject!r}")
        return openers[choice % len(openers)], closers[choice % len(closers)]


def _lines(path: Path, subject: str, key: str, value: object) -> tuple[str, ...]:
    if (
        not isinstance(value, list)
        or len(value) < MIN_FRAMES
        or not all(isinstance(line, str) and line.strip() for line in value)
    ):
        raise ValueError(
            f"{path}: {subject}.{key} needs at least {MIN_FRAMES} non-empty strings"
        )
    lines = tuple(line.strip() for line in value)
    for line in lines:
        if "\n" in line:
            raise ValueError(f"{path}: {subject}.{key} must be one line each")
        if _DIGIT.search(line) or _CITATION.search(line):
            raise ValueError(
                f"{path}: {subject}.{key} carries a number or citation marker: "
                f"{line!r}"
            )
    return lines


def load_frames(path: Path = FRAMES_PATH) -> FrameBank:
    """Read and validate the reviewed frame bank.

    Shape and the no-fact rule fail at load: a frame that carries a number or a
    citation marker would put a fact or a citation in the persona line, which is
    exactly what the split frame exists to keep out.
    """
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    version = data.get("version")
    if version != FRAME_VERSION:
        raise ValueError(
            f"{path}: expected frame version {FRAME_VERSION!r}, got {version!r}"
        )
    subjects = data.get("subjects")
    if not isinstance(subjects, dict) or not subjects:
        raise ValueError(f"{path}: 'subjects' must be a non-empty table")
    openers: dict[str, tuple[str, ...]] = {}
    closers: dict[str, tuple[str, ...]] = {}
    for subject, entry in subjects.items():
        if not isinstance(entry, dict):
            raise ValueError(f"{path}: subject {subject!r} must be a table")
        openers[subject] = _lines(path, subject, "openers", entry.get("openers"))
        closers[subject] = _lines(path, subject, "closers", entry.get("closers"))
    return FrameBank(version=version, openers=openers, closers=closers)


@lru_cache(maxsize=1)
def frames() -> FrameBank:
    """The loaded bank, read once per process like the persona cards."""
    return load_frames()


def frame_choice(question: str) -> int:
    """A stable frame choice per question.

    The normalisation matches the answer cache, so two questions that share a
    cache key also share a frame. Without that, a cached answer could be served
    for a request that would have composed a different prompt.
    """
    digest = hashlib.sha256(normalize_question(question).encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big")


def opener_instruction(opener: str) -> str:
    return f'Open your answer with this line, exactly: "{opener}"'


def closer_instruction(closer: str) -> str:
    return f'Close with this question, exactly: "{closer}"'


def validate_coverage(bank: FrameBank, subjects: tuple[str, ...]) -> None:
    """Fail loudly if a registered subject has no reviewed frame."""
    missing = sorted(set(subjects) - set(bank.subjects()))
    if missing:
        raise ValueError(
            "voice_frames has no frame for: " + ", ".join(missing)
        )


def answer_scope(bank: FrameBank, *, subject: str, persona: Persona) -> str:
    """The answer-cache scope for a framed subject.

    Covers the frame lines and the card grounding rules, because both are in the
    answer prompt. A frame or boundary edit changes the scope and invalidates
    cached answers.
    """
    payload = (
        f"{FRAME_TEMPLATE_VERSION}\n{bank.scope(subject)}\n"
        f"{persona.grounding_rules()}"
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:8]


def lesson_parts(
    bank: FrameBank, *, subject: str, question: str
) -> tuple[str, str]:
    """The reviewed opener and closer for one question.

    The same question always picks the same pair, so a retry, a cache and an
    eval replay compose the same prompt; different questions rotate the bank.
    """
    opener, closer = bank.pick(subject, frame_choice(question))
    return opener_instruction(opener), closer_instruction(closer)


def answer_parts(
    bank: FrameBank, *, subject: str, persona: Persona, question: str
) -> tuple[str, str]:
    """The framed voice for the corpus answer path, with the shared rules kept.

    The frame replaces only the card's voice lines. The grounding, advice,
    record and exam rules stay attached to the closer, so the framed answer is
    compared against the integrated card on voice alone, not on a weaker
    contract. The student and conversation notes may follow the closer.
    """
    opener, closer = lesson_parts(bank, subject=subject, question=question)
    # The closer is the last persona line; the student and conversation notes
    # may follow it in ask().
    return opener, f"{persona.grounding_rules()} {closer}"


__all__ = [
    "FRAME_VERSION",
    "FRAMES_PATH",
    "FRAME_TEMPLATE_VERSION",
    "FrameBank",
    "answer_parts",
    "answer_scope",
    "closer_instruction",
    "frame_choice",
    "frames",
    "lesson_parts",
    "load_frames",
    "opener_instruction",
    "validate_coverage",
]
