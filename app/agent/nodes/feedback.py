"""Feedback node: formative feedback on a chat answer.

This is not an official exam score. Formal attempts are graded deterministically
against stored mark schemes in the exam bank.
"""

import logging
from collections.abc import Mapping

from langgraph.config import get_stream_writer

from app.agent.nodes.common import (
    coach_system,
    evidence_prompt,
    retrieve_evidence,
    stream_with_fallback,
)
from app.agent.persona import Persona, resolve_card
from app.agent.state import AgentState
from app.pipeline.generate import (
    ABSTAIN_MESSAGE,
    CONVERSATION_NOTE,
    ground_answer,
    leaks_instructions,
)
from app.pipeline.generate.addressing import student_note
from app.providers.contracts import Llm, Retriever

logger = logging.getLogger(__name__)

MISSING_ANSWER = "I need the answer you want feedback on."

SYSTEM = (
    "Give formative feedback on the "
    "student's answer using only the excerpts. Say what is right, what is "
    "missing, and give a provisional mark out of 10. Keep the whole reply "
    "under 180 words. This is not an official exam score. Cite the id of every "
    "excerpt you rely on in square brackets, exactly as given. If the excerpts "
    "cannot support a judgement, reply exactly: "
    f"{ABSTAIN_MESSAGE}"
)


async def feedback_node(
    state: AgentState,
    *,
    retriever: Retriever,
    llm: Llm,
    top_k: int,
    min_score: float | None = None,
    fallback_llm: Llm | None = None,
    default_subject: str | None = None,
    persona: Persona | None = None,
    personas: Mapping[str, Persona] | None = None,
) -> dict[str, object]:
    student = (state.get("student_answer") or "").strip()
    if not student:
        return {
            "chunks": [],
            "answer": MISSING_ANSWER,
            "citations": [],
            "typed_citations": [],
            "abstained": False,
            "needs_input": True,
        }
    question = state.get("standalone_question") or state["question"]
    subject = str(state.get("subject") or default_subject or "")
    active = resolve_card(
        subject,
        enabled=state.get("persona_enabled", True),
        persona=persona,
        personas=personas,
        default_subject=default_subject or subject,
    )
    chunks = await retrieve_evidence(
        f"{question}\n\n{student}",
        retriever,
        state.get("top_k", top_k),
        min_score,
        strategy_question=question,
    )
    if not chunks:
        return {
            "chunks": [],
            "answer": ABSTAIN_MESSAGE,
            "citations": [],
            "typed_citations": [],
            "abstained": True,
        }
    prompt = evidence_prompt(
        state["question"],
        chunks,
        extra=f"Student answer:\n{student}",
        context=state.get("conversation_context", ""),
    )
    system = coach_system(SYSTEM, active)
    note = student_note(state.get("student_name"))
    if note:
        system = f"{system}\n\n{note}"
    if state.get("conversation_context"):
        system = f"{system}\n\n{CONVERSATION_NOTE}"
    text, model_used, attempts = await stream_with_fallback(
        llm,
        fallback_llm,
        system,
        prompt,
        get_stream_writer(),
        intent="feedback",
    )
    result = ground_answer(text, chunks)
    if result.abstained and leaks_instructions(text):
        logger.warning(
            "abstain (leak): draft repeated system instructions (intent=feedback)"
        )
    return {
        "chunks": chunks,
        "answer": result.answer,
        "citations": result.citations,
        "typed_citations": result.typed_citations,
        "abstained": result.abstained,
        "llm_model": model_used,
        "attempts": attempts,
    }
