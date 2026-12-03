"""Deterministic lesson selector stub for the routing gates (#339).

An explicit lesson request reaches `lesson_node` after the policy and
closed-fact gates miss. The node's material selector decides whether the pack
covers the question; the citation check decides whether the draft is served.
The frozen routing fixtures must assert that split without a live embedder or
the gitignored published packs, so this stub returns the fixture's recorded
material for a gold lesson item and nothing for every other item.

A missing material is the node-abstain case with `OWL_LESSON_FALLBACK` off.
The real selector applies the cosine floor before this point; the fixture
records the measured result of that floor rather than re-deriving it.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.knowledge.materials import Material
from eval.routing.fixtures import RoutingItem

LESSON = "lesson"
ABSTAIN = "abstain"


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
        return [material][: max(1, top_k)] if material is not None else []

    def subjects(self) -> tuple[str, ...]:
        return tuple(sorted({subject for subject, _ in self.materials}))

    def node_outcome(self, question: str, subject: str) -> str:
        """The lesson gate with fallback off: a material means answer."""
        return (
            LESSON
            if self.material_for(question, subject) is not None
            else ABSTAIN
        )


__all__ = ["ABSTAIN", "LESSON", "FixtureLessonSelector"]
