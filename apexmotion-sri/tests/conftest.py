"""Shared pytest fixtures for ApexMotion SRI tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from apexsri.config.settings import PROJECT_ROOT
from apexsri.graph.store import GraphStore


@pytest.fixture(autouse=True)
def _disable_langsmith_for_tests(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ensure offline unit tests do not emit remote LangSmith calls."""
    if os.getenv("RUN_LIVE_EURI_TESTS") == "1":
        return
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    os.environ["LANGCHAIN_TRACING_V2"] = "false"


@pytest.fixture()
def temp_db_path(tmp_path: Path) -> Path:
    """Return an isolated SQLite DB path for each test."""
    return tmp_path / "test_sri.db"


@pytest.fixture()
def seeded_graph_store(temp_db_path: Path) -> GraphStore:
    """Create and seed an isolated GraphStore backed by temporary SQLite."""
    store = GraphStore(
        db_path=temp_db_path,
        seed_path=PROJECT_ROOT / "data" / "seed_sr_2026_091.json",
    )
    store.ensure_seeded(reset=True)
    return store
