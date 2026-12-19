"""Smoke test verifying the Streamlit UI renders SR-2026-091 without exceptions."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from apexsri.config.settings import PROJECT_ROOT, get_settings


def test_streamlit_dashboard_renders_cleanly(monkeypatch: object, tmp_path: Path) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("SRI_DB_PATH", str(tmp_path / "ui_sri.db"))
    monkeypatch.setenv("AGENT_CHECKPOINT_DB_PATH", str(tmp_path / "ui_ckpt.db"))
    monkeypatch.setenv("API_BASE_URL", "http://127.0.0.1:59999")

    app_path = PROJECT_ROOT / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=15)
    at.run()
    get_settings.cache_clear()

    assert not at.exception
    assert len(at.title) == 1
    assert "SR-2026-091" in at.title[0].value
    assert len(at.metric) == 4
