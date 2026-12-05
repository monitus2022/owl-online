"""Answer node: the existing grounded ask() path, with token streaming."""

from collections.abc import Mapping
from dataclasses import replace

from langgraph.config import get_stream_writer

from app.agent.persona import Persona, resolve_card
from app.agent.state import AgentState
from app.knowledge import LoreStore
from app.pipeline.generate import DEFAULT_MAX_RETRIES, ask
from app.pipeline.generate.frames import answer_parts, frames
from app.providers.contracts import Llm, Retriever


async def answer_node(
    state: AgentState,
    *,
    retriever: Retriever,
    llm: Llm,
    top_k: int,
    min_score: float | None = None,
    max_retries: int = DEFAULT_MAX_RETRIES,
    multi_book: bool = False,
    persona: Persona | None = None,
    personas: Mapping[str, Persona] | None = None,
    default_subject: str | None = None,
    lore: LoreStore | None = None,
    lore_subject: str = "dada",
) -> dict[str, object]:
    writer = get_stream_writer()

    def emit(token: str) -> None:
        writer({"type": "token", "text": token})

    def reset() -> None:
        writer({"type": "reset", "reason": "retry"})

    subject = state.get("subject") or default_subject or lore_subject
    active = resolve_card(
        subject,
        enabled=state.get("persona_enabled", True),
        persona=persona,
        personas=personas,
        default_subject=subject,
    )
    question = state.get("standalone_question") or state["question"]
    persona_prefix: str | None = None
    persona_suffix: str | None = None
    if active is not None:
        persona_prefix, persona_suffix = answer_parts(
            frames(),
            subject=subject,
            persona=active,
            question=question,
        )
    result = await ask(
        question,
        retriever=retriever,
        llm=llm,
        top_k=state.get("top_k", top_k),
        min_score=min_score,
        on_token=emit,
        on_reset=reset,
        max_retries=max_retries,
        multi_book=multi_book,
        persona_prefix=persona_prefix,
        persona_suffix=persona_suffix,
        student_name=state.get("student_name"),
        lore=lore,
        subject=subject,
        prompt_question=state["question"],
        conversation_context=state.get("conversation_context"),
    )
    if result.abstained and active is not None:
        # Keep the abstention contract; only the user-facing line changes.
        result = replace(result, answer=active.abstain_response())
    return {
        "chunks": result.chunks,
        "answer": result.answer,
        "citations": result.citations,
        "lore_citations": result.lore_citations,
        "typed_citations": result.typed_citations,
        "lore_chars": result.lore_chars,
        "abstained": result.abstained,
        "attempts": result.attempts,
        "model_calls": result.model_calls,
        "prompt_chars": result.prompt_chars,
        "prompt_sha256": result.prompt_sha256,
        "prompt_length": result.prompt_length,
        "multi_book": result.multi_book,
        "abstain_reason": result.abstain_reason,
        "retry_reason": result.retry_reason,
    }
