"""Composition root: settings must reach the compiled graph."""

from types import SimpleNamespace

from app.api import runtime as runtime_module
from app.config import Settings


async def test_build_runtime_passes_the_retrieval_settings(monkeypatch, tmp_path):
    captured: dict[str, int] = {}

    async def fake_compose(*args, **kwargs):
        captured["subquery_quota"] = kwargs["subquery_quota"]
        return SimpleNamespace(
            retriever=object(), dims=1024, text_hash="hash", chunks_by_id={}
        )

    def fake_build_graph(retriever, llm, **kwargs):
        captured["max_retries"] = kwargs["max_retries"]
        return object()

    monkeypatch.setattr(runtime_module, "compose_retriever", fake_compose)
    monkeypatch.setattr(runtime_module, "make_embedder", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_reranker", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_llm", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "build_graph", fake_build_graph)

    built = await runtime_module.build_runtime(
        Settings(
            retry_budget=0,
            subquery_quota=2,
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path / "absent-subjects",
        )
    )

    assert captured["max_retries"] == 0
    assert captured["subquery_quota"] == 2
    assert built.agent is not None
    assert built.lore is None
    assert built.packs == ()


async def test_build_runtime_loads_published_pack_summaries(monkeypatch, tmp_path):
    from app.knowledge.packs import PackSummary

    summary = PackSummary(
        subject="dada",
        title="Defence Against the Dark Arts",
        tier="owl",
        version="1.0.0",
        status="published",
        built_at="2026-11-08T00:00:00Z",
        fingerprint="0123456789abcdef",
        topics=("dark-creatures",),
        concepts=21,
        materials=25,
    )

    async def fake_compose(*args, **kwargs):
        return SimpleNamespace(
            retriever=object(), dims=1024, text_hash="hash", chunks_by_id={}
        )

    monkeypatch.setattr(runtime_module, "compose_retriever", fake_compose)
    monkeypatch.setattr(runtime_module, "make_embedder", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_reranker", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_llm", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "build_graph", lambda *a, **k: object())
    monkeypatch.setattr(
        runtime_module,
        "load_pack_store",
        lambda *a, **k: SimpleNamespace(summaries=lambda: [summary]),
    )

    built = await runtime_module.build_runtime(
        Settings(
            retry_budget=0,
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path,
        )
    )
    assert built.packs == (summary,)


class _FakeStore:
    def summaries(self):
        return [SimpleNamespace(subject="dada", version="1.0.0")]

    def subjects(self):
        return ("dada",)

    def scope(self):
        return "dada:fp"


def _patch_runtime(monkeypatch):
    async def fake_compose(*args, **kwargs):
        return SimpleNamespace(
            retriever=object(), dims=1024, text_hash="hash", chunks_by_id={}
        )

    monkeypatch.setattr(runtime_module, "compose_retriever", fake_compose)
    monkeypatch.setattr(runtime_module, "make_embedder", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_reranker", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_llm", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "build_graph", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "load_pack_store", lambda *a, **k: _FakeStore())


async def test_build_runtime_builds_the_lesson_selector(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch)
    selector = SimpleNamespace(subjects=lambda: ("dada",))

    async def fake_build(store, embedder):
        return selector

    monkeypatch.setattr(
        runtime_module, "LessonSelector", SimpleNamespace(build=fake_build)
    )

    built = await runtime_module.build_runtime(
        Settings(
            lesson_mode=True,
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path,
        )
    )

    assert built.lesson is selector
    assert built.pack_store is not None


async def test_build_runtime_keeps_chat_up_when_lesson_embedding_fails(
    monkeypatch, tmp_path
):
    _patch_runtime(monkeypatch)

    async def fake_build(store, embedder):
        raise RuntimeError("embedder down")

    monkeypatch.setattr(
        runtime_module, "LessonSelector", SimpleNamespace(build=fake_build)
    )

    built = await runtime_module.build_runtime(
        Settings(
            lesson_mode=True,
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path,
        )
    )

    assert built.lesson is None
    assert built.pack_store is not None


async def test_build_runtime_isolates_a_corrupt_exam_bank(monkeypatch, tmp_path):
    _patch_runtime(monkeypatch)
    store_path = tmp_path / "exams.db"
    store_path.touch()
    judge = object()

    class _CorruptStore:
        def __init__(self, _path):
            pass

        def published_subjects(self):
            return ["charms", "dada", "potions"]

        def published_manifest(self, subject):
            if subject == "charms":
                raise ValueError("malformed manifest row")
            return SimpleNamespace(
                subject=subject, version="1.0.0", judge_model=f"{subject}/judge"
            )

        def bank(self, subject, _version):
            if subject == "potions":
                raise ValueError("malformed item row")
            return object()

        def close(self):
            pass

    monkeypatch.setattr(runtime_module, "ExamStore", _CorruptStore)
    monkeypatch.setattr(
        runtime_module, "judge_llm_from_bank", lambda *a, **k: judge
    )
    monkeypatch.setattr(runtime_module, "default_judge_cache", lambda **k: None)

    built = await runtime_module.build_runtime(
        Settings(
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path / "absent-subjects",
            exam_store_path=store_path,
        )
    )

    # Startup survives both a bad manifest and a bad item row; only the healthy
    # subject gets an adapter, and the store stays available for serving.
    assert built.exam_store is not None
    assert built.exam_judges == {"dada/judge": judge}


async def test_build_runtime_wires_the_grounding_verifier(monkeypatch, tmp_path):
    captured: dict[str, object] = {}

    async def fake_compose(*args, **kwargs):
        return SimpleNamespace(
            retriever=object(), dims=1024, text_hash="hash", chunks_by_id={}
        )

    def fake_build_graph(retriever, llm, **kwargs):
        captured.update(kwargs)
        return object()

    monkeypatch.setattr(runtime_module, "compose_retriever", fake_compose)
    monkeypatch.setattr(runtime_module, "make_embedder", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_reranker", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_llm", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "build_graph", fake_build_graph)

    built = await runtime_module.build_runtime(
        Settings(
            lesson_mode=True,
            grounding_verify=True,
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path / "absent-subjects",
        )
    )

    assert built.verifier is not None
    assert captured["verifier"] is not None


async def test_build_runtime_survives_a_failed_verifier_pin(monkeypatch, tmp_path):
    async def fake_compose(*args, **kwargs):
        return SimpleNamespace(
            retriever=object(), dims=1024, text_hash="hash", chunks_by_id={}
        )

    def flaky_llm(*args, **kwargs):
        if kwargs.get("model"):
            raise RuntimeError("bad judge pin")
        return object()

    monkeypatch.setattr(runtime_module, "compose_retriever", fake_compose)
    monkeypatch.setattr(runtime_module, "make_embedder", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_reranker", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_llm", flaky_llm)
    monkeypatch.setattr(runtime_module, "build_graph", lambda *a, **k: object())

    built = await runtime_module.build_runtime(
        Settings(
            lesson_mode=True,
            grounding_verify=True,
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path / "absent-subjects",
        )
    )

    assert built.verifier is None
    assert built.agent is not None


async def test_memory_graph_skips_the_verifier_but_the_stateless_graph_keeps_it(
    monkeypatch, tmp_path
):
    calls: list[dict[str, object]] = []

    async def fake_compose(*args, **kwargs):
        return SimpleNamespace(
            retriever=object(), dims=1024, text_hash="hash", chunks_by_id={}
        )

    def fake_build_graph(retriever, llm, **kwargs):
        calls.append(kwargs)
        return object()

    monkeypatch.setattr(runtime_module, "compose_retriever", fake_compose)
    monkeypatch.setattr(runtime_module, "make_embedder", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_reranker", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_llm", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "build_graph", fake_build_graph)

    await runtime_module.build_runtime(
        Settings(
            lesson_mode=True,
            grounding_verify=True,
            memory_enabled=True,
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path / "absent-subjects",
        )
    )

    assert len(calls) == 2
    assert calls[0]["verifier"] is None
    assert calls[0]["checkpointer"] is not None
    assert calls[1]["verifier"] is not None
    assert calls[1]["checkpointer"] is None


async def test_bad_claim_judge_pair_disables_verification(monkeypatch, tmp_path):
    async def fake_compose(*args, **kwargs):
        return SimpleNamespace(
            retriever=object(), dims=1024, text_hash="hash", chunks_by_id={}
        )

    monkeypatch.setattr(runtime_module, "compose_retriever", fake_compose)
    monkeypatch.setattr(runtime_module, "make_embedder", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_reranker", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "make_llm", lambda *a, **k: object())
    monkeypatch.setattr(runtime_module, "build_graph", lambda *a, **k: object())

    built = await runtime_module.build_runtime(
        Settings(
            lesson_mode=True,
            grounding_verify=True,
            grounding_verify_provider="bedrock",
            lore_path=tmp_path / "absent-lore",
            subjects_path=tmp_path / "absent-subjects",
        )
    )

    assert built.verifier is None
    assert built.agent is not None
