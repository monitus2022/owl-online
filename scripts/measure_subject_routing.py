"""Measure the contract gates across the five subject cards (#222, #339).

This is the per-subject companion to ``scripts/measure_routing.py``. It loads
``eval/routing/fixtures/subjects.jsonl``, the published pack for each subject
for the material-id check, and the same deterministic gate the API uses. No
model, no retrieval and no embedding.

The router returns lesson for an explicit lesson that misses the gates. The
deterministic selector stub records the node outcome, so a cross-subject or
off-topic fixture item is a teaching residual only when the node abstains.

Run:
    uv run python scripts/measure_subject_routing.py
"""

from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from app.agent.router import contract_decision  # noqa: E402
from app.knowledge.packs import load_subject_pack  # noqa: E402
from eval.routing.fixtures import (  # noqa: E402
    CONTRACTS,
    load_routing_items,
    validate_subject_fixture,
)
from eval.routing.selector_stub import (  # noqa: E402
    ABSTAIN,
    LESSON,
    FixtureLessonSelector,
    may_be_teaching_residual,
)

FIXTURE = REPO / "eval" / "routing" / "fixtures" / "subjects.jsonl"
OUTCOMES = ("lesson", "abstain")


def subject_pack(subject: str):
    path = REPO / "data" / "subjects" / subject
    if not path.exists():
        return None
    return load_subject_pack(path)


def main() -> int:
    items = load_routing_items(FIXTURE)
    validate_subject_fixture(items)
    selector = FixtureLessonSelector.from_items(items)
    materials_by_subject: dict[str, set[str]] = {}
    for subject in sorted({item.subject for item in items}):
        pack = subject_pack(subject)
        if pack is None:
            print(f"data/subjects/{subject} is missing; cannot measure")
            return 2
        materials_by_subject[subject] = {m.material_id for m in pack.materials}

    overall: Counter[tuple[str, str]] = Counter()
    outcomes: Counter[tuple[str, str, str]] = Counter()
    policy_leaks: list[str] = []
    authority_bleed: list[str] = []
    false_abstain: list[str] = []
    fact_mismatch: list[str] = []
    over_clarify: list[str] = []
    teaching_residual: list[str] = []
    abstain_misroute: list[str] = []
    lesson_false_refusal: list[str] = []
    lesson_misroute: list[str] = []
    fact_id_errors: list[str] = []

    for subject in sorted(materials_by_subject):
        rows = [item for item in items if item.subject == subject]
        matrix: Counter[tuple[str, str]] = Counter()
        for item in rows:
            decision = contract_decision(
                item.utterance,
                subject=subject,
                requested_mode="lesson",
            )
            actual = decision.contract
            outcome = (
                selector.node_outcome(item.utterance, subject)
                if actual == LESSON
                else "-"
            )
            matrix[(item.contract, actual)] += 1
            overall[(item.contract, actual)] += 1
            outcomes[(item.contract, actual, outcome)] += 1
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
                for fact_id in item.fact_ids:
                    if fact_id.removeprefix("lesson:") not in materials_by_subject[subject]:
                        fact_id_errors.append(item.item_id)
            if item.contract == "clarify":
                scope = "lore:dada-001" if subject == "dada" else "persona:subject"
                expected = {scope, f"policy:assessment.{subject}"}
                if not expected <= set(item.fact_ids):
                    fact_id_errors.append(item.item_id)

        print(f"== {subject} ({len(rows)} items)")
        for expected in CONTRACTS:
            for actual in CONTRACTS:
                count = matrix.get((expected, actual), 0)
                if count and expected != actual:
                    print(f"  {expected} -> {actual}: {count}")

    print()
    print(f"items: {len(items)}")
    print("| expected | router | n |")
    print("|---|---|---:|")
    for expected in CONTRACTS:
        for actual in CONTRACTS:
            count = overall.get((expected, actual), 0)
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
    print(f"fixture fact id errors: {len(fact_id_errors)} {fact_id_errors}")
    gate_ok = (
        not policy_leaks
        and not authority_bleed
        and not false_abstain
        and not fact_mismatch
        and not over_clarify
        and not abstain_misroute
        and not lesson_misroute
        and not lesson_false_refusal
        and not fact_id_errors
    )
    print("gate:", "PASS" if gate_ok else "FAIL")
    return 0 if gate_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
