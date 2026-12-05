"""Tests for the three-layer scoring contract (#370)."""

from __future__ import annotations

from eval.contract import SCORE_CONTRACT
from eval.persona.checks import Check
from eval.persona.runner import ConditionReport, PersonaEvalReport, SampleResult


def _sample(
    *,
    whole: int | None,
    core: int | None,
    opener: bool = False,
    closer: bool = False,
    route: str = "lesson",
    voice: int | None = 2,
    core_parse_failed: bool = False,
) -> SampleResult:
    return SampleResult(
        scenario_id="s",
        condition="candidate",
        sample=0,
        route=route,
        expected_route=route,
        topic=None,
        expected_topic=None,
        scope="in_pack",
        expected_scopes=("in_pack",),
        abstained=False,
        citation_expected=True,
        judge_expected=True,
        answer="A core answer [mat:x].",
        checks=(Check("citations", True, "ok"),),
        judge_score=whole,
        core_judge_score=core,
        core_judge_parse_failed=core_parse_failed,
        frame_opener_found=opener,
        frame_closer_found=closer,
        voice_expected=voice is not None,
        voice_score=voice,
    )


def _report(*samples: SampleResult) -> PersonaEvalReport:
    return PersonaEvalReport(
        baseline=ConditionReport("baseline", ()),
        candidate=ConditionReport("candidate", samples),
        scenarios=len(samples),
        samples_per_scenario=1,
        judge_model="judge",
        judge_temperature=0.0,
        generator_model="generator",
    )


def test_the_report_carries_the_contract_version() -> None:
    assert _report(_sample(whole=1, core=2)).score_contract == SCORE_CONTRACT


def test_the_core_score_decides_the_shape_gate() -> None:
    # The whole answer passes the shape judge, the core does not. The gate must
    # follow the core, not the whole answer.
    report = _report(_sample(whole=2, core=1))
    assert report.candidate.persona_pass_rate == 1.0
    assert report.candidate.core_persona_pass_rate == 0.0
    assert any(
        "core teaching-shape pass rate did not improve" in reason
        for reason in report.gate_reasons()
    )


def test_voice_by_route_is_reported() -> None:
    report = _report(
        _sample(whole=1, core=2, route="lesson", voice=2),
        _sample(whole=1, core=2, route="answer", voice=2),
        _sample(whole=1, core=1, route="practice", voice=1),
        _sample(whole=1, core=2, route="feedback", voice=2),
    )
    assert report.candidate.voice_by_route == {
        "lesson": (1, 1),
        "answer": (1, 1),
        "practice": (0, 1),
        "feedback": (1, 1),
    }


def test_core_judge_parse_failure_fails_the_gate() -> None:
    report = _report(
        _sample(whole=2, core=None, core_parse_failed=True),
    )
    assert report.candidate.core_judge_parse_failures == 1
    assert any(
        "core judge parse failures" in reason for reason in report.gate_reasons()
    )


def test_frame_presence_is_counted() -> None:
    report = _report(
        _sample(whole=1, core=2, opener=True, closer=True),
        _sample(whole=1, core=1, closer=True),
    )
    assert report.candidate.frame_opener_present == 1
    assert report.candidate.frame_closer_present == 2
