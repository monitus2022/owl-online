"""Tests for the core shape calibration (#370)."""

from __future__ import annotations

import pytest

from app.agent.persona import PERSONAS
from app.pipeline.generate.frames import load_frames
from eval.persona.calibration import CalibrationCase, run_core_calibration


class _Judge:
    name = "fake/judge"

    def __init__(self, score: int) -> None:
        self.score = score
        self.prompts: list[str] = []

    async def generate(self, system: str, prompt: str, *, context=None) -> str:
        self.prompts.append(prompt)
        return f'{{"score": {self.score}, "reason": "test"}}'


def _cases() -> list[CalibrationCase]:
    return [
        CalibrationCase(
            case_id="c1",
            question="What is a Boggart?",
            answer="A Boggart is a shape-shifter [mat:x].",
            human_score=2,
            anchors="direct answer first",
            note="full",
            label_source="owner-adopted",
        ),
        CalibrationCase(
            case_id="c2",
            question="What is a Boggart?",
            answer="Boggarts are scary.",
            human_score=0,
            anchors="direct answer first",
            note="empty",
            label_source="owner-adopted",
        ),
    ]


@pytest.mark.asyncio
async def test_core_calibration_segments_the_frame_before_judging():
    judge = _Judge(2)
    report = await run_core_calibration(
        _cases(),
        judge,
        persona=PERSONAS["dada"],
        bank=load_frames(),
        subject="dada",
    )
    # The judge saw the core, never the reviewed opener.
    opener = load_frames().openers["dada"][0]
    assert opener not in judge.prompts[0]
    assert "A Boggart is a shape-shifter" in judge.prompts[0]
    assert report.n == 2
    assert report.exact == 0.5
    assert report.adjacent == 0.5
    assert report.mae == 1.0
    assert report.parse_failures == 0
    assert report.labels_adopted is True


@pytest.mark.asyncio
async def test_core_calibration_counts_a_parse_failure():
    class _Bad(_Judge):
        async def generate(self, system: str, prompt: str, *, context=None) -> str:
            self.prompts.append(prompt)
            return "not json"

    report = await run_core_calibration(
        _cases(),
        _Bad(2),
        persona=PERSONAS["dada"],
        bank=load_frames(),
        subject="dada",
    )
    assert report.parse_failures == 2
    assert report.ok is False
