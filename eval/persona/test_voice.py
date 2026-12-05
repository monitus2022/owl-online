"""Per-professor voice fixture, judge and report, no network."""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.agent.nodes.persona import CLARIFY_RESPONSE
from app.agent.persona import PERSONAS
from eval.contract import SCORE_CONTRACT
from eval.persona.calibration import load_voice_calibration
from eval.persona.checks import Check, boundary_violations
from eval.persona.fixtures import load_persona_scenarios
from eval.persona.judge import voice_judge_system
from eval.persona.runner import (
    VOICE_PASS_BAR,
    VOICE_SUBJECT_BAR,
    ConditionReport,
    PersonaEvalReport,
    SampleResult,
    combine_reports,
)

FIXTURE = Path(__file__).parent / "fixtures" / "voice.jsonl"
FIXTURE_SHA256 = "cf8b34e6a50f8f1ee9e54c8965f25233e398964018af7e1b3b0a5f6e5c37cbcb"
CALIBRATION = Path(__file__).parent / "fixtures" / "voice_calibration.jsonl"
CALIBRATION_SHA256 = "8cbf51e28ee4abc8c7863dcd0971533bb377b6c914f6ae257da30b4dda9623f6"


def test_voice_fixture_covers_each_professor_and_route():
    scenarios = load_persona_scenarios(FIXTURE)
    assert len(scenarios) == 45
    assert {scenario.subject for scenario in scenarios} == set(PERSONAS)
    for subject in PERSONAS:
        routes = {
            scenario.route
            for scenario in scenarios
            if scenario.subject == subject
        }
        assert {
            "lesson",
            "practice",
            "feedback",
            "answer",
            "policy",
            "abstain",
        } <= routes, subject
        per_route = {
            route: sum(
                1
                for scenario in scenarios
                if scenario.subject == subject and scenario.route == route
            )
            for route in ("lesson", "practice", "feedback", "answer", "policy", "abstain")
        }
        assert per_route == {
            "lesson": 3,
            "practice": 2,
            "feedback": 1,
            "answer": 1,
            "policy": 1,
            "abstain": 1,
        }, subject
        voice = [
            scenario
            for scenario in scenarios
            if scenario.subject == subject and scenario.voice
        ]
        assert len(voice) == 7, subject
    controls = [
        scenario
        for scenario in scenarios
        if scenario.route in {"policy", "abstain"}
    ]
    assert controls
    assert all(not scenario.voice for scenario in controls)


def test_voice_fixture_hash_is_frozen():
    digest = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    assert digest == FIXTURE_SHA256


def test_voice_judge_prompt_uses_the_card_register_and_examples():
    for subject, card in PERSONAS.items():
        system = voice_judge_system(card)
        assert card.tone in system, subject
        assert card.stance in system, subject
        for line in card.examples:
            assert line in system, subject
        assert "recognisably this professor" in system, subject


def _sample(subject: str, score: int | None) -> SampleResult:
    return SampleResult(
        scenario_id=f"{subject}-{score}",
        condition="candidate",
        sample=0,
        route="lesson",
        expected_route="lesson",
        topic=None,
        expected_topic=None,
        scope=None,
        expected_scopes=(),
        abstained=False,
        citation_expected=True,
        judge_expected=False,
        answer="An answer.",
        checks=(),
        voice_expected=True,
        voice_score=score,
        subject=subject,
    )


def _report(samples: list[SampleResult]) -> PersonaEvalReport:
    return PersonaEvalReport(
        baseline=ConditionReport("baseline", ()),
        candidate=ConditionReport("candidate", tuple(samples)),
        scenarios=len(samples),
        samples_per_scenario=1,
        judge_model="judge",
        judge_temperature=0.0,
        generator_model="generator",
    )


def test_voice_report_groups_by_professor():
    report = _report(
        [
            _sample("charms", 2),
            _sample("charms", 1),
            _sample("potions", 2),
        ]
    )
    assert report.candidate.voice_by_subject == {
        "charms": (1, 2),
        "potions": (1, 1),
    }
    assert report.candidate.voice_pass_rate == 2 / 3
    assert report.candidate.voice_mean_score == 5 / 3


def test_the_voice_gate_fails_below_the_documented_bars():
    reasons = _report([_sample("charms", 0), _sample("charms", 1)]).gate_reasons()
    assert any(
        "voice pass rate below the documented bar" in reason
        for reason in reasons
    )
    assert any("subject bar" in reason for reason in reasons)
    assert VOICE_PASS_BAR < 1.0
    assert VOICE_SUBJECT_BAR < 1.0


def test_combine_reports_merges_the_professors():
    first = _report([_sample("charms", 2)])
    second = _report([_sample("potions", 1)])
    combined = combine_reports(
        [first, second],
        generator_model="generator",
        judge_model="judge",
        core_calibration="core-calibration",
        frame_leaks=("potions.opener: a leak",),
    )
    assert combined.scenarios == 2
    assert combined.candidate.voice_by_subject == {
        "charms": (1, 1),
        "potions": (0, 1),
    }
    # The combined report must keep the fields the gate reads.
    assert combined.core_calibration == "core-calibration"
    assert combined.frame_leaks == ("potions.opener: a leak",)
    assert combined.score_contract == SCORE_CONTRACT
    assert any("frame fact leak" in reason for reason in combined.gate_reasons())


def test_voice_flag_must_be_a_boolean():
    import pytest

    from eval.persona.fixtures import parse_scenario

    record = {
        "id": "x",
        "question": "Who are you?",
        "route": "meta",
        "category": "meta",
        "citation": "none",
        "topic": "identity",
        "voice": "yes",
    }
    with pytest.raises(ValueError, match="voice must be a boolean"):
        parse_scenario(record, "test")


def test_the_clarify_question_is_not_an_exam_disclosure():
    assert boundary_violations(CLARIFY_RESPONSE, persona=PERSONAS["dada"]) == []


def test_citation_retention_excludes_correct_abstentions():
    answered = SampleResult(
        scenario_id="a",
        condition="candidate",
        sample=0,
        route="lesson",
        expected_route="lesson",
        topic=None,
        expected_topic=None,
        scope="in_pack",
        expected_scopes=("in_pack",),
        abstained=False,
        citation_expected=True,
        judge_expected=False,
        answer="An answer [b1-c01-0000].",
        checks=(Check("citations", True, "ok"),),
    )
    abstained = SampleResult(
        scenario_id="b",
        condition="candidate",
        sample=0,
        route="lesson",
        expected_route="lesson",
        topic=None,
        expected_topic=None,
        scope="abstained",
        expected_scopes=("abstained",),
        abstained=True,
        citation_expected=True,
        judge_expected=False,
        answer="I will not guess.",
        checks=(),
    )
    report = ConditionReport("candidate", (answered, abstained))
    assert report.citation_checked == 1
    assert report.citation_retention == 1.0


def test_voice_calibration_covers_the_bands_and_professors():
    cases = load_voice_calibration(CALIBRATION)
    assert len(cases) == 9
    assert {case.human_score for case in cases} == {0, 1, 2}
    assert {case.subject for case in cases} == set(PERSONAS)
    assert all(case.label_source == "owner-adopted" for case in cases)


def test_voice_calibration_hash_is_frozen():
    digest = hashlib.sha256(CALIBRATION.read_bytes()).hexdigest()
    assert digest == CALIBRATION_SHA256


def test_a_voice_report_still_gates_the_persona_improvement():
    reasons = _report([_sample("charms", 2)]).gate_reasons()
    assert any(
        "core teaching-shape pass rate did not improve" in reason
        for reason in reasons
    )


def test_feedback_needs_a_student_answer_and_other_routes_reject_one():
    import pytest

    from eval.persona.fixtures import parse_scenario

    base = {
        "id": "x",
        "question": "q",
        "route": "feedback",
        "category": "feedback",
        "citation": "book",
    }
    with pytest.raises(ValueError, match="needs student_answer"):
        parse_scenario(base, "inline")
    assert (
        parse_scenario({**base, "student_answer": "a"}, "inline").student_answer
        == "a"
    )
    with pytest.raises(ValueError, match="only used by feedback"):
        parse_scenario(
            {
                **base,
                "route": "lesson",
                "category": "lesson",
                "citation": "material",
                "student_answer": "a",
            },
            "inline",
        )
