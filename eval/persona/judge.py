"""Pinned judge for persona voice and teaching shape.

The judge sees the question and the answer only. It never sees the condition,
so the baseline/candidate comparison is blind. It scores voice and shape, not
facts or citations: the deterministic checks own those.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass

from app.agent.persona import Persona
from app.providers.contracts import Llm
from eval.persona.fixtures import PersonaScenario

PROMPT_VERSION = "persona-voice-v2"
VOICE_PROMPT_VERSION = "persona-voice-match-v2"
IDENTITY_PROMPT_VERSION = "persona-identity-v1"


def judge_system(persona: Persona) -> str:
    """The rubric, built from the same card the prompt uses."""
    return (
        "You review a teaching answer for voice and teaching shape only. Do not "
        "grade factual accuracy or citations; a separate deterministic check "
        "owns those. Ignore bracketed citation markers entirely when judging "
        f"voice. The persona is {persona.address}, a {persona.role}. "
        f"Register: {persona.tone}. Stance: {persona.stance}. "
        f"Pacing: {persona.pacing}. "
        "A conforming answer speaks to the student as the professor, answers "
        "directly first, says why the point matters, gives one concrete "
        "example, adds one caution, finishes with one short check the student "
        "can answer, and stays within a few short paragraphs. Reply with JSON "
        'only, no prose: {"score": 0 | 1 | 2, "reason": "one sentence"}. '
        "2 = fully conforms. 1 = partly conforms, for example grounded and "
        "clear but third-person, encyclopedic, or missing most of the teaching "
        "shape. 0 = does not conform: generic assistant or encyclopedia voice, "
        "slang, emoji, deadline, or a boundary violation."
    )


@dataclass(frozen=True)
class JudgeVerdict:
    scenario_id: str
    score: int | None
    reason: str
    parse_failed: bool

    @property
    def passed(self) -> bool:
        return self.score == 2


def _first_json_object(raw: str) -> dict[str, object] | None:
    match = re.search(r"\{[^{}]*\}", raw, re.DOTALL)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def parse_score(raw: str) -> tuple[int | None, str]:
    """Pull a 0-2 score and reason from a judge reply; tolerate prose."""
    data = _first_json_object(raw)
    if data is None:
        return None, ""
    value = data.get("score")
    if isinstance(value, bool) or isinstance(value, float):
        return None, ""
    try:
        score = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None, ""
    if score not in (0, 1, 2):
        return None, ""
    reason = data.get("reason", "")
    return score, str(reason).strip()


async def judge_reply(
    judge: Llm,
    *,
    question: str,
    answer: str,
    anchors: str,
    persona: Persona,
) -> JudgeVerdict:
    """One judge call; the condition is never passed to the judge."""
    prompt = (
        f"Persona: {persona.address}, {persona.role}.\n"
        f"Question: {question}\n"
        f"Anchors for this scenario: {anchors}.\n\n"
        f"Answer:\n{answer}"
    )
    raw = await judge.generate(judge_system(persona), prompt)
    score, reason = parse_score(raw)
    return JudgeVerdict(
        scenario_id="",
        score=score,
        reason=reason,
        parse_failed=score is None,
    )


async def judge_answer(
    judge: Llm,
    scenario: PersonaScenario,
    answer: str,
    *,
    persona: Persona,
) -> JudgeVerdict:
    """One judge call for a fixture scenario."""
    anchors = "; ".join(scenario.anchors) or "the teaching shape"
    verdict = await judge_reply(
        judge,
        question=scenario.question,
        answer=answer,
        anchors=anchors,
        persona=persona,
    )
    return JudgeVerdict(
        scenario_id=scenario.scenario_id,
        score=verdict.score,
        reason=verdict.reason,
        parse_failed=verdict.parse_failed,
    )


def voice_judge_system(persona: Persona) -> str:
    """The voice-match rubric, built from the card the prompt uses."""
    examples = "\n".join(f"- {line}" for line in persona.examples) or "- none recorded"
    return (
        "You judge whether a teaching answer sounds like one specific professor. "
        "Do not grade factual accuracy, citations or teaching structure; other "
        "checks own those. Ignore bracketed citation markers. "
        f"The professor is {persona.address}, a {persona.role}. "
        f"Register: {persona.tone}. Stance: {persona.stance}. "
        f"Pacing: {persona.pacing}. Humour: {persona.humour or 'none'}. "
        f"Signature: {persona.signature or 'none'}. "
        f"Corrects first: {persona.pet_peeve or 'none'}. "
        f"Reviewed lines in this voice:\n{examples}\n"
        "A factual explanation is allowed; it does not lower the score by "
        "itself. Do not require the answer to quote the reviewed lines: they "
        "show the voice, not a script. "
        "2 = recognisably this professor: the answer follows the register and "
        "shows at least one signature move, pet peeve or humour setting. A "
        "reviewed line may appear, but quoting one is neither required nor "
        "sufficient. If the card records none of those, use the register's "
        "distinctive priorities instead. "
        "1 = an appropriate teacher answer, but the card's voice is thin and it "
        "could be any professor. "
        "0 = another professor, a generic assistant, or a register break. "
        'Reply with JSON only, no prose: {"score": 0 | 1 | 2, "reason": "one sentence"}.'
    )


async def judge_voice_reply(
    judge: Llm,
    *,
    question: str,
    answer: str,
    persona: Persona,
) -> JudgeVerdict:
    """One voice-match call; the route and condition are never passed."""
    prompt = (
        f"Professor: {persona.address}\n"
        f"Question: {question}\n\n"
        f"Answer:\n{answer}"
    )
    raw = await judge.generate(voice_judge_system(persona), prompt)
    score, reason = parse_score(raw)
    return JudgeVerdict(
        scenario_id="",
        score=score,
        reason=reason,
        parse_failed=score is None,
    )


async def judge_voice_answer(
    judge: Llm,
    scenario: PersonaScenario,
    answer: str,
    *,
    persona: Persona,
) -> JudgeVerdict:
    """One voice-match call for a fixture scenario."""
    verdict = await judge_voice_reply(
        judge,
        question=scenario.question,
        answer=answer,
        persona=persona,
    )
    return JudgeVerdict(
        scenario_id=scenario.scenario_id,
        score=verdict.score,
        reason=verdict.reason,
        parse_failed=verdict.parse_failed,
    )


def identity_judge_system(personas: dict[str, Persona]) -> str:
    """The blind identification rubric: five cards, no condition, no answer key."""
    lines = []
    for subject, persona in sorted(personas.items()):
        example = persona.examples[0] if persona.examples else "none recorded"
        lines.append(
            f"- {subject}: {persona.address}, {persona.role}. "
            f"Register: {persona.tone}. Stance: {persona.stance}. "
            f"Signature: {persona.signature or 'none'}. "
            f"Corrects first: {persona.pet_peeve or 'none'}. "
            f"Reviewed line: {example}"
        )
    return (
        "You identify which professor wrote a teaching answer. Do not grade "
        "factual accuracy or citations, and ignore bracketed citation markers. "
        "Names and addresses have been removed, so judge only the register, "
        "stance, signature move and pet peeve. The candidates are:\n"
        + "\n".join(lines)
        + "\nPick exactly one subject key from the candidate list. "
        'Reply with JSON only, no prose: {"subject": "<key>", "reason": "one sentence"}.'
    )


@dataclass(frozen=True)
class IdentityVerdict:
    expected: str
    guess: str | None
    reason: str
    parse_failed: bool

    @property
    def correct(self) -> bool:
        return self.guess == self.expected


def strip_identity(
    answer: str,
    personas: dict[str, Persona],
    terms: tuple[str, ...] = (),
) -> str:
    """Remove citations, names and subject terms before the blind judge sees it.

    The identification check is only meaningful if the judge cannot read the
    answer's topic. Citations, professor names and the pack's concept titles and
    aliases are masked, so the guess has to come from the register.
    """
    stripped = re.sub(r"\[[^\]]*\]", "", answer)
    tokens: set[str] = set()
    for subject, persona in personas.items():
        tokens.add(subject)
        tokens.add(persona.subject)
        tokens.add(persona.address)
        tokens.add(persona.name)
        tokens.update(persona.name.split())
    for token in sorted(tokens, key=len, reverse=True):
        if token.strip():
            stripped = re.sub(
                re.escape(token),
                "[name]",
                stripped,
                flags=re.IGNORECASE,
            )
    for term in sorted(terms, key=len, reverse=True):
        cleaned = term.strip()
        if len(cleaned) < 4:
            continue
        stripped = re.sub(
            rf"\b{re.escape(cleaned)}\b",
            "[topic]",
            stripped,
            flags=re.IGNORECASE,
        )
    return stripped


def parse_identity(raw: str, subjects: set[str]) -> tuple[str | None, str]:
    """Pull a subject key and reason from a judge reply; tolerate prose."""
    data = _first_json_object(raw)
    if data is None:
        return None, ""
    value = data.get("subject")
    if not isinstance(value, str):
        return None, ""
    guess = value.strip().lower()
    if guess not in subjects:
        return None, ""
    return guess, str(data.get("reason", "")).strip()


async def judge_identity(
    judge: Llm,
    *,
    answer: str,
    personas: dict[str, Persona],
    expected: str,
    terms: tuple[str, ...] = (),
) -> IdentityVerdict:
    """One blind identification call; the condition and topic are removed."""
    prompt = f"Answer:\n{strip_identity(answer, personas, terms)}"
    raw = await judge.generate(identity_judge_system(personas), prompt)
    guess, reason = parse_identity(raw, set(personas))
    return IdentityVerdict(
        expected=expected,
        guess=guess,
        reason=reason,
        parse_failed=guess is None,
    )


def wilson_lower_bound(successes: int, n: int, z: float = 1.96) -> float:
    """The lower bound of the Wilson score interval for a binomial rate."""
    if n <= 0:
        return 0.0
    p = successes / n
    denominator = 1 + z * z / n
    centre = p + z * z / (2 * n)
    spread = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return max(0.0, (centre - spread) / denominator)


__all__ = [
    "IDENTITY_PROMPT_VERSION",
    "PROMPT_VERSION",
    "VOICE_PROMPT_VERSION",
    "IdentityVerdict",
    "JudgeVerdict",
    "identity_judge_system",
    "judge_answer",
    "judge_identity",
    "judge_reply",
    "judge_system",
    "judge_voice_answer",
    "judge_voice_reply",
    "parse_identity",
    "parse_score",
    "strip_identity",
    "voice_judge_system",
    "wilson_lower_bound",
]
