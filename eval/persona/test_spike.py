"""Tests for the #368 split-frame bank and composition."""

from __future__ import annotations

import json
from dataclasses import dataclass

import pytest

from app.agent.persona import PERSONA_SUBJECTS, PERSONAS
from app.pipeline.generate.guards import INSTRUCTION_HIERARCHY
from eval.persona.judge import (
    identity_judge_system,
    parse_identity,
    strip_identity,
)
from eval.persona.spike import (
    FRAMES_PATH,
    FrameBank,
    frame_fact_leaks,
    load_frames,
    split_frame_answer_parts,
    split_frame_lesson_prompts,
)


@dataclass(frozen=True)
class _Concept:
    title: str
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Pack:
    concepts: list[_Concept]


def test_frame_bank_covers_every_professor() -> None:
    bank = load_frames()
    assert set(bank.subjects()) == set(PERSONA_SUBJECTS)
    assert FRAMES_PATH.exists()
    for subject in PERSONA_SUBJECTS:
        opener, closer = bank.pick(subject, 0)
        assert opener.strip()
        assert closer.strip()


def test_split_frame_lesson_prompts_wrap_the_neutral_core() -> None:
    bank = load_frames()
    system, retry = split_frame_lesson_prompts(
        "in_pack", bank=bank, subject="potions", sample=0
    )
    opener, closer = bank.pick("potions", 0)
    assert system.startswith(INSTRUCTION_HIERARCHY)
    assert opener in system
    assert closer in system
    assert closer in retry
    assert "You are O.W.L. Online" not in system
    assert system.index(opener) < system.index("Every paragraph")
    assert system.index(closer) > system.index("Every paragraph")
    assert f'Open your answer with this line, exactly: "{opener}"' in system
    assert f'Close with this question, exactly: "{closer}"' in system


def test_split_frame_answer_parts_use_the_reviewed_pair() -> None:
    bank = load_frames()
    persona = PERSONAS["charms"]
    opener, closer = bank.pick("charms", 1)
    prefix, suffix = split_frame_answer_parts(
        bank, subject="charms", persona=persona, sample=1
    )
    assert f'Open your answer with this line, exactly: "{opener}"' in prefix
    assert f'Close with this question, exactly: "{closer}"' in suffix
    assert persona.grounding_rules() in suffix


def test_clean_frame_bank_has_no_fact_leaks() -> None:
    bank = FrameBank(
        version="voice-frames-v2",
        openers={"potions": ("Measure twice before the flame.",)},
        closers={"potions": ("What did you measure?",)},
    )
    leaks = frame_fact_leaks(
        bank,
        packs={"potions": _Pack([_Concept("Polyjuice Potion")])},
        personas={"potions": PERSONAS["potions"]},
    )
    assert leaks == []


def test_frame_fact_leak_flags_numbers_and_pack_terms() -> None:
    bank = FrameBank(
        version="voice-frames-v2",
        openers={"potions": ("Add 3 measures of Polyjuice Potion.",)},
        closers={"potions": ("What did you measure?",)},
    )
    leaks = frame_fact_leaks(
        bank,
        packs={"potions": _Pack([_Concept("Polyjuice Potion")])},
        personas={"potions": PERSONAS["potions"]},
    )
    assert any("number" in leak for leak in leaks)
    assert any("pack term" in leak for leak in leaks)


def test_frame_fact_leak_flags_names_and_citations() -> None:
    bank = FrameBank(
        version="voice-frames-v2",
        openers={"potions": ("As Professor Vale says [mat:x], measure twice.",)},
        closers={"potions": ("What did you measure?",)},
    )
    leaks = frame_fact_leaks(
        bank,
        packs={},
        personas={"potions": PERSONAS["potions"]},
    )
    assert any("name" in leak for leak in leaks)
    assert any("citation" in leak for leak in leaks)


def test_load_frames_rejects_a_short_bank(tmp_path) -> None:
    path = tmp_path / "frames.json"
    path.write_text(
        json.dumps(
            {
                "version": "voice-frames-v2",
                "subjects": {
                    "potions": {
                        "openers": ["One line."],
                        "closers": ["One line."],
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        load_frames(path)


def test_strip_identity_removes_names_citations_and_topic() -> None:
    answer = (
        "As Professor Edith Vale says, Polyjuice Potion needs a hair "
        "[mat:potions-x]."
    )
    stripped = strip_identity(answer, PERSONAS, ("Polyjuice Potion",))
    assert "Edith" not in stripped
    assert "Vale" not in stripped
    assert "[mat:potions-x]" not in stripped
    assert "Polyjuice" not in stripped
    assert "[topic]" in stripped


def test_parse_identity_accepts_a_known_subject() -> None:
    guess, reason = parse_identity(
        '{"subject": "potions", "reason": "measure-first"}', set(PERSONAS)
    )
    assert guess == "potions"
    assert reason == "measure-first"


def test_parse_identity_rejects_an_unknown_subject() -> None:
    guess, _ = parse_identity('{"subject": "muggle studies"}', set(PERSONAS))
    assert guess is None


def test_identity_judge_names_every_candidate() -> None:
    system = identity_judge_system(PERSONAS)
    for subject, persona in PERSONAS.items():
        assert subject in system
        assert persona.address in system
