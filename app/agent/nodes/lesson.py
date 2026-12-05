"""Lesson node: the pack-grounded teaching path, with token streaming."""

from collections.abc import Mapping
from dataclasses import replace

from langgraph.config import get_stream_writer

from app.agent.persona import Persona, resolve_card
from app.agent.state import AgentState
from app.knowledge.lesson import LessonSelector
from app.pipeline.generate.frames import (
    frame_choice,
    frames,
    lesson_parts,
)
from app.pipeline.generate.lesson import ask_lesson
from app.pipeline.generate.verify import ClaimVerifier
from app.providers.contracts import Llm, Retriever


async def lesson_node(
    state: AgentState,
    *,
    selector: LessonSelector,
    retriever: Retriever,
    llm: Llm,
    subject: str,
    top_k: int,
    min_score: float | None = None,
    max_retries: int = 1,
    persona: Persona | None = None,
    personas: Mapping[str, Persona] | None = None,
    default_subject: str | None = None,
    fallback: bool = True,
    verifier: ClaimVerifier | None = None,
) -> dict[str, object]:
    writer = get_stream_writer()

    def emit(token: str) -> None:
        writer({"type": "token", "text": token})

    def reset() -> None:
        writer({"type": "reset", "reason": "retry"})

    active_subject = state.get("subject") or default_subject or subject
    active = resolve_card(
        active_subject,
        enabled=state.get("persona_enabled", True),
        persona=persona,
        personas=personas,
        default_subject=default_subject or active_subject,
    )
    question = state.get("standalone_question") or state["question"]
    bank = frames()
    frame = (
        lesson_parts(bank, subject=active_subject, question=question)
        if active is not None
        else None
    )
    frame_lines = (
        bank.pick(active_subject, frame_choice(question))
        if active is not None
        else None
    )
    # A validated lesson must not expose an unverified draft, so the claim pass
    # runs before any token reaches the client (#375). Answer, practice and
    # feedback keep their streaming paths.
    result = await ask_lesson(
        question,
        selector=selector,
        subject=active_subject,
        llm=llm,
        retriever=retriever,
        fallback=fallback,
        top_k=top_k,
        min_score=min_score,
        on_token=None if verifier is not None else emit,
        on_reset=None if verifier is not None else reset,
        max_retries=max_retries,
        persona=active,
        frame=frame,
        frame_lines=frame_lines,
        verifier=verifier,
        student_name=state.get("student_name"),
        prompt_question=state["question"],
        conversation_context=state.get("conversation_context"),
    )
    if result.abstained and active is not None:
        # Keep the abstention contract; only the user-facing line changes.
        abstain_line = active.abstain_response()
        result = replace(
            result, answer=abstain_line, context_answer=abstain_line
        )
    if verifier is not None and result.answer.strip():
        # The whole validated answer, including an abstention, is sent as one
        # token after the check.
        emit(result.answer)
    return {
        "chunks": result.chunks,
        "answer": result.answer,
        "citations": result.citations,
        "material_citations": result.material_citations,
        "typed_citations": result.typed_citations,
        "verify_status": result.verify_status,
        "verify_factual": result.verify_factual,
        "verify_supported": result.verify_supported,
        "verify_dropped": result.verify_dropped,
        "context_answer": result.context_answer or result.answer,
        "scope": result.scope,
        "abstained": result.abstained,
        "mode": "abstain" if result.abstained else "lesson",
        "attempts": result.attempts,
        "model_calls": result.model_calls,
        "abstain_reason": result.abstain_reason,
        "retry_reason": result.retry_reason,
        "prompt_chars": result.prompt_chars,
        "prompt_sha256": result.prompt_sha256,
        "prompt_length": result.prompt_length,
        "selected_material_ids": result.selected_material_ids,
        "selection_scores": result.selection_scores,
        "uncovered_terms": result.uncovered_terms,
    }
