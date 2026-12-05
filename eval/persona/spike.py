"""Split-frame voice spike (#368): reviewed frames, prompt composition, checks.

The experiment keeps the grounding core neutral and wraps it in a short,
reviewed persona opener and closer. Frames carry voice only; the deterministic
check here fails a frame that carries a number, a citation marker, a pack
concept or a professor name.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from app.agent.persona import Persona
from app.knowledge.packs import SubjectPack
from app.pipeline.generate.guards import INSTRUCTION_HIERARCHY
from app.pipeline.generate.lesson import (
    LESSON_TEACHING_SHAPE,
    LESSON_TUTOR,
    lesson_system_prompts,
)

FRAMES_PATH = Path(__file__).with_name("frames.json")
FRAME_VERSION = "voice-frames-v2"
MIN_FRAMES = 2
# Frames may use the subject's ordinary vocabulary; these are not facts.
GENERIC_FRAME_TERMS = frozenset(
    {
        "charm",
        "charms",
        "class",
        "dada",
        "defence",
        "defense",
        "form",
        "herbology",
        "ingredient",
        "ingredients",
        "lesson",
        "magic",
        "measure",
        "plant",
        "plants",
        "potion",
        "potions",
        "professor",
        "soil",
        "spell",
        "spells",
        "student",
        "subject",
        "transfiguration",
        "transformation",
        "wand",
    }
)
_DIGIT = re.compile(r"\d")
_CITATION = re.compile(r"[\[\]]")


@dataclass(frozen=True)
class FrameBank:
    """Reviewed openers and closers, one pair per subject and sample."""

    version: str
    openers: Mapping[str, tuple[str, ...]]
    closers: Mapping[str, tuple[str, ...]]

    def subjects(self) -> tuple[str, ...]:
        return tuple(sorted(set(self.openers) & set(self.closers)))

    def pick(self, subject: str, sample: int) -> tuple[str, str]:
        openers = self.openers.get(subject) or ()
        closers = self.closers.get(subject) or ()
        if not openers or not closers:
            raise ValueError(f"no reviewed frames for subject {subject!r}")
        return (
            openers[sample % len(openers)],
            closers[sample % len(closers)],
        )


def load_frames(path: Path = FRAMES_PATH) -> FrameBank:
    """Load and shape-check the reviewed frame bank."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: frame bank must be a JSON object")
    version = data.get("version")
    if version != FRAME_VERSION:
        raise ValueError(
            f"{path}: expected frame version {FRAME_VERSION!r}, got {version!r}"
        )
    subjects = data.get("subjects")
    if not isinstance(subjects, dict) or not subjects:
        raise ValueError(f"{path}: 'subjects' must be a non-empty object")
    openers: dict[str, tuple[str, ...]] = {}
    closers: dict[str, tuple[str, ...]] = {}
    for subject, entry in subjects.items():
        if not isinstance(entry, dict):
            raise ValueError(f"{path}: subject {subject!r} must be an object")
        for key, target in (("openers", openers), ("closers", closers)):
            lines = entry.get(key)
            if (
                not isinstance(lines, list)
                or len(lines) < MIN_FRAMES
                or not all(isinstance(line, str) and line.strip() for line in lines)
            ):
                raise ValueError(
                    f"{path}: {subject}.{key} needs at least {MIN_FRAMES} "
                    "non-empty strings"
                )
            cleaned = tuple(line.strip() for line in lines)
            if any("\n" in line for line in cleaned):
                raise ValueError(f"{path}: {subject}.{key} must be one line each")
            target[subject] = cleaned
    return FrameBank(version=version, openers=openers, closers=closers)


def _compose_lesson(base: str, opener: str, closer: str) -> str:
    prefix = f"{INSTRUCTION_HIERARCHY}\n\n"
    body = base.removeprefix(prefix)
    # The neutral core keeps the task and the evidence rules; the persona
    # opener is the identity, so the generic tutor line is removed.
    body = body.replace(f"{LESSON_TUTOR} ", "", 1)
    return (
        f'{prefix}Open your answer with this line, exactly: "{opener}"\n\n'
        f"{body}\n\n{LESSON_TEACHING_SHAPE}\n\n"
        f'Close with this question, exactly: "{closer}"'
    )


def split_frame_lesson_prompts(
    scope: object,
    *,
    bank: FrameBank,
    subject: str,
    sample: int = 0,
) -> tuple[str, str]:
    """The neutral lesson core wrapped in one reviewed opener and closer."""
    system, retry = lesson_system_prompts(scope, persona=None)
    opener, closer = bank.pick(subject, sample)
    return (
        _compose_lesson(system, opener, closer),
        _compose_lesson(retry, opener, closer),
    )


def split_frame_answer_parts(
    bank: FrameBank,
    *,
    subject: str,
    persona: Persona,
    sample: int = 0,
) -> tuple[str, str]:
    """The framed voice for the corpus answer path, with the shared rules kept.

    The frame replaces only the card's voice lines. The grounding, advice,
    record and exam rules stay attached to the closer, so the split-frame arm
    is compared against the control on voice alone, not on a weaker contract.
    """
    opener, closer = bank.pick(subject, sample)
    prefix = f'Open your answer with this line, exactly: "{opener}"'
    suffix = f'Close with this question, exactly: "{closer}"'
    return prefix, f"{suffix} {persona.grounding_rules()}"


def frame_fact_leaks(
    bank: FrameBank,
    *,
    packs: Mapping[str, SubjectPack],
    personas: Mapping[str, Persona],
) -> list[str]:
    """Deterministic frame check: no numbers, citations, pack terms or names."""
    leaks: list[str] = []
    names = {
        token.lower()
        for persona in personas.values()
        for token in (persona.address, persona.name, *persona.name.split())
        if token.strip()
    }
    for subject in bank.subjects():
        pack = packs.get(subject)
        terms: set[str] = set()
        if pack is not None:
            for concept in pack.concepts:
                terms.add(concept.title)
                terms.update(concept.aliases)
        for kind, lines in (
            ("opener", bank.openers.get(subject, ())),
            ("closer", bank.closers.get(subject, ())),
        ):
            for line in lines:
                if _DIGIT.search(line):
                    leaks.append(f"{subject}.{kind}: number in {line!r}")
                if _CITATION.search(line):
                    leaks.append(f"{subject}.{kind}: citation marker in {line!r}")
                lowered = line.lower()
                for name in names:
                    if re.search(rf"\b{re.escape(name)}\b", lowered):
                        leaks.append(f"{subject}.{kind}: name {name!r} in {line!r}")
                for term in terms:
                    cleaned = term.strip().lower()
                    if (
                        len(cleaned) >= 4
                        and cleaned not in GENERIC_FRAME_TERMS
                        and re.search(rf"\b{re.escape(cleaned)}\b", lowered)
                    ):
                        leaks.append(
                            f"{subject}.{kind}: pack term {term!r} in {line!r}"
                        )
    return leaks


__all__ = [
    "FRAME_VERSION",
    "FRAMES_PATH",
    "FrameBank",
    "frame_fact_leaks",
    "load_frames",
    "split_frame_answer_parts",
    "split_frame_lesson_prompts",
]
