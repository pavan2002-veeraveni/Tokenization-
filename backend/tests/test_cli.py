"""Tests for the first-class CLI (app.cli) across all subcommands, artifacts, persistence, and errors."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app import cli
from app.core.config import get_settings
from app.db.session import reset_engine


@pytest.fixture()
def isolated_cli_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "cli_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    reset_engine()
    yield db_file
    reset_engine()
    get_settings.cache_clear()


def test_cli_all_subcommands_end_to_end(
    isolated_cli_db: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    t1_trace = tmp_path / "t1.json"
    assert cli.main([
        "token-count",
        "--text", "CLI test English తెలుగు हिंदी 🚀",
        "--encoding", "o200k_base",
        "--compare-all",
        "--persist",
        "--trace-out", str(t1_trace),
    ]) == 0
    out1 = json.loads(capsys.readouterr().out)
    assert out1["token_count"] > 0
    assert t1_trace.exists()
    assert json.loads(t1_trace.read_text(encoding="utf-8"))["run_id"] is not None

    t2_trace = tmp_path / "t2.json"
    assert cli.main([
        "cost-estimate",
        "--model", "gpt-4o-mini",
        "--input-tokens", "10000",
        "--output-tokens", "2500",
        "--trace-out", str(t2_trace),
    ]) == 0
    out2 = json.loads(capsys.readouterr().out)
    assert out2["is_estimate"] is True
    assert t2_trace.exists()

    assert cli.main([
        "safe-truncate",
        "--text", "Truncate safely across token boundaries 🚀 नमस्ते",
        "--max-tokens", "6",
        "--encoding", "o200k_base",
    ]) == 0
    out3 = json.loads(capsys.readouterr().out)
    assert out3["within_budget"] is True

    assert cli.main([
        "chunk-text",
        "--text", "chunk " * 80,
        "--chunk-size", "32",
        "--overlap", "8",
    ]) == 0
    out4 = json.loads(capsys.readouterr().out)
    assert out4["all_within_cap"] is True

    svg_out = tmp_path / "div.svg"
    assert cli.main([
        "divergence-report",
        "--encoding", "o200k_base",
        "--compare-all",
        "--chart-out", str(svg_out),
        "--ascii-chart",
    ]) == 0
    captured = capsys.readouterr()
    out5 = json.loads(captured.out)
    assert len(out5["measurements"]) == 3
    assert svg_out.exists() and "<svg" in svg_out.read_text(encoding="utf-8")
    assert "Divergence Chart" in captured.err

    assert cli.main([
        "agent-loop",
        "--encoding", "o200k_base",
        "--step-budget", "32",
        "--total-usd-budget", "0.00005",
        "--max-steps", "5",
    ]) == 0
    out6 = json.loads(capsys.readouterr().out)
    assert out6["is_stretch_task"] is True
    assert "halt_budget_exceeded" in out6["actions_taken"]

    assert cli.main(["purge-runs", "--older-than-days", "0"]) == 0
    purged = json.loads(capsys.readouterr().out)
    assert purged["deleted_runs"] == 1


def test_cli_returns_nonzero_on_assessment_error(
    isolated_cli_db: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = cli.main(["cost-estimate", "--model", "nonexistent", "--input-tokens", "1", "--output-tokens", "1"])
    assert rc == 2
    err = json.loads(capsys.readouterr().err)
    assert err["error"]["code"] == "unknown_model"
    assert err["error"]["retryable"] is False
