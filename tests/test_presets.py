"""Starter-prompt routing (#163) and room-copy ownership (#355).

The canonical starter strings and the per-subject `room` block live in
`web/src/data/subjects.ts`; the persona cards under `config/` own the scripted
conversation. This file mirrors the starters string-for-string and checks that
no room line is also a card line. The routing tests run the real deterministic
router, with no model or retrieval.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

from app.agent.router import route

REPO = Path(__file__).resolve().parents[1]
SUBJECTS_TS = REPO / "web" / "src" / "data" / "subjects.ts"
ROOM_FIELD = re.compile(r'\b(greeting|abstain|placeholder):\s*(?:\n\s*)?"([^"]+)"')
ROOM_BLOCK = re.compile(r"room:\s*\{(.*?)\n\s*\},", re.DOTALL)

# The frontend subject names, in the same spelling as web/src/data/subjects.ts.
SUBJECT_NAMES = {
    "dada": "Defence Against the Dark Arts",
    "potions": "Potions",
    "transfiguration": "Transfiguration",
    "charms": "Charms",
    "herbology": "Herbology",
}

STARTERS_ON = {
    subject: [
        "Who are you?",
        f"What is {name}?",
        *(["What will be on the exam?"] if subject == "dada" else []),
    ]
    for subject, name in SUBJECT_NAMES.items()
}
STARTERS_OFF = {
    subject: [f"What is {name}?"]
    for subject, name in SUBJECT_NAMES.items()
}
PRACTICE_STARTERS = {
    subject: [f"Give me a practice question on {name}."]
    for subject, name in SUBJECT_NAMES.items()
}


def _route(
    question: str,
    subject: str,
    *,
    persona: bool,
    requested_mode: str = "auto",
) -> dict[str, object]:
    state: dict[str, str] = {"question": question, "subject": subject}
    if requested_mode != "auto":
        state["requested_mode"] = requested_mode
    return route(state, persona=persona)


@pytest.mark.parametrize("subject", SUBJECT_NAMES)
def test_persona_on_starters_route(subject):
    name = SUBJECT_NAMES[subject]
    for prompt in STARTERS_ON[subject]:
        update = _route(prompt, subject, persona=True)
        if prompt == "Who are you?":
            expected_mode, expected_topic = "meta", "identity"
        elif prompt == f"What is {name}?":
            expected_mode, expected_topic = "meta", "subject"
        else:
            expected_mode, expected_topic = "policy", "exam"
        assert update["mode"] == expected_mode, (
            f"{prompt!r} in {subject} routed {update['mode']}; update "
            "web/src/data/subjects.ts and tests/test_presets.py together"
        )
        if expected_topic is not None:
            assert update.get("meta_topic") == expected_topic, prompt


@pytest.mark.parametrize("subject", SUBJECT_NAMES)
def test_practice_starter_routes_to_practice(subject):
    prompt = PRACTICE_STARTERS[subject][0]
    inferred = _route(prompt, subject, persona=True)
    assert inferred["mode"] == "practice", (
        f"{prompt!r} in {subject} routed {inferred['mode']}; update "
        "web/src/data/subjects.ts and tests/test_presets.py together"
    )
    explicit = _route(prompt, subject, persona=True, requested_mode="practice")
    assert explicit["mode"] == "practice"
    off = _route(prompt, subject, persona=False, requested_mode="practice")
    assert off["mode"] == "practice"


@pytest.mark.parametrize("subject", SUBJECT_NAMES)
def test_persona_off_starters_route(subject):
    name = SUBJECT_NAMES[subject]
    for prompt in STARTERS_OFF[subject]:
        update = _route(prompt, subject, persona=False)
        assert update["mode"] == "answer", (
            f"{prompt!r} in {subject} routed {update['mode']}; update "
            "web/src/data/subjects.ts and tests/test_presets.py together"
        )
        assert prompt == f"What is {name}?"


@pytest.mark.parametrize("subject", SUBJECT_NAMES)
def test_off_state_never_offers_identity_or_exam(subject):
    assert "Who are you?" not in STARTERS_OFF[subject]
    assert "What will be on the exam?" not in STARTERS_OFF[subject]
    # The off-state routes document why: identity falls through to the corpus,
    # and the exam string hits the policy refusal rather than a persona reply.
    assert _route("Who are you?", subject, persona=False)["mode"] == "answer"
    assert _route("What will be on the exam?", subject, persona=False)["mode"] == "policy"


def _room_copy() -> list[dict[str, str]]:
    """The static room-chrome strings, read from the frontend source (#355)."""
    rooms: list[dict[str, str]] = []
    for block in ROOM_BLOCK.findall(SUBJECTS_TS.read_text(encoding="utf-8")):
        fields = ROOM_FIELD.findall(block)
        assert len(fields) == 3, f"room block did not parse three fields: {block!r}"
        room = dict(fields)
        assert set(room) == {"greeting", "abstain", "placeholder"}, room
        rooms.append(room)
    return rooms


def _card_strings(value: object) -> set[str]:
    if isinstance(value, str):
        return {value}
    if isinstance(value, dict):
        return {line for item in value.values() for line in _card_strings(item)}
    if isinstance(value, list):
        return {line for item in value for line in _card_strings(item)}
    return set()


def _card_lines() -> set[str]:
    """Every string in the persona cards, including facts and examples."""
    lines: set[str] = set()
    cards = [REPO / "config" / "persona.toml", *sorted(REPO.glob("config/personas/*.toml"))]
    for path in cards:
        lines.update(_card_strings(tomllib.loads(path.read_text(encoding="utf-8"))))
    return lines


def test_room_copy_has_one_owner_and_is_distinct():
    rooms = _room_copy()
    assert len(rooms) == len(SUBJECT_NAMES)
    for field in ("greeting", "abstain", "placeholder"):
        assert len({room[field] for room in rooms}) == len(rooms), field

    # The card owns the refusal; the room note only explains the source. If the
    # note repeats the refusal, the student reads two refusals in one turn.
    for room in rooms:
        assert "will not guess" not in room["abstain"].lower(), room["abstain"]

    card_lines = _card_lines()
    for room in rooms:
        for line in room.values():
            assert line not in card_lines, (
                f"room copy {line!r} is also a card line; a line has one owner"
            )
