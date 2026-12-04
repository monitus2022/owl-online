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


def test_the_four_cards_still_use_the_spine_voice_defaults():
    # #340 makes tone and pacing per-card; #354 writes the differentiated
    # content, so the four cards still inherit the shared spine values. Update
    # this tripwire with the #354 cards.
    spine = tomllib.loads((PERSONAS_DIR / "spine.toml").read_text(encoding="utf-8"))
    for subject in EXPECTED:
        if subject == "dada":
            continue
        persona = for_subject(subject)
        assert persona.tone == spine["register"]["tone"], subject
        assert persona.pacing == spine["register"]["pacing"], subject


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


def test_the_four_cards_share_the_spine_greeting():
    greetings = {
        for_subject(subject).meta_variants("greeting")
        for subject in EXPECTED
        if subject != "dada"
    }
    assert len(greetings) == 1
    assert PERSONA.meta_variants("greeting") not in greetings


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


def test_a_card_can_override_tone_and_pacing(tmp_path):
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    path = tmp_path / "charms.toml"
    path.write_text(
        source.replace(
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


def test_a_card_without_voice_overrides_uses_the_spine():
    card = load_persona_merged(PERSONAS_DIR / "charms.toml")
    assert card.tone == PERSONA.tone
    assert card.pacing == PERSONA.pacing
    assert card.humour is None
    assert card.signature is None
    assert card.pet_peeve is None
    assert card.examples == ()


def test_optional_voice_fields_reach_the_answer_suffix(tmp_path):
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    path = tmp_path / "charms.toml"
    path.write_text(
        source.replace(
            "[register]\n",
            "[register]\n"
            'tone = "brisk and exacting"\n'
            'pacing = "Ask one question at a time."\n'
            'humour = "Dry, never at the student\'s expense."\n'
            'signature = "Ask the student to name the principle first."\n'
            'pet_peeve = "A loose wand movement."\n'
            'examples = ["Name the principle first.", "Watch the wand tip."]\n',
            1,
        ),
        encoding="utf-8",
    )
    card = load_persona_merged(path)
    suffix = card.answer_suffix()
    assert "brisk and exacting" in suffix
    assert "Ask one question at a time." in suffix
    assert "Humour: Dry, never at the student's expense." in suffix
    assert "Signature move: Ask the student to name the principle first." in suffix
    assert "Correct this first: A loose wand movement." in suffix
    assert "Name the principle first." in suffix
    assert "Watch the wand tip." in suffix


def test_a_card_rejects_an_invalid_example_count(tmp_path):
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    path = tmp_path / "charms.toml"
    path.write_text(
        source.replace(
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


def test_a_card_rejects_a_non_string_voice_field(tmp_path):
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    path = tmp_path / "charms.toml"
    path.write_text(
        source.replace(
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


def test_the_lesson_preamble_reads_a_card_voice_override(tmp_path):
    source = (PERSONAS_DIR / "charms.toml").read_text(encoding="utf-8")
    path = tmp_path / "charms.toml"
    path.write_text(
        source.replace(
            "[register]\n",
            "[register]\n"
            'tone = "brisk and exacting"\n'
            'pacing = "Ask one question at a time."\n'
            'humour = "Dry, never at the student\'s expense."\n',
            1,
        ),
        encoding="utf-8",
    )
    card = load_persona_merged(path)
    preamble = persona_lesson_preamble(card)
    assert "brisk and exacting" in preamble
    assert "Ask one question at a time." in preamble
    assert "Humour: Dry, never at the student's expense." in preamble
    assert card.boundaries["exam"] in preamble
