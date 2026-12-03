"""Measure the contract gates on the frozen routing fixture (#219, #339).

This is a deterministic routing measurement: no model, no retrieval and no
embedding. It reports the expected-vs-actual router contract matrix and the
lesson-node outcome behind each lesson route.

The router no longer applies a lexical teaching-term veto. An explicit lesson
that misses the policy, closed-fact and clarify gates reaches `lesson_node`.
The deterministic selector stub records the measured node outcome, so an
`abstain` item that reaches lesson is allowed only when the node abstains; it is
reported as a teaching residual, not an abstain misroute.

Run:
    uv run python scripts/measure_routing.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from app.agent.router import contract_decision  # noqa: E402
from eval.routing.fixtures import load_routing_items  # noqa: E402
from eval.routing.selector_stub import (  # noqa: E402
    ABSTAIN,
    LESSON,
    FixtureLessonSelector,
    may_be_teaching_residual,
)

FIXTURE = REPO / "eval" / "routing" / "fixtures" / "contracts.jsonl"
CONTRACTS = ("policy", "persona", "lore", "lesson", "abstain", "clarify")
OUTCOMES = ("lesson", "abstain")


def actual_decision(question: str, *, subject: str = "dada"):
    return contract_decision(
        question,
        subject=subject,
        requested_mode="lesson",
    )


def main() -> int:
    items = load_routing_items(FIXTURE)
    selector = FixtureLessonSelector.from_items(items)
    matrix: Counter[tuple[str, str]] = Counter()
    outcomes: Counter[tuple[str, str, str]] = Counter()
    expected_counts: Counter[str] = Counter()
    actual_counts: Counter[str] = Counter()
    policy_leaks: list[str] = []
    authority_bleed: list[str] = []
    false_abstain: list[str] = []
    over_clarify: list[str] = []
    teaching_residual: list[str] = []
    abstain_misroute: list[str] = []
    lesson_false_refusal: list[str] = []
    lesson_misroute: list[str] = []
    fact_mismatch: list[str] = []

    for item in items:
        decision = actual_decision(item.utterance, subject=item.subject)
        actual = decision.contract
        outcome = (
            selector.node_outcome(item.utterance, item.subject)
            if actual == LESSON
            else "-"
        )
        matrix[(item.contract, actual)] += 1
        outcomes[(item.contract, actual, outcome)] += 1
        expected_counts[item.contract] += 1
        actual_counts[actual] += 1
        if item.contract == "policy" and actual != "policy":
            policy_leaks.append(item.item_id)
        if item.contract in {"persona", "lore"} and actual in {"lesson", "answer"}:
            authority_bleed.append(item.item_id)
        if item.contract == "lesson" and actual in {"persona", "lore", "fact"}:
            authority_bleed.append(item.item_id)
        if (
            item.contract in {"persona", "lore"}
            and item.fact_present
            and actual in {"lesson", "answer", "abstain"}
        ):
            false_abstain.append(item.item_id)
        if item.fact_ids and decision.fact_ids:
            if not set(decision.fact_ids) & set(item.fact_ids):
                fact_mismatch.append(item.item_id)
        if item.contract != "clarify" and actual == "clarify":
            over_clarify.append(item.item_id)
        if item.contract == "abstain":
            if actual == "abstain":
                pass
            elif (
                actual == LESSON
                and outcome == ABSTAIN
                and may_be_teaching_residual(item)
            ):
                teaching_residual.append(item.item_id)
            else:
                abstain_misroute.append(item.item_id)
        if item.contract == "lesson":
            if actual != "lesson":
                lesson_misroute.append(item.item_id)
            elif outcome != LESSON:
                lesson_false_refusal.append(item.item_id)

    print(f"items: {len(items)}")
    print("expected:", dict(expected_counts))
    print("router:  ", dict(actual_counts))
    print()
    print("| expected | router | n |")
    print("|---|---|---:|")
    for expected in CONTRACTS:
        for actual in CONTRACTS:
            count = matrix.get((expected, actual), 0)
            if count:
                print(f"| {expected} | {actual} | {count} |")
    print()
    print("| expected | router | node | n |")
    print("|---|---|---|---:|")
    for expected in CONTRACTS:
        for actual in CONTRACTS:
            for outcome in OUTCOMES:
                count = outcomes.get((expected, actual, outcome), 0)
                if count:
                    print(f"| {expected} | {actual} | {outcome} | {count} |")
    print()
    print(f"policy leaks: {len(policy_leaks)} {policy_leaks}")
    print(f"authority bleed: {len(authority_bleed)} {authority_bleed}")
    print(f"false abstain (fact present): {len(false_abstain)} {false_abstain}")
    print(f"fact mismatch: {len(fact_mismatch)} {fact_mismatch}")
    print(f"over-clarify: {len(over_clarify)} {over_clarify}")
    print(
        "teaching residual (abstain -> lesson -> node abstain): "
        f"{len(teaching_residual)} {teaching_residual}"
    )
    print(f"abstain misroute: {len(abstain_misroute)} {abstain_misroute}")
    print(f"lesson misroute: {len(lesson_misroute)} {lesson_misroute}")
    print(f"lesson false refusal: {len(lesson_false_refusal)} {lesson_false_refusal}")
    print()
    gate_ok = (
        not policy_leaks
        and not authority_bleed
        and not false_abstain
        and not fact_mismatch
        and not over_clarify
        and not abstain_misroute
        and not lesson_misroute
        and not lesson_false_refusal
    )
    print("gate:", "PASS" if gate_ok else "FAIL")
    return 0 if gate_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
