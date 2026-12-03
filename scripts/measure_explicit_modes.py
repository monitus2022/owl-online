"""Measure the explicit-mode contract on the frozen fixture (#353).

The fixture is deterministic: it runs the real router with no model or
retrieval. `--host` adds the live lesson-node cases: the selector-covered
paraphrase must answer, and the no-overlap paraphrase must currently abstain
(the recorded #250 false-refusal gap).

Run:
    uv run python scripts/measure_explicit_modes.py
    uv run python scripts/measure_explicit_modes.py --check
    uv run python scripts/measure_explicit_modes.py --host
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from app.agent.nodes.feedback import feedback_node  # noqa: E402
from app.agent.router import classify  # noqa: E402
from app.config import Settings  # noqa: E402
from app.knowledge.lesson import (  # noqa: E402
    DEFAULT_MIN_SCORE,
    DEFAULT_TOP_K,
    LessonSelector,
)
from app.knowledge.packs import PackStore, SubjectPack, load_subject_pack  # noqa: E402
from app.pipeline.generate.lesson import ask_lesson  # noqa: E402
from app.providers.contracts import Embedder  # noqa: E402
from app.providers.factory import make_embedder  # noqa: E402
from eval.routing.fixtures import (  # noqa: E402
    EXPLICIT_MODES,
    EXPLICIT_REQUESTED_MODES,
    ExplicitModeItem,
    load_explicit_items,
    validate_explicit_fixture,
)
from eval.routing.selector_stub import CitingLlm  # noqa: E402

FIXTURE = REPO / "eval" / "routing" / "fixtures" / "explicit.jsonl"


class _UnusedRetriever:
    async def retrieve(self, *args, **kwargs):  # pragma: no cover - must not run
        raise AssertionError("the feedback node must not retrieve without an answer")


class _UnusedLlm:
    name = "stub/unused"

    async def generate(self, system, prompt, context=None):  # pragma: no cover
        raise AssertionError("the feedback node must not call the model")

    def stream(self, system, prompt, context=None):  # pragma: no cover
        raise AssertionError("the feedback node must not call the model")


def routed_mode(item: ExplicitModeItem) -> str:
    return classify(
        item.utterance,
        requested_mode=item.requested_mode,
        student_answer=item.student_answer,
        persona=True,
        subject=item.subject,
    )


def check_router(item: ExplicitModeItem, actual: str | None = None) -> str | None:
    actual = actual or routed_mode(item)
    if item.requested_mode in {"practice", "feedback"}:
        # Policy is the only hard override; every other cue keeps the task.
        allowed = {"policy"} if item.expected_mode == "policy" else {item.requested_mode}
    else:
        allowed = {item.expected_mode}
    if actual not in allowed:
        return (
            f"{item.item_id}: {item.requested_mode} -> {actual}, "
            f"expected one of {sorted(allowed)}"
        )
    return None


def check_needs_input(item: ExplicitModeItem) -> str | None:
    result = asyncio.run(
        feedback_node(
            {
                "question": item.utterance,
                "student_answer": None,
            },
            retriever=_UnusedRetriever(),
            llm=_UnusedLlm(),
            top_k=5,
        )
    )
    if not result.get("needs_input"):
        return f"{item.item_id}: feedback without an answer did not ask for one"
    return None


def measure(items: list[ExplicitModeItem]) -> tuple[list[str], Counter[tuple[str, str]]]:
    failures: list[str] = []
    matrix: Counter[tuple[str, str]] = Counter()
    for item in items:
        actual = routed_mode(item)
        matrix[(item.requested_mode, actual)] += 1
        error = check_router(item, actual)
        if error is not None:
            failures.append(error)
        if item.needs_input:
            error = check_needs_input(item)
            if error is not None:
                failures.append(error)
    return failures, matrix


async def _live_selector(
    settings: Settings,
) -> tuple[LessonSelector, Embedder] | str:
    """Build the selector from the published packs and the pinned embedder."""
    subjects_path = settings.subjects_path
    if subjects_path is None or not subjects_path.is_dir():
        return f"subject packs are absent at {subjects_path}"
    packs: dict[str, SubjectPack] = {}
    for path in sorted(subjects_path.iterdir()):
        if not path.is_dir():
            continue
        try:
            pack = load_subject_pack(path)
        except Exception as error:  # noqa: BLE001 - report the pack, keep checking
            return f"{path}: {type(error).__name__}: {error}"
        if pack.manifest.status != "published":
            continue
        packs[pack.manifest.subject] = pack
    if not packs:
        return f"no published packs under {subjects_path}"
    store = PackStore(packs=packs, fingerprints={})
    # Pin the RAG baseline embedder: a different model changes the cosine floor.
    embedder = make_embedder("local")
    try:
        selector = await LessonSelector.build(store, embedder)
    except Exception:
        await embedder.aclose()
        raise
    if not selector.subjects():
        await embedder.aclose()
        return (
            "the selector built no subject vectors; check the embedder provider "
            "and that its model is running"
        )
    return selector, embedder


async def host_failures(items: list[ExplicitModeItem]) -> list[str]:
    """Check the live lesson node for the cases the fixture cannot embed."""
    settings = Settings(lesson_mode=True, lesson_fallback=False, persona=True)
    built = await _live_selector(settings)
    if isinstance(built, str):
        return [built]
    selector, embedder = built
    failures: list[str] = []
    try:
        for item in items:
            if item.node_outcome is None:
                continue
            if item.subject not in selector.subjects():
                failures.append(
                    f"{item.item_id}: no selector vectors for {item.subject}"
                )
                continue
            result = await ask_lesson(
                item.utterance,
                selector=selector,
                subject=item.subject,
                llm=CitingLlm(),
                fallback=False,
                top_k=DEFAULT_TOP_K,
                min_score=DEFAULT_MIN_SCORE,
                max_retries=0,
            )
            if item.node_outcome == "lesson":
                if result.abstained:
                    failures.append(
                        f"{item.item_id}: the live lesson node abstained for "
                        f"{item.utterance!r}"
                    )
                elif not result.answer.strip() or not (
                    result.material_citations or result.citations
                ):
                    failures.append(
                        f"{item.item_id}: the live lesson node answered without a citation"
                    )
            elif not result.abstained:
                failures.append(
                    f"{item.item_id}: the live lesson node answered; the fixture "
                    "records the #250 abstain gap, so update the fixture if this is fixed"
                )
            elif result.abstain_reason != "no_evidence":
                failures.append(
                    f"{item.item_id}: the live lesson node abstained for "
                    f"{result.abstain_reason!r}, not no_evidence"
                )
    finally:
        await embedder.aclose()
    return failures


def print_matrix(matrix: Counter[tuple[str, str]]) -> None:
    print("| requested | actual | n |")
    print("|---|---|---:|")
    for mode in EXPLICIT_REQUESTED_MODES:
        for actual in EXPLICIT_MODES:
            count = matrix.get((mode, actual), 0)
            if count:
                print(f"| {mode} | {actual} | {count} |")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="compatibility spelling; the default command already gates",
    )
    parser.add_argument(
        "--host",
        action="store_true",
        help="also check the live lesson node for the recorded paraphrases",
    )
    args = parser.parse_args(argv)

    items = load_explicit_items(FIXTURE)
    validate_explicit_fixture(items)
    failures, matrix = measure(items)
    print(f"items: {len(items)}")
    print_matrix(matrix)
    print()
    if args.host:
        failures.extend(asyncio.run(host_failures(items)))

    if failures:
        print(f"failures: {len(failures)}")
        for failure in failures:
            print(f"  - {failure}")
    else:
        print("failures: 0")

    print("check:", "FAIL" if failures else "PASS")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
