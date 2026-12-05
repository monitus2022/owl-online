"""Split-frame voice spike (#368): the eval-only fact-leak scan.

The frame bank, the composition and the prompt shapes live in production
(`app/pipeline/generate/frames.py`, `config/voice_frames.toml`, #370). The eval
reuses them so the spike measures the shipped prompt rather than a second copy.

This module keeps one eval-only check: the pack-aware fact scan, which needs the
published subject packs and cannot run inside the app loader.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from app.agent.persona import Persona
from app.knowledge.packs import SubjectPack
from app.pipeline.generate.frames import (
    FRAME_VERSION,
    FRAMES_PATH,
    FrameBank,
    closer_instruction,
    load_frames,
    opener_instruction,
)
from app.pipeline.generate.lesson import lesson_system_prompts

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


def split_frame_lesson_prompts(
    scope: object,
    *,
    bank: FrameBank,
    subject: str,
    persona: Persona | None = None,
    sample: int = 0,
) -> tuple[str, str]:
    """The split-frame lesson prompt, composed by the shipped path.

    `sample` cycles the bank for the eval; production hashes the question
    instead, so a replay is stable and different questions rotate.
    """
    opener, closer = bank.pick(subject, sample)
    return lesson_system_prompts(
        scope,
        persona=persona,
        frame=(opener_instruction(opener), closer_instruction(closer)),
    )


def split_frame_answer_parts(
    bank: FrameBank,
    *,
    subject: str,
    persona: Persona,
    sample: int = 0,
) -> tuple[str, str]:
    """The split-frame answer parts, with the card's grounding rules kept."""
    opener, closer = bank.pick(subject, sample)
    # Keep the closer last, the same as production and the lesson path.
    return (
        opener_instruction(opener),
        f"{persona.grounding_rules()} {closer_instruction(closer)}",
    )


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
