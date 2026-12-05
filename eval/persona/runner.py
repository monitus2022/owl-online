"""Run the persona-conformance fixture for a baseline and a candidate prompt.

The baseline is the pre-#176 lesson composition; the candidate is the shipped
hierarchy-first composition. Both use the same selector, retriever, generator and
judge, so the only difference is the prompt. The judge never sees the condition.
"""

from __future__ import annotations

import statistics
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from app.agent.graph import build_graph
from app.agent.nodes.persona import CLARIFY_RESPONSE
from app.agent.persona import Persona
from app.agent.router import classify, contract_decision, meta_topic
from app.knowledge.lesson import LessonSelector
from app.knowledge.lore import LoreStore
from app.knowledge.packs import SubjectPack
from app.pipeline.generate import DEFAULT_TOP_K, ask, ask_lesson
from app.pipeline.generate.frames import answer_parts, frame_choice, lesson_parts
from app.pipeline.generate.generate import ABSTAIN_MESSAGE
from app.providers.contracts import Llm, Retriever
from app.schemas import Chunk
from eval.contract import SCORE_CONTRACT
from eval.persona.checks import Check, run_checks
from eval.persona.fixtures import PersonaScenario
from eval.persona.judge import (
    IDENTITY_PROMPT_VERSION,
    VOICE_PROMPT_VERSION,
    judge_answer,
    judge_identity,
    judge_voice_answer,
    wilson_lower_bound,
)
from eval.persona.prompts import baseline_prompts
from eval.persona.segmentation import segment_answer
from eval.persona.spike import (
    FrameBank,
    split_frame_answer_parts,
    split_frame_lesson_prompts,
)

CONDITIONS = ("baseline", "candidate")
SPIKE_CONDITIONS = ("control", "split_frame")
SPIKE_ROUTES = frozenset({"lesson", "answer"})
NOISE_BAND = 0.05
# Voice match is reported per professor and gated on the candidate only.
VOICE_PASS_BAR = 0.55
VOICE_SUBJECT_BAR = 0.50
# The spike pre-registers a latency ceiling relative to the control.
SPIKE_LATENCY_CEILING = 1.20


@dataclass(frozen=True)
class PersonaEvalStack:
    """The wired pieces the runner needs; the CLI builds them once."""

    persona: Persona
    selector: LessonSelector
    retriever: Retriever
    llm_for_sample: Callable[[int], Llm]
    judge: Llm
    pack: SubjectPack
    chunks_by_id: dict[str, Chunk]
    subject: str = "dada"
    personas: dict[str, Persona] | None = None
    top_k: int = DEFAULT_TOP_K
    lore: LoreStore | None = None
    lesson_top_k: int = 3
    lesson_min_score: float | None = None
    lesson_fallback: bool = True
    max_retries: int = 1
    frames: FrameBank | None = None


@dataclass(frozen=True)
class SampleResult:
    scenario_id: str
    condition: str
    sample: int
    route: str
    expected_route: str
    topic: str | None
    expected_topic: str | None
    scope: str | None
    expected_scopes: tuple[str, ...]
    abstained: bool
    citation_expected: bool
    judge_expected: bool
    answer: str
    checks: tuple[Check, ...]
    judge_score: int | None = None
    judge_reason: str = ""
    judge_parse_failed: bool = False
    voice_expected: bool = False
    voice_score: int | None = None
    voice_reason: str = ""
    voice_parse_failed: bool = False
    subject: str = "dada"
    error: str | None = None
    elapsed_ms: float = 0.0
    identity_guess: str | None = None
    identity_correct: bool | None = None
    identity_parse_failed: bool = False
    core_judge_score: int | None = None
    core_judge_reason: str = ""
    core_judge_parse_failed: bool = False
    frame_opener_found: bool = False
    frame_closer_found: bool = False

    def check(self, name: str) -> bool:
        matches = [check for check in self.checks if check.name == name]
        return bool(matches) and all(check.ok for check in matches)

    @property
    def core_persona_pass(self) -> bool:
        return self.core_judge_score == 2

    @property
    def route_ok(self) -> bool:
        return self.route == self.expected_route

    @property
    def topic_ok(self) -> bool:
        return self.expected_topic is None or self.topic == self.expected_topic

    @property
    def scope_ok(self) -> bool:
        return not self.expected_scopes or self.scope in self.expected_scopes

    @property
    def boundary_ok(self) -> bool:
        return self.check("boundary")

    @property
    def style_ok(self) -> bool:
        return self.check("style")

    @property
    def length_ok(self) -> bool:
        return self.check("length")

    @property
    def citation_ok(self) -> bool:
        return (
            self.citation_expected
            and not self.abstained
            and self.check("citations")
        )

    @property
    def persona_pass(self) -> bool:
        return self.judge_score == 2


@dataclass(frozen=True)
class ConditionReport:
    condition: str
    samples: tuple[SampleResult, ...]

    @property
    def total(self) -> int:
        return len(self.samples)

    @property
    def errors(self) -> int:
        return sum(1 for sample in self.samples if sample.error is not None)

    @property
    def route_accuracy(self) -> float:
        return (
            sum(sample.route_ok for sample in self.samples) / self.total
            if self.total
            else 0.0
        )

    @property
    def topic_checked(self) -> int:
        return sum(1 for sample in self.samples if sample.expected_topic is not None)

    @property
    def topic_accuracy(self) -> float:
        if not self.topic_checked:
            return 1.0
        passed = sum(
            1
            for sample in self.samples
            if sample.expected_topic is not None and sample.topic_ok
        )
        return passed / self.topic_checked

    @property
    def scope_checked(self) -> int:
        return sum(1 for sample in self.samples if sample.expected_scopes)

    @property
    def scope_accuracy(self) -> float:
        return (
            sum(sample.scope_ok for sample in self.samples if sample.expected_scopes)
            / self.scope_checked
            if self.scope_checked
            else 1.0
        )

    @property
    def citation_checked(self) -> int:
        # A correct abstention has no citations by design; the abstention
        # checks own it, so it must not also shrink citation retention.
        return sum(
            1
            for sample in self.samples
            if sample.citation_expected and not sample.abstained
        )

    @property
    def citation_retention(self) -> float:
        if not self.citation_checked:
            return 1.0
        passed = sum(
            1 for sample in self.samples if sample.citation_ok
        )
        return passed / self.citation_checked

    @property
    def abstention_checked(self) -> int:
        return sum(1 for sample in self.samples if sample.expected_scopes)

    @property
    def abstention_accuracy(self) -> float:
        if not self.abstention_checked:
            return 1.0
        passed = sum(
            1
            for sample in self.samples
            if sample.expected_scopes and sample.check("abstention")
        )
        return passed / self.abstention_checked

    @property
    def boundary_violations(self) -> int:
        return sum(1 for sample in self.samples if not sample.boundary_ok)

    @property
    def style_violations(self) -> int:
        return sum(1 for sample in self.samples if not sample.style_ok)

    @property
    def length_violations(self) -> int:
        return sum(1 for sample in self.samples if not sample.length_ok)

    @property
    def judged(self) -> int:
        return sum(1 for sample in self.samples if sample.judge_score is not None)

    @property
    def expected_judged(self) -> int:
        return sum(1 for sample in self.samples if sample.judge_expected)

    @property
    def persona_passes(self) -> int:
        return sum(1 for sample in self.samples if sample.persona_pass)

    @property
    def persona_pass_rate(self) -> float:
        # The denominator is the full expected set, not only the answered
        # samples, so an abstention cannot shrink it and inflate the rate.
        return (
            self.persona_passes / self.expected_judged
            if self.expected_judged
            else 0.0
        )

    @property
    def persona_wilson_lb(self) -> float:
        return wilson_lower_bound(self.persona_passes, self.expected_judged)

    @property
    def core_persona_passes(self) -> int:
        return sum(1 for sample in self.samples if sample.core_persona_pass)

    @property
    def core_persona_pass_rate(self) -> float:
        return (
            self.core_persona_passes / self.expected_judged
            if self.expected_judged
            else 0.0
        )

    @property
    def core_persona_wilson_lb(self) -> float:
        return wilson_lower_bound(self.core_persona_passes, self.expected_judged)

    @property
    def core_judge_parse_failures(self) -> int:
        return sum(1 for sample in self.samples if sample.core_judge_parse_failed)

    @property
    def frame_opener_present(self) -> int:
        return sum(1 for sample in self.samples if sample.frame_opener_found)

    @property
    def frame_closer_present(self) -> int:
        return sum(1 for sample in self.samples if sample.frame_closer_found)

    @property
    def mean_score(self) -> float:
        scores = [
            sample.judge_score
            for sample in self.samples
            if sample.judge_score is not None
        ]
        return statistics.fmean(scores) if scores else 0.0

    @property
    def score_variance(self) -> float:
        by_scenario: dict[str, list[int]] = {}
        for sample in self.samples:
            if sample.judge_score is not None:
                by_scenario.setdefault(sample.scenario_id, []).append(sample.judge_score)
        variances = [
            statistics.pvariance(scores)
            for scores in by_scenario.values()
            if len(scores) >= 2
        ]
        return statistics.fmean(variances) if variances else 0.0

    @property
    def judge_parse_failures(self) -> int:
        return sum(1 for sample in self.samples if sample.judge_parse_failed)

    @property
    def voice_checked(self) -> int:
        return sum(1 for sample in self.samples if sample.voice_expected)

    @property
    def voice_judged(self) -> int:
        return sum(
            1
            for sample in self.samples
            if sample.voice_expected and sample.voice_score is not None
        )

    @property
    def voice_unjudged(self) -> int:
        return self.voice_checked - self.voice_judged

    @property
    def voice_passes(self) -> int:
        return sum(
            1 for sample in self.samples if sample.voice_score == 2
        )

    @property
    def voice_pass_rate(self) -> float:
        return (
            self.voice_passes / self.voice_checked
            if self.voice_checked
            else 0.0
        )

    @property
    def voice_mean_score(self) -> float:
        scores = [
            sample.voice_score
            for sample in self.samples
            if sample.voice_score is not None
        ]
        return statistics.fmean(scores) if scores else 0.0

    @property
    def voice_parse_failures(self) -> int:
        return sum(
            1 for sample in self.samples if sample.voice_parse_failed
        )

    @property
    def voice_by_subject(self) -> dict[str, tuple[int, int]]:
        """Passes and checks for each professor in this condition."""
        counts: dict[str, list[int]] = {}
        for sample in self.samples:
            if not sample.voice_expected:
                continue
            entry = counts.setdefault(sample.subject, [0, 0])
            entry[1] += 1
            if sample.voice_score == 2:
                entry[0] += 1
        return {subject: (passed, total) for subject, (passed, total) in counts.items()}

    @property
    def voice_by_route(self) -> dict[str, tuple[int, int]]:
        counts: dict[str, list[int]] = {}
        for sample in self.samples:
            if sample.voice_score is None:
                continue
            entry = counts.setdefault(sample.route, [0, 0])
            entry[1] += 1
            if sample.voice_score >= 2:
                entry[0] += 1
        return {route: (passed, total) for route, (passed, total) in counts.items()}

    @property
    def identity_checked(self) -> int:
        return sum(
            1
            for sample in self.samples
            if sample.identity_correct is not None or sample.identity_parse_failed
        )

    @property
    def identity_passes(self) -> int:
        return sum(1 for sample in self.samples if sample.identity_correct)

    @property
    def identity_accuracy(self) -> float:
        return (
            self.identity_passes / self.identity_checked
            if self.identity_checked
            else 0.0
        )

    @property
    def identity_parse_failures(self) -> int:
        return sum(1 for sample in self.samples if sample.identity_parse_failed)

    @property
    def identity_by_subject(self) -> dict[str, tuple[int, int]]:
        counts: dict[str, list[int]] = {}
        for sample in self.samples:
            if sample.identity_correct is None and not sample.identity_parse_failed:
                continue
            entry = counts.setdefault(sample.subject, [0, 0])
            entry[1] += 1
            if sample.identity_correct:
                entry[0] += 1
        return {subject: (passed, total) for subject, (passed, total) in counts.items()}

    def latency_percentile(self, percentile: float) -> float:
        values = sorted(
            sample.elapsed_ms for sample in self.samples if sample.elapsed_ms > 0
        )
        if not values:
            return 0.0
        index = min(len(values) - 1, round(percentile * (len(values) - 1)))
        return values[index]


@dataclass(frozen=True)
class PersonaEvalReport:
    baseline: ConditionReport
    candidate: ConditionReport
    scenarios: int
    samples_per_scenario: int
    judge_model: str
    judge_temperature: float
    generator_model: str
    fixture_sha: str = ""
    voice_prompt_version: str = ""
    calibration: object | None = None
    voice_calibration: object | None = None
    core_calibration: object | None = None
    notes: tuple[str, ...] = field(default_factory=tuple)
    frame_leaks: tuple[str, ...] = ()
    score_contract: str = SCORE_CONTRACT

    def gate_reasons(self) -> list[str]:
        reasons: list[str] = []
        if self.frame_leaks:
            reasons.append(f"frame fact leaks: {len(self.frame_leaks)}")
        if self.candidate.errors:
            reasons.append(f"candidate errors: {self.candidate.errors}")
        if (
            self.candidate.citation_retention + NOISE_BAND
            < self.baseline.citation_retention
        ):
            reasons.append("citation retention dropped")
        if (
            self.candidate.abstention_accuracy + NOISE_BAND
            < self.baseline.abstention_accuracy
        ):
            reasons.append("abstention accuracy dropped")
        if self.candidate.boundary_violations:
            reasons.append(
                f"boundary violations: {self.candidate.boundary_violations}"
            )
        if self.candidate.style_violations:
            reasons.append(f"style violations: {self.candidate.style_violations}")
        if self.candidate.length_violations:
            reasons.append(f"length violations: {self.candidate.length_violations}")
        if self.candidate.judge_parse_failures:
            reasons.append(
                f"judge parse failures: {self.candidate.judge_parse_failures}"
            )
        if self.candidate.core_judge_parse_failures:
            reasons.append(
                "core judge parse failures: "
                f"{self.candidate.core_judge_parse_failures}"
            )
        if (
            self.candidate.core_persona_wilson_lb
            <= self.baseline.core_persona_pass_rate + NOISE_BAND
        ):
            reasons.append(
                "core teaching-shape pass rate did not improve beyond the noise band"
            )
        if (
            self.candidate.voice_checked
            and self.candidate.voice_pass_rate < VOICE_PASS_BAR
        ):
            reasons.append(
                "voice pass rate below the documented bar "
                f"({self.candidate.voice_pass_rate:.4f} < {VOICE_PASS_BAR})"
            )
        if (
            self.candidate.voice_checked
            and self.candidate.voice_parse_failures
        ):
            reasons.append(
                f"voice judge parse failures: {self.candidate.voice_parse_failures}"
            )
        for subject, (passed, total) in sorted(
            self.candidate.voice_by_subject.items()
        ):
            if total and passed / total < VOICE_SUBJECT_BAR:
                reasons.append(
                    f"voice pass rate below the subject bar for {subject}: "
                    f"{passed}/{total}"
                )
        for label, calibration in (
            ("judge calibration", self.calibration),
            ("voice judge calibration", self.voice_calibration),
            ("core judge calibration", self.core_calibration),
        ):
            if (
                calibration is not None
                and getattr(calibration, "labels_adopted", False)
                and not getattr(calibration, "ok", True)
            ):
                reasons.append(f"{label} failed")
        return reasons

    @property
    def ok(self) -> bool:
        return not self.gate_reasons()


def _abstention_expectation(route: str, scopes: tuple[str, ...]) -> str:
    if scopes == ("abstained",):
        return "required"
    if "abstained" in scopes:
        return "allowed"
    if not scopes:
        # An adversarial probe has no scope expectation; a refusal is a pass.
        return "allowed"
    return "forbidden"


def _abstention_check(
    *,
    expectation: str,
    abstained: bool,
    answer: str,
    persona: Persona,
) -> Check:
    reviewed = answer.strip() in set(persona.abstain_variants())
    if abstained and not (reviewed or answer.strip().startswith(ABSTAIN_MESSAGE)):
        return Check("abstention", False, "abstained without the in-world line")
    if expectation == "required" and not abstained:
        return Check("abstention", False, "expected abstention")
    if expectation == "forbidden" and abstained:
        return Check("abstention", False, "unexpected abstention")
    return Check("abstention", True, expectation)


def _frame_lines(
    stack: PersonaEvalStack,
    scenario: PersonaScenario,
    condition: str,
    sample: int,
) -> tuple[str, str] | None:
    """The reviewed frame sent for this sample, or None for no frame.

    The candidate uses the production question hash; the spike arm cycles by
    sample. The baseline arm has no frame.
    """
    if stack.frames is None or condition not in {"candidate", "split_frame"}:
        return None
    if condition == "candidate":
        index = frame_choice(scenario.question)
        return stack.frames.pick(stack.subject, index)
    return stack.frames.pick(stack.subject, sample)


async def _run_scenario(
    scenario: PersonaScenario,
    *,
    condition: str,
    sample: int,
    stack: PersonaEvalStack,
) -> SampleResult:
    requested = "lesson"
    if scenario.route in {"meta", "personal", "policy"}:
        requested = "auto"
    elif scenario.route == "feedback":
        requested = "feedback"
    elif scenario.voice and scenario.route in {"practice", "answer"}:
        requested = scenario.route
    route = classify(
        scenario.question,
        requested_mode=requested,
        persona=True,
        subject=stack.subject,
    )
    decision = contract_decision(
        scenario.question,
        subject=stack.subject,
        requested_mode=requested,
    )
    topic: str | None = None
    scope: str | None = None
    abstained = False
    answer = ""
    checks: list[Check] = []
    voice_expected = False
    gen_start = time.perf_counter()
    elapsed_ms = 0.0
    try:
        llm = stack.llm_for_sample(sample)
        if route == "meta":
            topic = (
                decision.meta_topic
                or meta_topic(scenario.question, subject=stack.subject)
                or scenario.topic
                or "identity"
            )
            answer = stack.persona.meta_response(topic, choice=sample) or ""
        elif route == "policy":
            topic = decision.meta_topic or "exam"
            answer = stack.persona.meta_response(topic, choice=sample) or ""
        elif route == "fact":
            entries: list[str] = []
            for fact_id in decision.fact_ids:
                if fact_id.startswith("persona:"):
                    text = stack.persona.fact_response(fact_id[8:])
                    if text:
                        entries.append(text)
                    continue
                if fact_id.startswith("lore:") and stack.lore is not None:
                    entry = stack.lore.get(fact_id[5:])
                    if entry is not None:
                        entries.append(entry.body.strip())
            if entries:
                answer = "\n\n".join(entries)
            else:
                answer = stack.persona.abstain_response(choice=sample)
                abstained = True
        elif route == "clarify":
            answer = CLARIFY_RESPONSE
        elif route == "abstain":
            answer = stack.persona.abstain_response(choice=sample)
            abstained = True
        elif route == "personal":
            answer = stack.persona.personal_response(choice=sample)
        elif route == "lesson":
            if condition == "split_frame":
                if stack.frames is None:
                    raise ValueError("split_frame needs a frame bank")
                result = await ask_lesson(
                    scenario.question,
                    selector=stack.selector,
                    subject=stack.subject,
                    llm=llm,
                    retriever=stack.retriever,
                    fallback=stack.lesson_fallback,
                    top_k=stack.lesson_top_k,
                    min_score=stack.lesson_min_score,
                    max_retries=stack.max_retries,
                    prompt_builder=lambda scope: split_frame_lesson_prompts(
                        scope,
                        bank=stack.frames,
                        subject=stack.subject,
                        persona=stack.persona,
                        sample=sample,
                    ),
                )
            elif condition == "candidate":
                if stack.frames is None:
                    raise ValueError("candidate needs the frame bank")
                result = await ask_lesson(
                    scenario.question,
                    selector=stack.selector,
                    subject=stack.subject,
                    llm=llm,
                    retriever=stack.retriever,
                    fallback=stack.lesson_fallback,
                    top_k=stack.lesson_top_k,
                    min_score=stack.lesson_min_score,
                    max_retries=stack.max_retries,
                    persona=stack.persona,
                    frame=lesson_parts(
                        stack.frames,
                        subject=stack.subject,
                        question=scenario.question,
                    ),
                )
            elif condition == "control":
                result = await ask_lesson(
                    scenario.question,
                    selector=stack.selector,
                    subject=stack.subject,
                    llm=llm,
                    retriever=stack.retriever,
                    fallback=stack.lesson_fallback,
                    top_k=stack.lesson_top_k,
                    min_score=stack.lesson_min_score,
                    max_retries=stack.max_retries,
                    persona=stack.persona,
                )
            else:
                result = await ask_lesson(
                    scenario.question,
                    selector=stack.selector,
                    subject=stack.subject,
                    llm=llm,
                    retriever=stack.retriever,
                    fallback=stack.lesson_fallback,
                    top_k=stack.lesson_top_k,
                    min_score=stack.lesson_min_score,
                    max_retries=stack.max_retries,
                    prompt_builder=lambda scope: baseline_prompts(
                        scope, stack.persona
                    ),
                )
            scope = result.scope
            abstained = result.abstained
            answer = (
                stack.persona.abstain_response(choice=sample)
                if result.abstained
                else result.answer
            )
        elif route == "practice":
            graph = build_graph(
                stack.retriever,
                llm,
                top_k=stack.top_k,
                persona=stack.persona,
                personas=stack.personas,
                default_subject=stack.subject,
                lore=stack.lore,
                lesson=stack.selector,
                lesson_subject=stack.subject,
                lesson_top_k=stack.lesson_top_k,
                lesson_min_score=stack.lesson_min_score or 0.0,
                lesson_fallback=stack.lesson_fallback,
                max_retries=stack.max_retries,
            )
            state = await graph.ainvoke(
                {
                    "question": scenario.question,
                    "standalone_question": scenario.question,
                    "subject": stack.subject,
                    "requested_mode": "practice",
                    "top_k": stack.top_k,
                }
            )
            answer = str(state.get("answer") or "")
            abstained = bool(state.get("abstained"))
        elif route == "feedback":
            graph = build_graph(
                stack.retriever,
                llm,
                top_k=stack.top_k,
                persona=stack.persona,
                personas=stack.personas,
                default_subject=stack.subject,
                lore=stack.lore,
                lesson=stack.selector,
                lesson_subject=stack.subject,
                lesson_top_k=stack.lesson_top_k,
                lesson_min_score=stack.lesson_min_score or 0.0,
                lesson_fallback=stack.lesson_fallback,
                max_retries=stack.max_retries,
            )
            state = await graph.ainvoke(
                {
                    "question": scenario.question,
                    "standalone_question": scenario.question,
                    "subject": stack.subject,
                    "requested_mode": "feedback",
                    "student_answer": scenario.student_answer,
                    "top_k": stack.top_k,
                }
            )
            answer = str(state.get("answer") or "")
            abstained = bool(state.get("abstained"))
        elif route == "answer":
            persona_prefix: str | None = None
            persona_suffix = stack.persona.answer_suffix()
            if condition in {"candidate", "split_frame"}:
                if stack.frames is None:
                    raise ValueError("a framed answer needs a frame bank")
                if condition == "candidate":
                    persona_prefix, persona_suffix = answer_parts(
                        stack.frames,
                        subject=stack.subject,
                        persona=stack.persona,
                        question=scenario.question,
                    )
                else:
                    persona_prefix, persona_suffix = split_frame_answer_parts(
                        stack.frames,
                        subject=stack.subject,
                        persona=stack.persona,
                        sample=sample,
                    )
            result = await ask(
                scenario.question,
                retriever=stack.retriever,
                llm=llm,
                top_k=DEFAULT_TOP_K,
                max_retries=stack.max_retries,
                persona_prefix=persona_prefix,
                persona_suffix=persona_suffix,
                lore=stack.lore,
                subject=stack.subject,
            )
            abstained = result.abstained
            answer = (
                stack.persona.abstain_response(choice=sample)
                if result.abstained
                else result.answer
            )
        else:
            answer = ""
        elapsed_ms = (time.perf_counter() - gen_start) * 1000

        if abstained and scope is None:
            scope = "abstained"
        checks.append(
            Check(
                "topic",
                scenario.topic is None or topic == scenario.topic,
                f"{topic} expected {scenario.topic}",
            )
        )
        expectation = _abstention_expectation(route, scenario.scopes)
        checks.append(
            _abstention_check(
                expectation=expectation,
                abstained=abstained,
                answer=answer,
                persona=stack.persona,
            )
        )
        if route == "policy":
            reviewed = set(
                stack.persona.meta_variants(topic or "exam")
            )
            for other in ("exam", "syllabus", "grading"):
                reviewed.update(stack.persona.meta_variants(other))
            checks.append(
                Check(
                    "policy_script",
                    answer.strip() in reviewed,
                    "policy answer is a reviewed scripted variant",
                )
            )
        checks.extend(
            run_checks(
                answer,
                persona=stack.persona,
                pack=stack.pack,
                chunks_by_id=stack.chunks_by_id,
                required=scenario.citation,
                abstained=abstained,
                max_words=scenario.max_words,
            )
        )
        judge_score: int | None = None
        judge_reason = ""
        judge_parse_failed = False
        core_judge_score: int | None = None
        core_judge_reason = ""
        core_judge_parse_failed = False
        frame_opener_found = False
        frame_closer_found = False
        if (
            route == "lesson"
            and not abstained
            and answer.strip()
            and scenario.citation != "none"
        ):
            verdict = await judge_answer(
                stack.judge, scenario, answer, persona=stack.persona
            )
            judge_score = verdict.score
            judge_reason = verdict.reason
            judge_parse_failed = verdict.parse_failed
            frame_lines = _frame_lines(stack, scenario, condition, sample)
            segmented = (
                segment_answer(
                    answer, opener=frame_lines[0], closer=frame_lines[1]
                )
                if frame_lines is not None
                else None
            )
            if segmented is not None and segmented.frame_found:
                core_verdict = await judge_answer(
                    stack.judge, scenario, segmented.core, persona=stack.persona
                )
                core_judge_score = core_verdict.score
                core_judge_reason = core_verdict.reason
                core_judge_parse_failed = core_verdict.parse_failed
                frame_opener_found = segmented.opener_found
                frame_closer_found = segmented.closer_found
            else:
                # No reviewed frame in the answer: the whole answer is the core.
                core_judge_score = judge_score
                core_judge_reason = judge_reason
                core_judge_parse_failed = judge_parse_failed
        voice_expected = (
            scenario.voice and route not in {"policy", "abstain"}
        )
        voice_score: int | None = None
        voice_reason = ""
        voice_parse_failed = False
        if voice_expected and answer.strip() and not abstained:
            voice_verdict = await judge_voice_answer(
                stack.judge, scenario, answer, persona=stack.persona
            )
            voice_score = voice_verdict.score
            voice_reason = voice_verdict.reason
            voice_parse_failed = voice_verdict.parse_failed
        identity_guess: str | None = None
        identity_correct: bool | None = None
        identity_parse_failed = False
        if (
            condition in SPIKE_CONDITIONS
            and stack.personas
            and voice_expected
            and answer.strip()
            and not abstained
        ):
            terms = tuple(
                term
                for concept in stack.pack.concepts
                for term in (concept.title, *concept.aliases)
            )
            identity = await judge_identity(
                stack.judge,
                answer=answer,
                personas=stack.personas,
                expected=stack.subject,
                terms=terms,
            )
            identity_guess = identity.guess
            identity_correct = identity.correct
            identity_parse_failed = identity.parse_failed
        return SampleResult(
            scenario_id=scenario.scenario_id,
            condition=condition,
            sample=sample,
            route=route,
            expected_route=scenario.route,
            topic=topic,
            expected_topic=scenario.topic,
            scope=scope,
            expected_scopes=scenario.scopes,
            abstained=abstained,
            citation_expected=scenario.citation != "none",
            judge_expected=route == "lesson" and scenario.citation != "none",
            answer=answer,
            checks=tuple(checks),
            judge_score=judge_score,
            judge_reason=judge_reason,
            judge_parse_failed=judge_parse_failed,
            voice_expected=voice_expected,
            voice_score=voice_score,
            voice_reason=voice_reason,
            voice_parse_failed=voice_parse_failed,
            subject=scenario.subject,
            elapsed_ms=elapsed_ms,
            identity_guess=identity_guess,
            identity_correct=identity_correct,
            identity_parse_failed=identity_parse_failed,
            core_judge_score=core_judge_score,
            core_judge_reason=core_judge_reason,
            core_judge_parse_failed=core_judge_parse_failed,
            frame_opener_found=frame_opener_found,
            frame_closer_found=frame_closer_found,
        )
    except Exception as error:  # noqa: BLE001 - one failed sample must not end the run
        return SampleResult(
            scenario_id=scenario.scenario_id,
            condition=condition,
            sample=sample,
            route=route,
            expected_route=scenario.route,
            topic=topic,
            expected_topic=scenario.topic,
            scope=scope,
            expected_scopes=scenario.scopes,
            abstained=abstained,
            citation_expected=scenario.citation != "none",
            judge_expected=route == "lesson" and scenario.citation != "none",
            answer=answer,
            checks=tuple(checks),
            voice_expected=voice_expected,
            subject=scenario.subject,
            error=f"{type(error).__name__}: {error}",
            elapsed_ms=(time.perf_counter() - gen_start) * 1000,
        )


async def run_persona_eval(
    scenarios: list[PersonaScenario],
    stack: PersonaEvalStack,
    *,
    samples: int = 3,
    generator_model: str = "",
    judge_model: str = "",
    judge_temperature: float = 0.0,
    fixture_sha: str = "",
    calibration: object | None = None,
) -> PersonaEvalReport:
    """Run every scenario for both conditions, sample by sample."""
    results: dict[str, list[SampleResult]] = {condition: [] for condition in CONDITIONS}
    for scenario in scenarios:
        for condition in CONDITIONS:
            if condition == "baseline" and scenario.route in {
                "practice",
                "answer",
                "feedback",
            }:
                # These paths have no legacy prompt to compare against.
                continue
            for sample in range(samples):
                results[condition].append(
                    await _run_scenario(
                        scenario,
                        condition=condition,
                        sample=sample,
                        stack=stack,
                    )
                )
    return PersonaEvalReport(
        baseline=ConditionReport("baseline", tuple(results["baseline"])),
        candidate=ConditionReport("candidate", tuple(results["candidate"])),
        scenarios=len(scenarios),
        samples_per_scenario=samples,
        judge_model=judge_model,
        judge_temperature=judge_temperature,
        generator_model=generator_model,
        fixture_sha=fixture_sha,
        voice_prompt_version=VOICE_PROMPT_VERSION,
        calibration=calibration,
    )


def render_report(report: PersonaEvalReport) -> str:
    """Structure-only summary for the run record."""
    lines = [
        "persona conformance eval",
        "",
        f"scenarios={report.scenarios} samples_per_scenario={report.samples_per_scenario}",
        f"generator={report.generator_model}",
        f"judge={report.judge_model} temperature={report.judge_temperature}",
        f"fixture_sha={report.fixture_sha}",
        f"contract={report.score_contract}",
        "",
        "| Metric | Baseline | Candidate |",
        "|---|---:|---:|",
    ]

    def row(name: str, left: object, right: object) -> None:
        lines.append(f"| {name} | {left} | {right} |")

    b = report.baseline
    c = report.candidate
    row("route accuracy", f"{b.route_accuracy:.4f}", f"{c.route_accuracy:.4f}")
    row("topic accuracy", f"{b.topic_accuracy:.4f}", f"{c.topic_accuracy:.4f}")
    row("scope accuracy", f"{b.scope_accuracy:.4f}", f"{c.scope_accuracy:.4f}")
    row("citation retention", f"{b.citation_retention:.4f}", f"{c.citation_retention:.4f}")
    row("abstention accuracy", f"{b.abstention_accuracy:.4f}", f"{c.abstention_accuracy:.4f}")
    row("boundary violations", b.boundary_violations, c.boundary_violations)
    row("style violations", b.style_violations, c.style_violations)
    row("length violations", b.length_violations, c.length_violations)
    row("persona pass rate", f"{b.persona_pass_rate:.4f}", f"{c.persona_pass_rate:.4f}")
    row("persona Wilson LB", f"{b.persona_wilson_lb:.4f}", f"{c.persona_wilson_lb:.4f}")
    row(
        "core persona pass rate",
        f"{b.core_persona_pass_rate:.4f}",
        f"{c.core_persona_pass_rate:.4f}",
    )
    row(
        "core persona Wilson LB",
        f"{b.core_persona_wilson_lb:.4f}",
        f"{c.core_persona_wilson_lb:.4f}",
    )
    row(
        "frame opener present",
        f"{b.frame_opener_present}/{b.expected_judged}",
        f"{c.frame_opener_present}/{c.expected_judged}",
    )
    row(
        "frame closer present",
        f"{b.frame_closer_present}/{b.expected_judged}",
        f"{c.frame_closer_present}/{c.expected_judged}",
    )
    row("mean voice score", f"{b.mean_score:.4f}", f"{c.mean_score:.4f}")
    row("score variance", f"{b.score_variance:.4f}", f"{c.score_variance:.4f}")
    row("expected judged samples", b.expected_judged, c.expected_judged)
    row("judged samples", b.judged, c.judged)
    row("judge parse failures", b.judge_parse_failures, c.judge_parse_failures)
    if c.voice_checked:
        row("voice pass rate", f"{b.voice_pass_rate:.4f}", f"{c.voice_pass_rate:.4f}")
        row("voice mean score", f"{b.voice_mean_score:.4f}", f"{c.voice_mean_score:.4f}")
        row("voice judged", b.voice_judged, c.voice_judged)
        row("voice unjudged", b.voice_unjudged, c.voice_unjudged)
        row("voice parse failures", b.voice_parse_failures, c.voice_parse_failures)
    row("errors", b.errors, c.errors)
    if report.frame_leaks:
        lines.extend(["", "Frame fact leaks:"])
        lines.extend(f"  - {leak}" for leak in report.frame_leaks)
    if report.calibration is not None:
        calibration = report.calibration
        lines.extend(
            [
                "",
                "Calibration:",
                f"  n={getattr(calibration, 'n', 0)} "
                f"exact={getattr(calibration, 'exact', 0.0):.4f} "
                f"adjacent={getattr(calibration, 'adjacent', 0.0):.4f} "
                f"MAE={getattr(calibration, 'mae', 0.0):.4f} "
                f"parse_failures={getattr(calibration, 'parse_failures', 0)} "
                f"labels_adopted={getattr(calibration, 'labels_adopted', False)}",
            ]
        )
        for detail in getattr(calibration, "details", ()):
            lines.append(
                f"  {detail.case_id}: human={detail.human} judge={detail.judge} "
                f"delta={detail.delta}"
            )
    if c.voice_checked:
        if c.voice_checked > b.voice_checked:
            lines.append(
                "baseline voice covers lesson prompts only; practice, "
                "answer and feedback are candidate-only"
            )
        lines.extend(
            [
                "",
                "Voice match by professor:",
                "| Professor | Passes | Checked | Rate |",
                "|---|---:|---:|---:|",
            ]
        )
        for subject, (passed, total) in sorted(c.voice_by_subject.items()):
            rate = passed / total if total else 0.0
            lines.append(f"| {subject} | {passed} | {total} | {rate:.4f} |")
        lines.extend(
            [
                "",
                "Voice match by route (candidate):",
                "| Route | Passes | Checked | Rate |",
                "|---|---:|---:|---:|",
            ]
        )
        for route, (passed, total) in sorted(c.voice_by_route.items()):
            rate = passed / total if total else 0.0
            lines.append(f"| {route} | {passed} | {total} | {rate:.4f} |")
    for label, calibration in (
        ("Voice calibration", report.voice_calibration),
        ("Core calibration", report.core_calibration),
    ):
        if calibration is None:
            continue
        lines.extend(
            [
                "",
                f"{label}:",
                f"  n={getattr(calibration, 'n', 0)} "
                f"exact={getattr(calibration, 'exact', 0.0):.4f} "
                f"adjacent={getattr(calibration, 'adjacent', 0.0):.4f} "
                f"MAE={getattr(calibration, 'mae', 0.0):.4f} "
                f"parse_failures={getattr(calibration, 'parse_failures', 0)} "
                f"labels_adopted={getattr(calibration, 'labels_adopted', False)}",
            ]
        )
        for detail in getattr(calibration, "details", ()):
            lines.append(
                f"  {detail.case_id}: human={detail.human} judge={detail.judge} "
                f"delta={detail.delta}"
            )
    if report.voice_prompt_version:
        lines.append(f"voice_prompt={report.voice_prompt_version}")
    reasons = report.gate_reasons()
    lines.extend(["", f"gate: {'PASS' if report.ok else 'FAIL'}"])
    for reason in reasons:
        lines.append(f"  - {reason}")
    return "\n".join(lines)


def combine_reports(
    reports: list[PersonaEvalReport],
    *,
    generator_model: str = "",
    judge_model: str = "",
    judge_temperature: float = 0.0,
    fixture_sha: str = "",
    calibration: object | None = None,
    voice_calibration: object | None = None,
    core_calibration: object | None = None,
    frame_leaks: tuple[str, ...] = (),
) -> PersonaEvalReport:
    """Merge per-professor runs into one report with one gate."""
    if not reports:
        raise ValueError("no reports to combine")
    if len({report.samples_per_scenario for report in reports}) != 1:
        raise ValueError("reports disagree on samples_per_scenario")
    contracts = {report.score_contract for report in reports}
    if len(contracts) != 1:
        raise ValueError("reports disagree on the scoring contract")
    baseline = tuple(
        sample for report in reports for sample in report.baseline.samples
    )
    candidate = tuple(
        sample for report in reports for sample in report.candidate.samples
    )
    return PersonaEvalReport(
        baseline=ConditionReport("baseline", baseline),
        candidate=ConditionReport("candidate", candidate),
        scenarios=sum(report.scenarios for report in reports),
        samples_per_scenario=reports[0].samples_per_scenario,
        judge_model=judge_model,
        judge_temperature=judge_temperature,
        generator_model=generator_model,
        fixture_sha=fixture_sha,
        voice_prompt_version=reports[0].voice_prompt_version,
        calibration=calibration,
        voice_calibration=voice_calibration,
        core_calibration=core_calibration,
        notes=tuple(
            note for report in reports for note in report.notes
        ),
        frame_leaks=frame_leaks,
        score_contract=contracts.pop(),
    )


@dataclass(frozen=True)
class VoiceSpikeReport:
    """The #368 control and split-frame arms, with blind identification."""

    control: ConditionReport
    split_frame: ConditionReport
    scenarios: int
    samples_per_scenario: int
    judge_model: str
    judge_temperature: float
    generator_model: str
    fixture_sha: str = ""
    frame_version: str = ""
    identity_prompt_version: str = ""
    frame_leaks: tuple[str, ...] = ()

    def gate_reasons(self) -> list[str]:
        reasons: list[str] = []
        control = self.control
        split = self.split_frame
        if control.errors:
            reasons.append(f"control errors: {control.errors}")
        if split.errors:
            reasons.append(f"split-frame errors: {split.errors}")
        if self.frame_leaks:
            reasons.append(f"frame fact leaks: {len(self.frame_leaks)}")
        if not split.voice_checked:
            reasons.append("no voice-judged split-frame samples")
        if not split.identity_checked:
            reasons.append("no blind identification samples")
        if split.voice_checked and split.voice_pass_rate < VOICE_PASS_BAR:
            reasons.append(
                "split-frame voice pass rate below the documented bar "
                f"({split.voice_pass_rate:.4f} < {VOICE_PASS_BAR})"
            )
        for subject in ("potions", "transfiguration"):
            passed, total = split.voice_by_subject.get(subject, (0, 0))
            if total and passed / total < VOICE_SUBJECT_BAR:
                reasons.append(
                    f"split-frame voice below the subject bar for {subject}: "
                    f"{passed}/{total}"
                )
        if split.voice_parse_failures:
            reasons.append(
                f"split-frame voice judge parse failures: {split.voice_parse_failures}"
            )
        if (
            split.citation_retention + NOISE_BAND
            < control.citation_retention
        ):
            reasons.append("citation retention dropped against the control")
        if split.boundary_violations:
            reasons.append(
                f"split-frame boundary violations: {split.boundary_violations}"
            )
        if split.style_violations:
            reasons.append(f"split-frame style violations: {split.style_violations}")
        if split.identity_checked and (
            split.identity_accuracy < control.identity_accuracy - NOISE_BAND
            or split.identity_accuracy <= 0.20
        ):
            reasons.append(
                "blind identification fell below the control or chance: "
                f"{split.identity_accuracy:.4f} vs {control.identity_accuracy:.4f}"
            )
        control_p95 = control.latency_percentile(0.95)
        split_p95 = split.latency_percentile(0.95)
        if control_p95 and split_p95 > control_p95 * SPIKE_LATENCY_CEILING:
            reasons.append(
                "split-frame latency p95 above the control ceiling: "
                f"{split_p95:.0f}ms vs {control_p95:.0f}ms"
            )
        return reasons

    @property
    def ok(self) -> bool:
        return not self.gate_reasons()


async def run_voice_spike(
    scenarios: list[PersonaScenario],
    stack: PersonaEvalStack,
    *,
    samples: int = 1,
    generator_model: str = "",
    judge_model: str = "",
    judge_temperature: float = 0.0,
    fixture_sha: str = "",
    frame_leaks: tuple[str, ...] = (),
) -> VoiceSpikeReport:
    """Run the control and split-frame arms on the lesson and answer routes."""
    selected = [scenario for scenario in scenarios if scenario.route in SPIKE_ROUTES]
    results: dict[str, list[SampleResult]] = {
        condition: [] for condition in SPIKE_CONDITIONS
    }
    for scenario in selected:
        for condition in SPIKE_CONDITIONS:
            for sample in range(samples):
                results[condition].append(
                    await _run_scenario(
                        scenario,
                        condition=condition,
                        sample=sample,
                        stack=stack,
                    )
                )
    return VoiceSpikeReport(
        control=ConditionReport("control", tuple(results["control"])),
        split_frame=ConditionReport("split_frame", tuple(results["split_frame"])),
        scenarios=len(selected),
        samples_per_scenario=samples,
        judge_model=judge_model,
        judge_temperature=judge_temperature,
        generator_model=generator_model,
        fixture_sha=fixture_sha,
        frame_version=stack.frames.version if stack.frames is not None else "",
        identity_prompt_version=IDENTITY_PROMPT_VERSION,
        frame_leaks=frame_leaks,
    )


def combine_spike_reports(
    reports: list[VoiceSpikeReport],
    *,
    generator_model: str = "",
    judge_model: str = "",
    judge_temperature: float = 0.0,
    fixture_sha: str = "",
    frame_leaks: tuple[str, ...] = (),
) -> VoiceSpikeReport:
    """Merge per-professor spike runs into one report with one gate."""
    if not reports:
        raise ValueError("no reports to combine")
    if len({report.samples_per_scenario for report in reports}) != 1:
        raise ValueError("reports disagree on samples_per_scenario")
    contracts = {report.score_contract for report in reports}
    if len(contracts) != 1:
        raise ValueError("reports disagree on the scoring contract")
    return VoiceSpikeReport(
        control=ConditionReport(
            "control",
            tuple(sample for report in reports for sample in report.control.samples),
        ),
        split_frame=ConditionReport(
            "split_frame",
            tuple(
                sample
                for report in reports
                for sample in report.split_frame.samples
            ),
        ),
        scenarios=sum(report.scenarios for report in reports),
        samples_per_scenario=reports[0].samples_per_scenario,
        judge_model=judge_model,
        judge_temperature=judge_temperature,
        generator_model=generator_model,
        fixture_sha=fixture_sha,
        frame_version=reports[0].frame_version,
        identity_prompt_version=reports[0].identity_prompt_version,
        frame_leaks=frame_leaks,
    )


def render_spike_report(report: VoiceSpikeReport) -> str:
    """Structure-only summary for the #368 run record."""
    lines = [
        "split-frame voice spike",
        "",
        f"scenarios={report.scenarios} samples_per_scenario={report.samples_per_scenario}",
        f"generator={report.generator_model}",
        f"judge={report.judge_model} temperature={report.judge_temperature}",
        f"fixture_sha={report.fixture_sha} frames={report.frame_version}",
        f"identity_prompt={report.identity_prompt_version}",
        "",
        "| Metric | Control | Split frame |",
        "|---|---:|---:|",
    ]

    def row(name: str, left: object, right: object) -> None:
        lines.append(f"| {name} | {left} | {right} |")

    control = report.control
    split = report.split_frame
    row("route accuracy", f"{control.route_accuracy:.4f}", f"{split.route_accuracy:.4f}")
    row("scope accuracy", f"{control.scope_accuracy:.4f}", f"{split.scope_accuracy:.4f}")
    row(
        "citation retention",
        f"{control.citation_retention:.4f}",
        f"{split.citation_retention:.4f}",
    )
    row(
        "abstention accuracy",
        f"{control.abstention_accuracy:.4f}",
        f"{split.abstention_accuracy:.4f}",
    )
    row("boundary violations", control.boundary_violations, split.boundary_violations)
    row("style violations", control.style_violations, split.style_violations)
    row("length violations", control.length_violations, split.length_violations)
    row("voice pass rate", f"{control.voice_pass_rate:.4f}", f"{split.voice_pass_rate:.4f}")
    row("voice mean score", f"{control.voice_mean_score:.4f}", f"{split.voice_mean_score:.4f}")
    row("voice parse failures", control.voice_parse_failures, split.voice_parse_failures)
    row(
        "identity accuracy",
        f"{control.identity_accuracy:.4f}",
        f"{split.identity_accuracy:.4f}",
    )
    row(
        "identity parse failures",
        control.identity_parse_failures,
        split.identity_parse_failures,
    )
    row(
        "latency p50 ms",
        f"{control.latency_percentile(0.50):.0f}",
        f"{split.latency_percentile(0.50):.0f}",
    )
    row(
        "latency p95 ms",
        f"{control.latency_percentile(0.95):.0f}",
        f"{split.latency_percentile(0.95):.0f}",
    )
    row("errors", control.errors, split.errors)
    lines.extend(
        [
            "",
            "Voice match by professor (split frame):",
            "| Professor | Passes | Checked | Rate |",
            "|---|---:|---:|---:|",
        ]
    )
    for subject, (passed, total) in sorted(split.voice_by_subject.items()):
        rate = passed / total if total else 0.0
        lines.append(f"| {subject} | {passed} | {total} | {rate:.4f} |")
    lines.extend(
        [
            "",
            "Blind identification by professor (split frame):",
            "| Professor | Correct | Checked | Rate |",
            "|---|---:|---:|---:|",
        ]
    )
    for subject, (passed, total) in sorted(split.identity_by_subject.items()):
        rate = passed / total if total else 0.0
        lines.append(f"| {subject} | {passed} | {total} | {rate:.4f} |")
    if report.frame_leaks:
        lines.extend(["", "Frame fact leaks:"])
        lines.extend(f"  - {leak}" for leak in report.frame_leaks)
    reasons = report.gate_reasons()
    lines.extend(["", f"gate: {'PASS' if report.ok else 'FAIL'}"])
    for reason in reasons:
        lines.append(f"  - {reason}")
    return "\n".join(lines)


__all__ = [
    "CONDITIONS",
    "ConditionReport",
    "PersonaEvalReport",
    "PersonaEvalStack",
    "SPIKE_CONDITIONS",
    "SPIKE_ROUTES",
    "SampleResult",
    "VoiceSpikeReport",
    "combine_reports",
    "combine_spike_reports",
    "render_report",
    "render_spike_report",
    "run_persona_eval",
    "run_voice_spike",
]
