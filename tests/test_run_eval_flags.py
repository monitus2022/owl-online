"""The RAG forwarding in scripts/run_eval.py (#375)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location(
        "run_eval_script", REPO / "scripts" / "run_eval.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_rag_forwards_the_off_switch_and_the_floor(monkeypatch):
    from eval.rag import cli as rag_cli

    captured: dict[str, list[str]] = {}

    def fake_main(args):
        captured["args"] = args
        return 0

    monkeypatch.setattr(rag_cli, "main", fake_main)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_eval.py",
            "--rag",
            "--no-grounding-verify",
            "--min-support",
            "0.4",
        ],
    )

    assert _script().main() == 0
    assert captured["args"] == [
        "--sample",
        "30",
        "--no-grounding-verify",
        "--min-support",
        "0.4",
    ]


def test_the_off_switch_is_rejected_without_rag(monkeypatch):
    import pytest

    monkeypatch.setattr(sys, "argv", ["run_eval.py", "--no-grounding-verify"])
    with pytest.raises(SystemExit):
        _script().main()
