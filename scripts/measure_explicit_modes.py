"""Measure the explicit-mode contract on the frozen fixture (#353).

The fixture is deterministic: it runs the real router with no model or
retrieval. `--host` adds the one case that needs a live pack and embedding
selector, the Ask+lesson paraphrase with no lexical overlap.

Run:
    uv run python scripts/measure_explicit_modes.py
    uv run python scripts/measure_explicit_modes.py --check
    uv run python scripts/measure_explicit_modes.py --host
"""

from __future__ import annotations

import argparse
import asyncio
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from app.agent.nodes.feedback import feedback_node  # noqa: E402
from app.agent.router import classify  # noqa: E402
from app.config import Settings  # noqa: E402
from app.pipeline.generate.generate import ABSTAIN_MESSAGE  # noqa: E402
from app.pipeline.generate.lesson import ask_lesson  # noqa: E402
from eval.routing.fixtures import (  # noqa: E402
    ExplicitModeItem,
    load_explicit_items,
    validate_explicit_fixture,
)

FIXTURE = REPO / "eval" / "routing" / "fixtures" / "explicit.jsonl"
_CITATION = re.compile(r"\[mat:([a-z0-9._-]+)\]")


class _UnusedRetriever:
    async def retrieve(self, *args, **kwargs):  # pragma: no cover - must not run
        raise AssertionError("the feedback node must not retrieve without an answer")


class _UnusedLlm:
    name = "stub/unused"

    async def generate(self, system, prompt, context=None):  # pragma: no cover
        raise AssertionError("the feedback node must not call the model")

    def stream(self, system, prompt, context=None):  # pragma: no cover
        raise AssertionError("the feedback node must not call the model")


class _CitingLlm:
    """A deterministic draft that cites the live selector's material."""

    name = "stub/explicit-host"

    async def generate(self, system: str, prompt: str, *, context=None) -> str:
        match = _CITATION.search(prompt)
        if match is None:
            return ABSTAIN_MESSAGE
        return f"The notes cover this. [mat:{match.group(1)}]"

    def stream(self, system: str, prompt: str, *, context=None):
        match = _CITATION.search(prompt)
        text = (
            f"The notes cover this. [mat:{match.group(1)}]"
            if match is not None
            else ABSTAIN_MESSAGE
        )

        async def pieces():
            for piece in text.split(" "):
                yield piece + " "

        return pieces()


def routed_mode(item: ExplicitModeItem) -> str:
    return classify(
        item.utterance,
        requested_mode=item.requested_mode,
        student_answer=item.student_answer,
        persona=True,
        subject=item.subject,
    )


def check_router(item: ExplicitModeItem) -> str | None:
    actual = routed_mode(item)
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
        error = check_router(item)
        if error is not None:
            failures.append(error)
        if item.needs_input:
            error = check_needs_input(item)
            if error is not None:
                failures.append(error)
    return failures, matrix


async def host_failures(items: list[ExplicitModeItem]) -> list[str]:
    """Check the live selector and node for the cases the fixture cannot embed."""
    from app.api.runtime import build_runtime

    settings = Settings(lesson_mode=True, lesson_fallback=False, persona=True)
    runtime = await build_runtime(settings)
    failures: list[str] = []
    try:
        if runtime.lesson is None:
            return ["no lesson selector was built; publish the subject packs first"]
        for item in items:
            if item.node_outcome != "lesson":
                continue
            result = await ask_lesson(
                item.utterance,
                selector=runtime.lesson,
                subject=item.subject,
                llm=_CitingLlm(),
                retriever=runtime.retriever,
                fallback=False,
                top_k=settings.lesson_top_k,
                min_score=settings.lesson_min_score,
                max_retries=0,
            )
            if result.abstained:
                failures.append(
                    f"{item.item_id}: the live lesson node abstained for "
                    f"{item.utterance!r}"
                )
    finally:
        await runtime.aclose()
    return failures


def print_matrix(matrix: Counter[tuple[str, str]]) -> None:
    requested = ("answer", "lesson", "practice", "feedback")
    actuals = (
        "answer",
        "lesson",
        "practice",
        "feedback",
        "meta",
        "fact",
        "policy",
        "clarify",
        "abstain",
    )
    print("| requested | actual | n |")
    print("|---|---|---:|")
    for mode in requested:
        for actual in actuals:
            count = matrix.get((mode, actual), 0)
            if count:
                print(f"| {mode} | {actual} | {count} |")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail on a mismatch")
    parser.add_argument(
        "--host",
        action="store_true",
        help="also check the live selector for the lesson paraphrase",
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

    if args.check or args.host:
        print("check:", "FAIL" if failures else "PASS")
        return 1 if failures else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
