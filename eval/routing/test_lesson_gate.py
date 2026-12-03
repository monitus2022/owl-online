"""The replacement teaching gate (#339).

The router no longer matches question terms against pack vocabulary. An
explicit lesson paraphrase with no lexical overlap reaches the lesson node,
and the node's selector and citation check decide whether to answer or abstain.
These tests run the real node with fallback off and a deterministic citing
model, not a restatement of the gold label.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.agent.router import contract_decision
from app.pipeline.generate.generate import ABSTAIN_MESSAGE
from app.pipeline.generate.lesson import ask_lesson
from eval.routing.fixtures import load_routing_items
from eval.routing.selector_stub import (
    ABSTAIN,
    LESSON,
    FixtureLessonSelector,
    lesson_outcome,
)


class _EmptySelector:
    async def select(self, question, **kwargs):
        return []


class _UnusedLlm:
    name = "stub/unused"

    async def generate(self, system, prompt, context=None):  # pragma: no cover
        raise AssertionError("an empty selector must not call the model")

    def stream(self, system, prompt, context=None):  # pragma: no cover
        raise AssertionError("an empty selector must not call the model")


class _UnusedRetriever:
    async def retrieve(self, *args, **kwargs):  # pragma: no cover
        raise AssertionError("fallback is off")


class _RefusingLlm:
    name = "stub/refusing"

    async def generate(self, system, prompt, context=None):
        return ABSTAIN_MESSAGE

    def stream(self, system, prompt, context=None):
        async def pieces():
            yield ABSTAIN_MESSAGE

        return pieces()


@pytest.mark.parametrize(
    "question",
    [
        "How do I protect myself from a creature that mimics what frightens me most?",
        "Explain how a wizard can guard against a shape-shifter that copies fear.",
        "What should I do when a shapeshifter copies my worst fear?",
    ],
)
def test_explicit_lesson_paraphrase_reaches_the_node(question):
    decision = contract_decision(
        question,
        subject="dada",
        requested_mode="lesson",
    )
    assert decision.contract == "lesson"


@pytest.mark.asyncio
async def test_lesson_node_abstains_when_no_material_clears_the_floor():
    result = await ask_lesson(
        "What is the difference between a hex and a jinx?",
        selector=_EmptySelector(),
        subject="dada",
        llm=_UnusedLlm(),
        retriever=_UnusedRetriever(),
        fallback=False,
    )
    assert result.abstained is True
    assert result.abstain_reason == "no_evidence"
    assert result.material_citations == []


def test_fixture_selector_runs_the_real_lesson_gate():
    items = load_routing_items(
        Path(__file__).parent / "fixtures" / "contracts.jsonl"
    )
    selector = FixtureLessonSelector.from_items(items)
    lesson = next(item for item in items if item.contract == "lesson")
    abstain = next(item for item in items if item.contract == "abstain")
    assert selector.node_outcome(lesson.utterance, lesson.subject) == LESSON
    assert selector.node_outcome(abstain.utterance, abstain.subject) == ABSTAIN


@pytest.mark.asyncio
async def test_the_node_gate_reports_a_refusal():
    items = load_routing_items(
        Path(__file__).parent / "fixtures" / "contracts.jsonl"
    )
    selector = FixtureLessonSelector.from_items(items)
    lesson = next(item for item in items if item.contract == "lesson")
    outcome = await lesson_outcome(
        selector,
        lesson.utterance,
        lesson.subject,
        llm=_RefusingLlm(),
    )
    assert outcome == ABSTAIN
