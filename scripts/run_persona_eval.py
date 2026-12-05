"""Run the persona-conformance eval (#176) and the voice-match suite (#342).

The command needs the host corpus, the published packs and model keys because
the pack prose and corpus are not in git. The default mode compares the pre-#176
lesson prompt with the hierarchy-first prompt on the same fixture. `--voice`
runs the per-professor voice fixture across answer, lesson, practice and the
policy/abstain controls, and reports each professor separately.

Run:
    uv run python scripts/run_persona_eval.py
    uv run python scripts/run_persona_eval.py --no-calibration
    uv run python scripts/run_persona_eval.py --voice --samples 1
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import hashlib
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from app.agent.persona import PERSONA, PERSONAS  # noqa: E402
from app.api.runtime import Runtime, build_runtime  # noqa: E402
from app.config import Settings  # noqa: E402
from app.pipeline.generate import DEFAULT_TOP_K  # noqa: E402
from app.pipeline.index.builder import load_chunks  # noqa: E402
from app.providers.factory import make_llm  # noqa: E402
from eval.harness import JUDGE_MODEL, CachedLlm  # noqa: E402
from eval.persona import (  # noqa: E402
    FRAMES_PATH,
    PersonaEvalReport,
    PersonaEvalStack,
    VoiceSpikeReport,
    combine_reports,
    combine_spike_reports,
    frame_fact_leaks,
    load_calibration,
    load_frames,
    load_persona_scenarios,
    load_voice_calibration,
    render_report,
    render_spike_report,
    run_calibration,
    run_core_calibration,
    run_persona_eval,
    run_voice_calibration,
    run_voice_spike,
)
from eval.results import timestamp_run_id  # noqa: E402


def _fixture_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def _stack(
    *,
    runtime: Runtime,
    settings: Settings,
    generator: object,
    judge: object,
    chunks_by_id: dict[str, object],
    subject: str,
    persona: object,
    cache_dir: Path,
    variant: str,
    frames: object | None = None,
) -> PersonaEvalStack:
    pack = runtime.pack_store.get(subject) if runtime.pack_store else None
    if pack is None:
        raise ValueError(f"no published pack for {subject}")
    return PersonaEvalStack(
        persona=persona,
        selector=runtime.lesson,
        retriever=runtime.retriever,
        llm_for_sample=lambda sample: CachedLlm(
            generator,
            generator.name,
            cache_dir,
            variant=f"{variant}-sample={sample}",
        ),
        judge=judge,
        pack=pack,
        chunks_by_id=chunks_by_id,
        subject=subject,
        personas=PERSONAS,
        top_k=DEFAULT_TOP_K,
        lore=runtime.lore,
        lesson_top_k=settings.lesson_top_k,
        lesson_min_score=settings.lesson_min_score,
        lesson_fallback=settings.lesson_fallback,
        max_retries=settings.retry_budget,
        frames=frames,
    )


async def _conformance_report(
    args: argparse.Namespace,
    settings: Settings,
    runtime: Runtime,
    generator: object,
    judge: object,
    chunks_by_id: dict[str, object],
    cache_dir: Path,
) -> PersonaEvalReport | None:
    if settings.lore_subject not in runtime.lesson.subjects():
        print(
            f"lesson selector skipped {settings.lore_subject}; refusing to "
            "run the conformance eval against the corpus fallback"
        )
        return None
    scenarios = load_persona_scenarios(args.fixture)
    calibration = None
    if not args.no_calibration:
        calibration = await run_calibration(
            load_calibration(args.calibration), judge, persona=PERSONA
        )
    stack = _stack(
        runtime=runtime,
        settings=settings,
        generator=generator,
        judge=judge,
        chunks_by_id=chunks_by_id,
        subject=settings.lore_subject,
        persona=PERSONA,
        cache_dir=cache_dir,
        variant="persona-eval",
        frames=load_frames(),
    )
    return await run_persona_eval(
        scenarios,
        stack,
        samples=args.samples,
        generator_model=generator.name,
        judge_model=JUDGE_MODEL,
        judge_temperature=0.0,
        fixture_sha=_fixture_sha(args.fixture),
        calibration=calibration,
    )


async def _voice_report(
    args: argparse.Namespace,
    settings: Settings,
    runtime: Runtime,
    generator: object,
    judge: object,
    chunks_by_id: dict[str, object],
    cache_dir: Path,
) -> PersonaEvalReport | None:
    scenarios = load_persona_scenarios(args.voice_fixture)
    groups: dict[str, list[object]] = {}
    for scenario in scenarios:
        groups.setdefault(scenario.subject, []).append(scenario)
    missing = sorted(set(groups) - set(runtime.lesson.subjects()))
    if missing:
        print(f"voice subjects missing from the selector: {', '.join(missing)}")
        return None
    packs = {
        subject: runtime.pack_store.get(subject)
        for subject in groups
        if runtime.pack_store is not None
    }
    frame_leaks = tuple(
        frame_fact_leaks(load_frames(), packs=packs, personas=PERSONAS)
    )
    voice_calibration = None
    core_calibration = None
    if not args.no_calibration:
        voice_calibration = await run_voice_calibration(
            load_voice_calibration(args.voice_calibration),
            judge,
            personas=PERSONAS,
        )
        # The shipped calibration fixture is DADA; a custom file would need
        # its subject passed here too.
        core_calibration = await run_core_calibration(
            load_calibration(args.calibration),
            judge,
            persona=PERSONAS["dada"],
            bank=load_frames(),
            subject="dada",
        )
    reports = []
    for subject, group in sorted(groups.items()):
        stack = _stack(
            runtime=runtime,
            settings=settings,
            generator=generator,
            judge=judge,
            chunks_by_id=chunks_by_id,
            subject=subject,
            persona=PERSONAS[subject],
            cache_dir=cache_dir,
            variant=f"persona-voice-{subject}",
            frames=load_frames(),
        )
        reports.append(
            await run_persona_eval(
                group,
                stack,
                samples=args.samples,
                generator_model=generator.name,
                judge_model=JUDGE_MODEL,
                judge_temperature=0.0,
                fixture_sha=_fixture_sha(args.voice_fixture),
            )
        )
    return combine_reports(
        reports,
        generator_model=generator.name,
        judge_model=JUDGE_MODEL,
        judge_temperature=0.0,
        fixture_sha=_fixture_sha(args.voice_fixture),
        voice_calibration=voice_calibration,
        core_calibration=core_calibration,
        frame_leaks=frame_leaks,
    )


async def _spike_report(
    args: argparse.Namespace,
    settings: Settings,
    runtime: Runtime,
    generator: object,
    judge: object,
    chunks_by_id: dict[str, object],
    cache_dir: Path,
) -> VoiceSpikeReport | None:
    scenarios = load_persona_scenarios(args.voice_fixture)
    groups: dict[str, list[object]] = {}
    for scenario in scenarios:
        groups.setdefault(scenario.subject, []).append(scenario)
    missing = sorted(set(groups) - set(runtime.lesson.subjects()))
    if missing:
        print(f"spike subjects missing from the selector: {', '.join(missing)}")
        return None
    frames = load_frames(args.frames)
    packs = {
        subject: runtime.pack_store.get(subject)
        for subject in groups
        if runtime.pack_store is not None
    }
    leaks = tuple(
        frame_fact_leaks(frames, packs=packs, personas=PERSONAS)
    )
    reports = []
    for subject, group in sorted(groups.items()):
        stack = _stack(
            runtime=runtime,
            settings=settings,
            generator=generator,
            judge=judge,
            chunks_by_id=chunks_by_id,
            subject=subject,
            persona=PERSONAS[subject],
            cache_dir=cache_dir,
            variant=f"persona-spike-{subject}",
            frames=frames,
        )
        reports.append(
            await run_voice_spike(
                group,
                stack,
                samples=args.samples,
                generator_model=generator.name,
                judge_model=JUDGE_MODEL,
                judge_temperature=0.0,
                fixture_sha=_fixture_sha(args.voice_fixture),
                frame_leaks=leaks,
            )
        )
    return combine_spike_reports(
        reports,
        generator_model=generator.name,
        judge_model=JUDGE_MODEL,
        judge_temperature=0.0,
        fixture_sha=_fixture_sha(args.voice_fixture),
        frame_leaks=leaks,
    )


async def _run(args: argparse.Namespace) -> int:
    settings = Settings(persona=True, lesson_mode=True, lesson_fallback=True)
    runtime = await build_runtime(settings)
    generator = None
    judge_llm = None
    try:
        if runtime.lesson is None or runtime.pack_store is None:
            print("lesson selector is not available; is the DADA pack published?")
            return 2
        chunks = load_chunks(settings.chunks_path)
        chunks_by_id = {chunk.id: chunk for chunk in chunks}
        generator = make_llm(settings.provider, temperature=args.temperature)
        judge_llm = make_llm("openrouter", model=JUDGE_MODEL, temperature=0.0)
        cache_dir = args.cache_dir or settings.chunks_path.parent / "persona_eval_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        judge = CachedLlm(
            judge_llm,
            JUDGE_MODEL,
            cache_dir,
            variant="persona-judge-temperature=0",
        )
        if args.voice_spike:
            report = await _spike_report(
                args,
                settings,
                runtime,
                generator,
                judge,
                chunks_by_id,
                cache_dir,
            )
        elif args.voice:
            report = await _voice_report(
                args,
                settings,
                runtime,
                generator,
                judge,
                chunks_by_id,
                cache_dir,
            )
        else:
            report = await _conformance_report(
                args,
                settings,
                runtime,
                generator,
                judge,
                chunks_by_id,
                cache_dir,
            )
        if report is None:
            return 2
        run_id = timestamp_run_id()
        mode = (
            "voice-spike"
            if args.voice_spike
            else "voice"
            if args.voice
            else "conformance"
        )
        print(f"run_id: {run_id}")
        print(f"mode: {mode}")
        print(render_spike_report(report) if args.voice_spike else render_report(report))
        out = args.json or REPO / "eval" / "results" / f"persona-{run_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "run_id": run_id,
            "mode": mode,
            "report": dataclasses.asdict(report),
        }
        out.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"wrote {out}")
        return 0 if report.ok else 1
    finally:
        await runtime.aclose()
        for client in (generator, judge_llm):
            close = getattr(client, "aclose", None)
            if close is not None:
                await close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture",
        type=Path,
        default=REPO / "eval" / "persona" / "fixtures" / "conformance.jsonl",
    )
    parser.add_argument(
        "--voice-fixture",
        type=Path,
        default=REPO / "eval" / "persona" / "fixtures" / "voice.jsonl",
    )
    parser.add_argument(
        "--calibration",
        type=Path,
        default=REPO / "eval" / "persona" / "fixtures" / "calibration.jsonl",
    )
    parser.add_argument(
        "--voice-calibration",
        type=Path,
        default=REPO / "eval" / "persona" / "fixtures" / "voice_calibration.jsonl",
    )
    parser.add_argument(
        "--voice",
        action="store_true",
        help="run the per-professor voice-match suite instead of conformance",
    )
    parser.add_argument(
        "--voice-spike",
        action="store_true",
        help="run the #368 control and split-frame arms on lesson and answer",
    )
    parser.add_argument(
        "--frames",
        type=Path,
        default=FRAMES_PATH,
        help="reviewed split-frame bank for --voice-spike",
    )
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--no-calibration", action="store_true")
    parser.add_argument("--json", type=Path, default=None)
    args = parser.parse_args()
    if args.samples < 1:
        parser.error("--samples must be at least 1")
    if args.voice and args.voice_spike:
        parser.error("choose either --voice or --voice-spike")
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())
