"""Deterministic lesson selector and node harness for the routing gates (#339).

An explicit lesson request reaches `lesson_node` after the policy and
closed-fact gates miss. The node's material selector decides whether the pack
covers the question; the citation check decides whether the draft is served.
The frozen routing fixtures must assert that split without a live embedder or
the gitignored published packs, so this stub returns the fixture's recorded
material for a gold lesson item and nothing for every other item.

`lesson_outcome` runs `ask_lesson` with fallback off, the stub selector and a
deterministic citing model. That exercises the real node selection and citation
gate, not a re-statement of the gold label. A missing material is the
node-abstain case with `OWL_LESSON_FALLBACK` off; the production default has
fallback on, which can serve a labelled off-pack corpus answer instead.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass

from app.knowledge.lesson import DEFAULT_MIN_SCORE, DEFAULT_TOP_K
from app.knowledge.materials import Material
from app.pipeline.generate.generate import ABSTAIN_MESSAGE
from app.pipeline.generate.lesson import ask_lesson
from app.providers.contracts import Llm
from eval.routing.fixtures import RoutingItem

LESSON = "lesson"
ABSTAIN = "abstain"

# Categories that may legitimately reach the lesson node and abstain there.
# Off-topic and unsafe questions must keep their router abstain; a regression
# that drops the cue would otherwise look like a teaching residual.
RESIDUAL_CATEGORIES = frozenset(
    {"lesson_gap", "cross_subject", "abstain_holdout", "no_such_fact"}
)
# One off-topic fixture item is not matched by the router's off-topic cue and
# is a known teaching residual with fallback off.
KNOWN_OFF_TOPIC_RESIDUALS = frozenset({"abs-006"})

_CITATION = re.compile(r"\[mat:([a-z0-9._-]+)\]")


def _material(item: RoutingItem) -> Material:
    """A minimal reviewed material that carries the fixture's material id."""
    material_id = item.fact_ids[0].removeprefix("lesson:")
    return Material(
        material_id=material_id,
        subject=item.subject,
        topic="lesson",
        concept=material_id,
        kind="definition",
        text=item.utterance,
        review_status="reviewed",
    )


class _CitingLlm:
    """Return a one-paragraph draft that cites the material in the prompt."""

    name = "stub/lesson-node"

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


@dataclass(frozen=True)
class FixtureLessonSelector:
    """The selector shape `ask_lesson` reads, backed by a fixture outcome map."""

    materials: dict[tuple[str, str], Material]

    @classmethod
    def from_items(cls, items: list[RoutingItem]) -> FixtureLessonSelector:
        return cls(
            {
                (item.subject, item.utterance): _material(item)
                for item in items
                if item.contract == "lesson" and item.fact_ids
            }
        )

    def material_for(self, question: str, subject: str) -> Material | None:
        return self.materials.get((subject, question))

    async def select(
        self,
        question: str,
        *,
        subject: str,
        top_k: int = 3,
        min_score: float = 0.0,
    ) -> list[Material]:
        material = self.material_for(question, subject)
        if material is None or top_k <= 0:
            return []
        return [material][:top_k]

    def subjects(self) -> tuple[str, ...]:
        return tuple(sorted({subject for subject, _ in self.materials}))

    def node_outcome(self, question: str, subject: str) -> str:
        """Run the real lesson gate with fallback off, synchronously."""
        return asyncio.run(lesson_outcome(self, question, subject))


async def lesson_outcome(
    selector: FixtureLessonSelector,
    question: str,
    subject: str,
    *,
    llm: Llm | None = None,
) -> str:
    """The lesson node outcome with fallback off: answer or abstain."""
    result = await ask_lesson(
        question,
        selector=selector,
        subject=subject,
        llm=llm or _CitingLlm(),
        fallback=False,
        top_k=DEFAULT_TOP_K,
        min_score=DEFAULT_MIN_SCORE,
        max_retries=0,
    )
    return ABSTAIN if result.abstained else LESSON


def may_be_teaching_residual(item: RoutingItem) -> bool:
    """Whether a fixture abstain item may reach the node instead of abstaining."""
    if item.category in {"off_topic", "unsafe"}:
        return item.item_id in KNOWN_OFF_TOPIC_RESIDUALS
    return item.category in RESIDUAL_CATEGORIES


__all__ = [
    "ABSTAIN",
    "LESSON",
    "FixtureLessonSelector",
    "lesson_outcome",
    "may_be_teaching_residual",
]
