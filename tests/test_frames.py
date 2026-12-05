"""Split-frame voice bank tests (#370).

The frames are reviewed content, so these tests pin the shape, the no-fact rule
and the prompt positions. They never assert a specific reviewed line's wording
beyond the bank's own contents.
"""

from __future__ import annotations

import dataclasses
import re
import tomllib

import pytest

from app.agent.persona import PERSONA_SUBJECTS, PERSONAS
from app.pipeline.generate.frames import (
    FRAME_VERSION,
    FRAMES_PATH,
    FrameBank,
    answer_parts,
    answer_scope,
    closer_instruction,
    frame_choice,
    frames,
    lesson_parts,
    load_frames,
    opener_instruction,
    validate_coverage,
)
from app.pipeline.generate.guards import INSTRUCTION_HIERARCHY
from app.pipeline.generate.lesson import LESSON_TUTOR, lesson_system_prompts


def _write(tmp_path, body: str):
    path = tmp_path / "voice_frames.toml"
    path.write_text(body, encoding="utf-8")
    return path


def test_the_shipped_bank_covers_every_professor() -> None:
    bank = frames()
    assert FRAMES_PATH.exists()
    assert set(bank.subjects()) == set(PERSONA_SUBJECTS)


def test_the_shipped_bank_has_no_numbers_or_citations() -> None:
    for subject in frames().subjects():
        for line in (*frames().openers[subject], *frames().closers[subject]):
            assert not any(character.isdigit() for character in line)
            assert "[" not in line and "]" not in line


def test_load_rejects_a_wrong_version(tmp_path) -> None:
    path = _write(
        tmp_path,
        'version = "v0"\n[subjects.dada]\nopeners = ["a", "b"]\nclosers = ["c", "d"]\n',
    )
    with pytest.raises(ValueError, match="expected frame version"):
        load_frames(path)


def test_load_rejects_a_short_bank(tmp_path) -> None:
    path = _write(
        tmp_path,
        f'version = "{FRAME_VERSION}"\n'
        "[subjects.dada]\nopeners = [\"one\"]\nclosers = [\"two\"]\n",
    )
    with pytest.raises(ValueError, match="at least"):
        load_frames(path)


def test_load_rejects_a_number_in_a_frame(tmp_path) -> None:
    path = _write(
        tmp_path,
        f'version = "{FRAME_VERSION}"\n'
        "[subjects.dada]\n"
        "openers = [\"Add 3 measures.\", \"Second line.\"]\n"
        "closers = [\"What did you measure?\", \"Why?\"]\n",
    )
    with pytest.raises(ValueError, match="number or citation"):
        load_frames(path)


def test_load_rejects_a_citation_in_a_frame(tmp_path) -> None:
    path = _write(
        tmp_path,
        f'version = "{FRAME_VERSION}"\n'
        "[subjects.dada]\n"
        "openers = [\"See [mat:x].\", \"Second line.\"]\n"
        "closers = [\"What did you measure?\", \"Why?\"]\n",
    )
    with pytest.raises(ValueError, match="number or citation"):
        load_frames(path)


def test_load_rejects_a_multiline_frame(tmp_path) -> None:
    path = _write(
        tmp_path,
        f'version = "{FRAME_VERSION}"\n'
        "[subjects.dada]\n"
        'openers = ["one\\ntwo", "second"]\n'
        'closers = ["three", "four"]\n',
    )
    with pytest.raises(ValueError, match="one line"):
        load_frames(path)


def test_pick_cycles_and_fails_loudly_for_a_missing_subject() -> None:
    bank = load_frames()
    assert bank.pick("potions", 0) == bank.pick("potions", len(bank.openers["potions"]))
    with pytest.raises(ValueError, match="no reviewed voice frame"):
        bank.pick("muggle-studies", 0)


def test_frame_choice_is_stable_and_varies_by_question() -> None:
    same = "What is a Boggart?"
    # Same normalisation as the answer cache: punctuation and whitespace drop.
    assert frame_choice(same) == frame_choice("  what is a boggart  ")
    assert frame_choice("Who trims the wick?!") == frame_choice("Who trims the wick")
    choices = {frame_choice(f"Question {index}") for index in range(40)}
    assert len(choices) > 1


def test_answer_scope_covers_the_card_grounding_rules() -> None:
    bank = load_frames()
    card = PERSONAS["potions"]
    edited = dataclasses.replace(
        card, boundaries={**card.boundaries, "exam": "A changed rule."}
    )
    assert answer_scope(bank, subject="potions", persona=card) == answer_scope(
        bank, subject="potions", persona=card
    )
    assert answer_scope(bank, subject="potions", persona=card) != answer_scope(
        bank, subject="potions", persona=edited
    )


def test_validate_coverage_rejects_a_missing_subject() -> None:
    bank = load_frames()
    validate_coverage(bank, PERSONA_SUBJECTS)
    with pytest.raises(ValueError, match="no frame for"):
        validate_coverage(bank, (*PERSONA_SUBJECTS, "muggle-studies"))


def test_the_shipped_bank_has_no_professor_names() -> None:
    bank = load_frames()
    names = {
        token.lower()
        for persona in PERSONAS.values()
        for token in (persona.address, persona.name, *persona.name.split())
        if token.strip()
    }
    for subject in bank.subjects():
        for line in (*bank.openers[subject], *bank.closers[subject]):
            for name in names:
                assert not re.search(rf"\b{re.escape(name)}\b", line.lower()), (
                    subject,
                    name,
                    line,
                )


def test_lesson_parts_use_the_reviewed_lines_for_that_question() -> None:
    bank = load_frames()
    question = "What is a Boggart?"
    index = frame_choice(question) % len(bank.openers["dada"])
    opener, closer = lesson_parts(bank, subject="dada", question=question)
    assert opener == opener_instruction(bank.openers["dada"][index])
    assert closer == closer_instruction(bank.closers["dada"][index])


def test_lesson_prompt_order_keeps_the_hierarchy_first() -> None:
    bank = load_frames()
    opener, closer = lesson_parts(bank, subject="potions", question="What is a bezoar?")
    system, retry = lesson_system_prompts("in_pack", frame=(opener, closer))
    for prompt in (system, retry):
        assert prompt.startswith(f"{INSTRUCTION_HIERARCHY}\n\n{opener}")
        assert LESSON_TUTOR not in prompt
        assert prompt.endswith(closer)
        assert prompt.index(opener) < prompt.index("Teach only from the lesson notes")
        assert prompt.index(closer) > prompt.index("Every paragraph that makes")


def test_lesson_prompt_frame_covers_every_scope() -> None:
    bank = load_frames()
    opener, closer = lesson_parts(bank, subject="charms", question="Why the flick?")
    for scope in ("in_pack", "mixed", "off_pack"):
        system, _ = lesson_system_prompts(scope, frame=(opener, closer))
        assert system.startswith(f"{INSTRUCTION_HIERARCHY}\n\n{opener}")
        assert system.endswith(closer)


def test_a_frame_replaces_the_voice_but_keeps_the_card_rules() -> None:
    bank = load_frames()
    card = PERSONAS["dada"]
    opener, closer = lesson_parts(bank, subject="dada", question="What is a Boggart?")
    framed, retry = lesson_system_prompts("in_pack", persona=card, frame=(opener, closer))
    integrated, _ = lesson_system_prompts("in_pack", persona=card)
    rules = card.grounding_rules(notes=True)
    for prompt in (framed, retry):
        assert prompt.startswith(f"{INSTRUCTION_HIERARCHY}\n\n{opener}")
        assert prompt.endswith(closer)
        assert rules in prompt
        assert card.boundaries["exam"] in prompt
        assert prompt.index(rules) < prompt.index(closer)
    assert "Professor" not in framed
    assert "Professor" in integrated
    assert closer not in integrated


def test_answer_parts_keep_the_grounding_rules_and_the_frame() -> None:
    bank = load_frames()
    card = PERSONAS["potions"]
    question = "What is Polyjuice Potion?"
    opener, closer = lesson_parts(bank, subject="potions", question=question)
    prefix, suffix = answer_parts(
        bank, subject="potions", persona=card, question=question
    )
    assert prefix == opener
    assert suffix.endswith(closer)
    assert card.grounding_rules() in suffix
    assert suffix.index(card.grounding_rules()) < suffix.index(closer)
    # The frame replaces the voice lines; the address is not repeated.
    assert card.address not in prefix
    assert card.address not in suffix


def test_frame_scope_tracks_the_lines() -> None:
    base = FrameBank(
        version="voice-frames-v2",
        openers={"dada": ("One.", "Two.")},
        closers={"dada": ("Three.", "Four.")},
    )
    edited = FrameBank(
        version="voice-frames-v2",
        openers={"dada": ("One.", "Changed.")},
        closers={"dada": ("Three.", "Four.")},
    )
    assert base.scope("dada") != edited.scope("dada")


def test_answer_scope_tracks_the_frame_template_version(monkeypatch) -> None:
    import app.pipeline.generate.frames as frames_module

    card = PERSONAS["potions"]
    before = answer_scope(load_frames(), subject="potions", persona=card)
    monkeypatch.setattr(frames_module, "FRAME_TEMPLATE_VERSION", "frame-templates-v2")
    after = answer_scope(load_frames(), subject="potions", persona=card)
    assert before != after


def test_the_bank_file_is_readable_toml_with_a_version() -> None:
    data = tomllib.loads(FRAMES_PATH.read_text(encoding="utf-8"))
    assert data["version"] == frames().version
