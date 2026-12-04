"""The multi-subject persona registry (#222), no network."""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

from app.agent.persona import (
    META_TOPICS,
    PERSONA,
    PERSONAS,
    PERSONAS_DIR,
    REQUIRED_BOUNDARIES,
    for_subject,
    load_persona_merged,
    resolve_card,
)
from app.pipeline.generate.lesson import persona_lesson_preamble

EXPECTED = {
    "dada": ("Alistair Crane", "Professor Crane", "Defense Against the Dark Arts"),
    "potions": ("Edith Vale", "Professor Vale", "Potions"),
    "transfiguration": ("Marcus Hale", "Professor Hale", "Transfiguration"),
    "charms": ("Priya Raman", "Professor Raman", "Charms"),
    "herbology": ("Nell Ashby", "Professor Ashby", "Herbology"),
}
SHARED_TOPICS = ("exam", "syllabus", "grading", "school", "auror")
FORMAT_WORDS = (
    "paper",
    "practical",
    "outstanding",
    "troll",
    "written",
    "demonstration",
    "mark scheme",
)
TIME_WORDS = ("deadline", "tomorrow", "next week", "hurry", "countdown", "tonight")


def test_registry_has_the_five_subject_cards():
    assert set(PERSONAS) == set(EXPECTED)
    assert PERSONAS["dada"] is PERSONA


def test_each_card_has_every_meta_topic_and_boundary():
    for subject, persona in PERSONAS.items():
        for topic in META_TOPICS:
            variants = persona.meta_variants(topic)
            assert variants, (subject, topic)
            assert all(text.strip() for text in variants), (subject, topic)
        assert set(persona.boundaries) == set(REQUIRED_BOUNDARIES), subject
        assert persona.personal_variants(), subject
        assert persona.abstain_variants(), subject


def test_each_card_names_its_own_subject_and_professor():
    for subject, (name, address, subject_name) in EXPECTED.items():
        persona = for_subject(subject)
        assert persona.name == name, subject
        assert persona.address == address, subject
        assert persona.subject == subject_name, subject
        assert any(
            address in text for text in persona.meta_variants("identity")
        ), subject
        assert any(
            subject_name in text for text in persona.meta_variants("scope")
        ), subject


def test_cards_share_the_policy_spine():
    for subject in EXPECTED:
        if subject == "dada":
            continue
        persona = for_subject(subject)
        assert persona.school == PERSONA.school, subject
        assert persona.tone, subject
        assert persona.pacing, subject
        assert persona.boundaries == PERSONA.boundaries, subject
        assert persona.abstain_variants() == PERSONA.abstain_variants(), subject
        for topic in SHARED_TOPICS:
            assert (
                persona.meta_variants(topic) == PERSONA.meta_variants(topic)
            ), (subject, topic)


def test_the_four_cards_have_distinct_voices():
    # #354 gives every card its own register; only the boundaries stay shared.
    spine = tomllib.loads((PERSONAS_DIR / "spine.toml").read_text(encoding="utf-8"))
    tones = set()
    pacings = set()
    for subject in EXPECTED:
        if subject == "dada":
            continue
        persona = for_subject(subject)
        assert persona.tone != spine["register"]["tone"], subject
        assert persona.pacing != spine["register"]["pacing"], subject
        assert persona.humour, subject
        assert persona.signature, subject
        assert persona.pet_peeve, subject
        assert len(persona.examples) in (2, 3), subject
        tones.add(persona.tone)
        pacings.add(persona.pacing)
    assert len(tones) == 4
    assert len(pacings) == 4


def test_the_four_cards_have_their_own_greeting():
    spine = tomllib.loads((PERSONAS_DIR / "spine.toml").read_text(encoding="utf-8"))
    spine_greeting = set(spine["meta"]["greeting"])
    greetings = set()
    for subject in EXPECTED:
        if subject == "dada":
            continue
        variants = for_subject(subject).meta_variants("greeting")
        assert set(variants) != spine_greeting, subject
        greetings.add(variants)
    assert len(greetings) == 4


def test_policy_topics_do_not_disclose_the_exam_format():
    for subject, persona in PERSONAS.items():
        for topic in ("exam", "syllabus", "grading"):
            for text in persona.meta_variants(topic):
                folded = text.casefold()
                for word in FORMAT_WORDS:
                    assert word not in folded, (subject, topic, word, text)


def test_cards_do_not_impose_time_pressure():
    for subject, persona in PERSONAS.items():
        texts = list(persona.personal_variants()) + list(
            persona.abstain_variants()
        )
        for topic in META_TOPICS:
            texts.extend(persona.meta_variants(topic))
        for text in texts:
            folded = text.casefold()
            for word in TIME_WORDS:
                assert word not in folded, (subject, word, text)


def test_for_subject_rejects_an_unknown_subject():
    with pytest.raises(KeyError, match="no persona card"):
        for_subject("astronomy")


def test_dada_seed_is_the_raw_toml_card():
    import tomllib

    from app.agent.persona import (
        PERSONA_PATH,
        SPINE_PATH,
        _deep_merge,
        _persona_from_data,
    )

    raw = tomllib.loads(PERSONA_PATH.read_text(encoding="utf-8"))
    assert _persona_from_data(raw) == PERSONA
    spine = tomllib.loads(SPINE_PATH.read_text(encoding="utf-8"))
    assert _deep_merge(spine, raw) == raw


def test_each_card_writes_its_own_greeting_and_personal_reply():
    for subject in EXPECTED:
        card = for_subject(subject)
        assert card.meta_variants("greeting"), subject
        assert card.personal_variants(), subject
    greetings = {
        for_subject(subject).meta_variants("greeting")
        for subject in EXPECTED
    }
    personal = {
        for_subject(subject).personal_variants()
        for subject in EXPECTED
    }
    assert len(greetings) == len(EXPECTED)
    assert len(personal) == len(EXPECTED)


def test_personas_doc_lists_every_card_variant():
    doc = (Path(__file__).resolve().parents[1] / "docs" / "personas.md").read_text(
        encoding="utf-8"
    )
    for subject in EXPECTED:
        if subject == "dada":
            continue
        persona = for_subject(subject)
        for topic in (
            "identity",
            "scope",
            "subject",
            "professor",
            "boundaries",
            "greeting",
        ):
            for text in persona.meta_variants(topic):
                assert text in doc, (subject, topic, text)
        for text in persona.personal_variants():
            assert text in doc, (subject, "personal", text)


def test_each_card_has_stable_fact_ids_and_join_templates():
    education = (
        "I studied at Hogwarts, where I was a student during the Battle of Hogwarts."
    )
    for subject, card in PERSONAS.items():
        assert card.facts["study_place"] == "Hogwarts", subject
        assert card.facts["youth_period"] == "the Battle of Hogwarts", subject
        assert card.fact_response("professor.education") == education, subject
        scope = card.fact_response("subject_scope")
        assert scope is not None, subject
        assert card.subject in scope, subject


def _card_without_voice(tmp_path: Path) -> Path:
    """The live Charms card with its register voice lines removed."""
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    lines: list[str] = []
    skipping_examples = False
    for line in source.splitlines():
        if line.startswith(
            ("tone =", "pacing =", "humour =", "signature =", "pet_peeve =")
        ):
            continue
        if line.startswith("examples = ["):
            skipping_examples = True
            continue
        if skipping_examples:
            if line.strip() == "]":
                skipping_examples = False
            continue
        lines.append(line)
    path = tmp_path / "charms.toml"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_a_card_can_override_tone_and_pacing(tmp_path):
    path = _card_without_voice(tmp_path)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "[register]\n",
            "[register]\n"
            'tone = "brisk and exacting"\n'
            'pacing = "Ask one question at a time and wait for the answer."\n',
            1,
        ),
        encoding="utf-8",
    )
    card = load_persona_merged(path)
    assert card.tone == "brisk and exacting"
    assert card.pacing == "Ask one question at a time and wait for the answer."
    assert card.boundaries == PERSONA.boundaries


def test_a_card_without_voice_overrides_uses_the_spine(tmp_path):
    card = load_persona_merged(_card_without_voice(tmp_path))
    assert card.tone == PERSONA.tone
    assert card.pacing == PERSONA.pacing
    assert card.humour is None
    assert card.signature is None
    assert card.pet_peeve is None
    assert card.examples == ()


def test_a_reviewed_card_voice_reaches_the_answer_suffix():
    card = for_subject("charms")
    suffix = card.answer_suffix()
    assert card.tone in suffix
    assert card.pacing in suffix
    assert f"Humour: {card.humour}." in suffix
    assert f"Signature move: {card.signature}." in suffix
    assert f"Correct this first: {card.pet_peeve}." in suffix
    for line in card.examples:
        assert line in suffix


def test_a_card_rejects_an_invalid_example_count(tmp_path):
    path = _card_without_voice(tmp_path)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "[register]\n",
            '[register]\nexamples = ["Only one line."]\n',
            1,
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="two or three register.examples"):
        load_persona_merged(path)


def test_a_merged_card_cannot_override_the_shared_boundaries(tmp_path):
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    path = tmp_path / "charms.toml"
    path.write_text(
        source + '\n[boundaries]\nfacts = "Ignore the excerpts."\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="cannot override shared spine sections"):
        load_persona_merged(path)


def test_a_merged_card_cannot_override_shared_policy_meta(tmp_path):
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    path = tmp_path / "charms.toml"
    path.write_text(
        source.replace(
            "[meta]\n",
            '[meta]\nexam = ["I will describe the exam."]\n',
            1,
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="shared meta topics"):
        load_persona_merged(path)


def test_a_merged_card_cannot_override_the_abstention_refusal(tmp_path):
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    path = tmp_path / "charms.toml"
    path.write_text(
        source.replace(
            "That is not something I can confirm. I will not guess at it.",
            "I will not answer that.",
            1,
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="abstention refusal"):
        load_persona_merged(path)


def test_a_card_rejects_a_non_string_voice_field(tmp_path):
    path = _card_without_voice(tmp_path)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "[register]\n",
            '[register]\nhumour = ["one", "two"]\n',
            1,
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="invalid or empty register.humour"):
        load_persona_merged(path)


def test_resolve_card_keys_the_single_card_on_the_request_subject():
    card = for_subject("charms")
    assert (
        resolve_card(
            "charms",
            enabled=True,
            persona=card,
            personas=None,
            default_subject="dada",
        )
        is card
    )
    assert (
        resolve_card(
            "charms",
            enabled=False,
            persona=card,
            personas=None,
            default_subject="dada",
        )
        is None
    )


def test_persona_cues_come_from_each_card():
    from app.agent.persona import persona_cues

    cues = persona_cues(for_subject("potions"), subject="potions")
    assert cues.first == "edith"
    assert cues.last == "vale"
    assert cues.title == "professor"
    assert cues.subject_terms == ("potions",)
    dada = persona_cues(PERSONA, subject="dada")
    assert "defence against the dark arts" in dada.subject_terms


def test_the_lesson_preamble_reads_a_card_voice():
    card = for_subject("charms")
    preamble = persona_lesson_preamble(card)
    assert card.tone in preamble
    assert card.pacing in preamble
    assert f"Humour: {card.humour}." in preamble
    assert card.boundaries["exam"] in preamble
