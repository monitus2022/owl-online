"""Explicit-mode fixture and deterministic gate (#353), no network."""

from __future__ import annotations

import hashlib
from pathlib import Path

from eval.routing.fixtures import (
    EXPLICIT_REQUESTED_MODES,
    load_explicit_items,
    validate_explicit_fixture,
)
from scripts.measure_explicit_modes import measure

FIXTURE = Path(__file__).parent / "fixtures" / "explicit.jsonl"
FIXTURE_SHA256 = "34abb6fd789759dd5a538229bb5178364c13496d87275387d8457f196a945261"


def test_explicit_fixture_hash_is_frozen():
    digest = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    assert digest == FIXTURE_SHA256


def test_explicit_fixture_loads_and_validates():
    items = load_explicit_items(FIXTURE)
    validate_explicit_fixture(items)
    assert len(items) == 23
    assert {item.requested_mode for item in items} == set(EXPLICIT_REQUESTED_MODES)


def test_explicit_mode_gate_passes():
    items = load_explicit_items(FIXTURE)
    failures, _ = measure(items)
    assert failures == []
