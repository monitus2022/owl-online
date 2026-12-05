"""Claim-level verification (#375): split, parse, and edit the lesson core."""

from __future__ import annotations

import json

import pytest

from app.pipeline.generate.verify import (
    ClaimVerifier,
    build_claim_prompt,
    judge_claims,
    parse_claim_checks,
    split_claim_paragraphs,
    split_claims,
)


class _Judge:
    name = "fake/judge"

    def __init__(self, replies: list[str] | str) -> None:
        self.replies = [replies] if isinstance(replies, str) else replies
        self.prompts: list[str] = []

    async def generate(self, system, prompt, *, context=None) -> str:
        self.prompts.append(prompt)
        index = min(len(self.prompts) - 1, len(self.replies) - 1)
        return self.replies[index]


def _reply(*pairs: tuple[bool, bool]) -> str:
    return json.dumps(
        {
            "sentences": [
                {"index": index, "factual": factual, "supported": supported}
                for index, (factual, supported) in enumerate(pairs, 1)
            ]
        }
    )


def test_split_claims_keeps_citations_with_their_sentence():
    text = (
        "A boggart takes the shape of your fear [mat:x]. "
        "It prefers dark places [mat:y]."
    )
    assert split_claims(text) == [
        "A boggart takes the shape of your fear [mat:x].",
        "It prefers dark places [mat:y].",
    ]


def test_split_claims_merges_a_citation_only_tail():
    text = "A boggart takes your fear [mat:x]. [b1-c01-0000]."
    assert split_claims(text) == [
        "A boggart takes your fear [mat:x]. [b1-c01-0000]."
    ]


def test_split_claims_does_not_merge_a_real_sentence():
    text = "3 + 3 = 6 [mat:x]. A boggart takes your fear."
    assert split_claims(text) == [
        "3 + 3 = 6 [mat:x].",
        "A boggart takes your fear.",
    ]


def test_split_claims_keeps_paragraph_groups():
    groups = split_claim_paragraphs("One. Two.\n\nThree?")
    assert groups == [["One.", "Two."], ["Three?"]]


def test_parse_claim_checks_requires_every_index():
    assert parse_claim_checks(_reply((True, True), (True, False)), 2) == [
        (True, True),
        (True, False),
    ]
    assert parse_claim_checks(_reply((True, True)), 2) is None
    duplicated = json.dumps(
        {
            "sentences": [
                {"index": 1, "factual": True, "supported": True},
                {"index": 1, "factual": True, "supported": True},
            ]
        }
    )
    assert parse_claim_checks(duplicated, 2) is None


def test_parse_claim_checks_accepts_fenced_json_and_missing_indexes():
    raw = '```json\n{"claims": [{"supported": true}, {"supported": false}]}\n```'
    assert parse_claim_checks(raw, 2) == [(True, True), (True, False)]


def test_parse_claim_checks_rejects_a_missing_supported_flag():
    raw = json.dumps({"sentences": [{"index": 1, "factual": True}]})
    assert parse_claim_checks(raw, 1) is None


def test_build_claim_prompt_numbers_the_sentences():
    prompt = build_claim_prompt("What is it?", "Notes here.", ["One.", "Two."])
    assert "Notes:\nNotes here." in prompt
    assert "Question: What is it?" in prompt
    assert "1. One.\n2. Two." in prompt


@pytest.mark.asyncio
async def test_judge_claims_returns_the_parsed_flags():
    judge = _Judge(_reply((True, True), (False, True)))
    verdicts = await judge_claims(
        judge, question="q", notes="notes", sentences=["One.", "Two."]
    )
    assert verdicts == [(True, True), (False, True)]
    assert "1. One." in judge.prompts[0]


@pytest.mark.asyncio
async def test_verifier_drops_unsupported_factual_sentences_and_keeps_the_frame():
    judge = _Judge(_reply((True, True), (True, False), (False, True)))
    verifier = ClaimVerifier(judge, min_support=0.5)
    answer = (
        "Open the lesson.\n\n"
        "A boggart takes your fear's shape [mat:x]. "
        "A boggart is a ghost [mat:x]. "
        "Hold your wand steady.\n\n"
        "What shape would you choose?"
    )
    check = await verifier.check(
        question="What is a boggart?",
        answer=answer,
        notes="A boggart takes your fear's shape.",
        opener="Open the lesson.",
        closer="What shape would you choose?",
    )
    assert check.parse_failed is False
    assert check.too_low is False
    assert check.factual == 2
    assert check.supported == 1
    assert check.dropped == ("A boggart is a ghost [mat:x].",)
    assert check.answer.startswith("Open the lesson.")
    assert check.answer.endswith("What shape would you choose?")
    assert "A boggart is a ghost" not in check.answer
    assert "Hold your wand steady." in check.answer


@pytest.mark.asyncio
async def test_verifier_flags_low_support_instead_of_serving_a_degraded_lesson():
    judge = _Judge(_reply((True, False), (True, False)))
    verifier = ClaimVerifier(judge, min_support=0.5)
    check = await verifier.check(
        question="What is a boggart?",
        answer="A boggart is a ghost. It haunts houses.",
        notes="A boggart takes your fear's shape.",
    )
    assert check.too_low is True
    assert check.support_rate == 0.0
    assert check.answer == "A boggart is a ghost. It haunts houses."


@pytest.mark.asyncio
async def test_verifier_leaves_the_answer_unchanged_on_a_judge_parse_failure():
    verifier = ClaimVerifier(_Judge("not json"), min_support=0.5)
    answer = "A boggart takes your fear's shape [mat:x]."
    check = await verifier.check(
        question="What is a boggart?", answer=answer, notes="notes"
    )
    assert check.parse_failed is True
    assert check.changed is False
    assert check.answer == answer


@pytest.mark.asyncio
async def test_verifier_is_a_no_op_without_notes():
    verifier = ClaimVerifier(_Judge(_reply((True, False))), min_support=0.5)
    check = await verifier.check(question="q", answer="Claim.", notes="")
    assert check.changed is False
    assert check.factual == 0


@pytest.mark.asyncio
async def test_verifier_marks_a_provider_failure_separately_from_parser_drift():
    class _Broken:
        name = "fake/broken"

        async def generate(self, system, prompt, *, context=None):
            raise RuntimeError("provider down")

    verifier = ClaimVerifier(_Broken(), min_support=0.3)
    answer = "A boggart takes your fear's shape [mat:x]."
    check = await verifier.check(
        question="What is a boggart?", answer=answer, notes="notes"
    )
    assert check.judge_failed is True
    assert check.parse_failed is False
    assert check.answer == answer
