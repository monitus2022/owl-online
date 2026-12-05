"""Verification of one generated draft.

Two layers live here:

- `verify_draft` is deterministic and cheap: the rules are explainable and
  reproducible, so the runtime and the eval harness can gate a retry on the same
  check. A draft fails when it is empty or when it cites nothing that grounds it.
- `ClaimVerifier` is the optional post-generation claim check (#375). It splits
  the lesson core into sentence-level claims, asks a pinned judge which are
  factual and supported by the notes, drops unsupported factual sentences, and
  reports support. The reviewed opener and closer are never edited.

The claim check is one model call per lesson; it is flag-gated and the lesson
route buffers while it runs. The binary faithfulness gate stays unchanged.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from app.pipeline.generate.guards import leaks_instructions
from app.pipeline.generate.segment import segment_answer
from app.providers.contracts import Llm

logger = logging.getLogger(__name__)


class ClaimJudgeError(RuntimeError):
    """The claim judge call failed; verification cannot run this turn."""

if TYPE_CHECKING:
    from app.pipeline.generate.generate import AskResult

VerifyReason = Literal["empty", "uncited", "leak"]


@dataclass(frozen=True)
class Verification:
    """Whether a draft may be returned, and why not when it may not be."""

    ok: bool
    reason: VerifyReason | None = None


def verify_draft(
    draft: str,
    result: AskResult,
    *,
    extra_markers: tuple[str, ...] = (),
) -> Verification:
    """Judge one draft against two deterministic rules.

    `result` is the grounded form of the same draft, so a missing citation means
    the answer is ungrounded even when the draft text is long. A weak retrieval
    (`abstain_reason="no_evidence"`) is not a draft failure: there is nothing to
    re-cite.

    The leak check runs first, before the no-evidence early return: a draft that
    repeats the system instructions must fail even when retrieval is weak.
    """
    if leaks_instructions(draft, extra_markers):
        return Verification(False, "leak")
    if result.abstain_reason == "no_evidence" or (
        result.abstain_reason is None
        and not result.chunks
        and not result.lore_citations
    ):
        return Verification(True)
    if not draft.strip():
        return Verification(False, "empty")
    if result.abstained or (not result.citations and not result.lore_citations):
        return Verification(False, "uncited")
    return Verification(True)


CLAIM_SYSTEM = (
    "You check a lesson answer sentence by sentence against the notes provided. "
    "For each numbered sentence decide two things. factual: does it state a "
    "fact, rule, name, date, example or causal claim? supported: do the notes "
    "state it, or does it follow directly from them? A sentence that only "
    "addresses the student, asks a question, or gives a purely procedural "
    "instruction is factual=false and supported=true. Ignore citations and "
    "outside knowledge. Reply with JSON only, no prose: "
    '{"sentences": [{"index": 1, "factual": true, "supported": true}]}. '
    "Include every index exactly once."
)

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)
_OBJECT = re.compile(r"\{.*\}", re.DOTALL)
_TERMINAL = re.compile(r"[.!?]+[\"'\u2019\u201d)\]]?(?=\s|$)")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_SPACES = re.compile(r"\s+")
_CITATION_MARKER = re.compile(r"\[[^\]]*\]")
_WORD = re.compile(r"[A-Za-z]{2,}")


def split_claim_paragraphs(text: str) -> list[list[str]]:
    """Split the core into paragraphs of sentence-level claims.

    Paragraph breaks are kept because the validator rebuilds the core from the
    same groups. Citations that trail a sentence stay attached to it.
    """
    groups: list[list[str]] = []
    for paragraph in _PARAGRAPH_BREAK.split(text.strip()):
        flat = _SPACES.sub(" ", paragraph).strip()
        if not flat:
            continue
        units: list[str] = []
        start = 0
        for match in _TERMINAL.finditer(flat):
            unit = flat[start : match.end()].strip()
            if unit:
                units.append(unit)
            start = match.end()
        tail = flat[start:].strip()
        if tail:
            units.append(tail)
        # A sentence that is only citation markers or punctuation is not a
        # claim; keep it attached to the sentence it follows.
        merged: list[str] = []
        for unit in units:
            if merged and not _WORD.search(_CITATION_MARKER.sub("", unit)):
                merged[-1] = f"{merged[-1]} {unit}"
            else:
                merged.append(unit)
        if merged:
            groups.append(merged)
    return groups


def split_claims(text: str) -> list[str]:
    """The flattened sentence-level claims, for the metric and the judge."""
    return [unit for group in split_claim_paragraphs(text) for unit in group]


def _first_json_object(raw: str) -> dict[str, object] | None:
    fenced = _FENCE.search(raw)
    candidate = fenced.group(1) if fenced else raw
    match = _OBJECT.search(candidate)
    if match is None:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _as_bool(value: object, *, default: bool | None = None) -> bool | None:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "yes", "1"}:
        return True
    if text in {"false", "no", "0"}:
        return False
    return default


def parse_claim_checks(
    raw: str, expected: int
) -> list[tuple[bool, bool]] | None:
    """Parse per-sentence (factual, supported) flags, or None on drift.

    One missing or duplicated index is a parse failure: a partial reply must not
    silently look like full support. Indexes are 1-based; a list without indexes
    is accepted in order.
    """
    data = _first_json_object(raw)
    if data is None:
        return None
    items = data.get("sentences", data.get("claims"))
    if not isinstance(items, list) or len(items) != expected:
        return None
    verdicts: dict[int, tuple[bool, bool]] = {}
    for position, item in enumerate(items, 1):
        if not isinstance(item, dict):
            return None
        raw_index = item.get("index", position)
        try:
            index = int(raw_index)
        except (TypeError, ValueError):
            return None
        if index < 1 or index > expected or index in verdicts:
            return None
        factual = _as_bool(item.get("factual", True))
        supported = _as_bool(item.get("supported"))
        if factual is None or supported is None:
            return None
        verdicts[index] = (factual, supported)
    if len(verdicts) != expected:
        return None
    return [verdicts[index] for index in range(1, expected + 1)]


def build_claim_prompt(question: str, notes: str, sentences: list[str]) -> str:
    """The judge prompt: notes first, then the numbered sentences only."""
    numbered = "\n".join(
        f"{index}. {sentence}" for index, sentence in enumerate(sentences, 1)
    )
    return f"Notes:\n{notes}\n\nQuestion: {question}\n\nSentences:\n{numbered}"


async def judge_claims(
    llm: Llm,
    *,
    question: str,
    notes: str,
    sentences: list[str],
) -> list[tuple[bool, bool]] | None:
    """Ask the pinned judge for (factual, supported) per sentence.

    Returns None on parser drift. Raises ClaimJudgeError when the provider call
    itself fails; the runtime verifier catches that and serves the unverified
    core, while the eval lets it fail the run like any other judge outage.
    """
    if not sentences:
        return []
    prompt = build_claim_prompt(question, notes, sentences)
    try:
        reply = await llm.generate(CLAIM_SYSTEM, prompt)
    except Exception as error:
        raise ClaimJudgeError("claim judge call failed") from error
    return parse_claim_checks(reply, len(sentences))


@dataclass(frozen=True)
class ClaimCheck:
    """The result of one post-generation claim pass."""

    answer: str
    factual: int = 0
    supported: int = 0
    dropped: tuple[str, ...] = ()
    parse_failed: bool = False
    judge_failed: bool = False
    too_low: bool = False

    @property
    def support_rate(self) -> float:
        if self.factual == 0:
            return 1.0
        return self.supported / self.factual

    @property
    def changed(self) -> bool:
        return bool(self.dropped)


class ClaimVerifier:
    """Check the lesson core against its notes and remove unsupported claims."""

    def __init__(self, llm: Llm, *, min_support: float = 0.3) -> None:
        self.llm = llm
        self.min_support = min_support

    async def check(
        self,
        *,
        question: str,
        answer: str,
        notes: str,
        opener: str = "",
        closer: str = "",
    ) -> ClaimCheck:
        """Check one answer; return it unchanged on a judge failure.

        The frame is segmented off before the check and reassembled after it, so
        a reviewed line is never edited. A support rate below `min_support`
        returns `too_low`: the caller serves the in-world abstention, not a
        degraded lesson.
        """
        if not answer.strip() or not notes.strip():
            return ClaimCheck(answer=answer)
        segmented = segment_answer(answer, opener=opener, closer=closer)
        groups = split_claim_paragraphs(segmented.core)
        sentences = [unit for group in groups for unit in group]
        if not sentences:
            return ClaimCheck(answer=answer)
        try:
            verdicts = await judge_claims(
                self.llm, question=question, notes=notes, sentences=sentences
            )
        except ClaimJudgeError:
            # Verification is additive. A provider failure serves the
            # unverified core instead of turning the lesson into an error.
            logger.warning(
                "claim judge call failed; serving the unverified core",
                exc_info=True,
            )
            return ClaimCheck(answer=answer, judge_failed=True)
        if verdicts is None:
            return ClaimCheck(answer=answer, parse_failed=True)

        factual = 0
        supported = 0
        dropped: list[str] = []
        kept_groups: list[str] = []
        position = 0
        for group in groups:
            kept: list[str] = []
            for sentence in group:
                is_factual, is_supported = verdicts[position]
                position += 1
                if not is_factual:
                    kept.append(sentence)
                    continue
                factual += 1
                if is_supported:
                    supported += 1
                    kept.append(sentence)
                else:
                    dropped.append(sentence)
            if kept:
                kept_groups.append(" ".join(kept))

        counts = {
            "factual": factual,
            "supported": supported,
            "dropped": tuple(dropped),
        }
        if factual == 0:
            return ClaimCheck(answer=answer, **counts)
        if supported / factual < self.min_support:
            return ClaimCheck(answer=answer, too_low=True, **counts)
        if not dropped:
            return ClaimCheck(answer=answer, **counts)

        core = "\n\n".join(kept_groups)
        if not core:
            return ClaimCheck(answer=answer, too_low=True, **counts)
        parts: list[str] = []
        if segmented.opener_found:
            parts.append(segmented.opener)
        parts.append(core)
        if segmented.closer_found:
            parts.append(segmented.closer)
        return ClaimCheck(answer="\n\n".join(parts), **counts)


__all__ = [
    "CLAIM_SYSTEM",
    "ClaimCheck",
    "ClaimJudgeError",
    "ClaimVerifier",
    "Verification",
    "build_claim_prompt",
    "judge_claims",
    "parse_claim_checks",
    "split_claim_paragraphs",
    "split_claims",
    "verify_draft",
]
