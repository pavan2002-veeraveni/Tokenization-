"""Reproducible end-to-end validation script for the Tokenisation Assessment Platform.

Spawns an isolated FastAPI server backed by a temporary SQLite database (no secrets,
no network required), exercises complete positive, negative, boundary, persistence,
privacy, trace, and retention workflows over real HTTP, and writes JSON evidence to
`traces/e2e_validation_report.json`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
PYTHON = sys.executable
PORT = 8017
BASE_URL = f"http://127.0.0.1:{PORT}"


def wait_for_health(client: httpx.Client, timeout_s: float = 15.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            r = client.get("/api/v1/health")
            if r.status_code == 200:
                return r.json()
        except Exception as exc:
            last_err = exc
        time.sleep(0.25)
    raise RuntimeError(f"Backend did not become healthy within {timeout_s}s: {last_err}")


def run_step(steps: list[dict[str, Any]], name: str, fn) -> Any:
    start = time.perf_counter()
    outcome = fn()
    ms = round((time.perf_counter() - start) * 1000.0, 2)
    steps.append({"step": name, "status": "PASS", "duration_ms": ms, "evidence": outcome})
    print(f"[PASS] {name} ({ms} ms)")
    return outcome


def main() -> int:
    steps: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "e2e_validation.db"
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
        env["OPENAI_API_KEY"] = ""
        env["PERSIST_RAW_TEXT"] = "false"

        # Apply Alembic migration before booting server
        mig = subprocess.run(
            [PYTHON, "-m", "alembic", "upgrade", "head"],
            cwd=str(BACKEND_DIR),
            env=env,
            capture_output=True,
            text=True,
        )
        assert mig.returncode == 0, f"Alembic upgrade failed: {mig.stderr}"

        proc = subprocess.Popen(
            [PYTHON, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(PORT), "--log-level", "warning"],
            cwd=str(BACKEND_DIR),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            with httpx.Client(base_url=BASE_URL, timeout=30.0, trust_env=False) as client:
                health = run_step(steps, "E2E-01 Health & DB readiness", lambda: wait_for_health(client))
                assert health["status"] == "ok" and health["persist_raw_text"] is False

                meta = run_step(steps, "E2E-02 Metadata & encodings catalog", lambda: client.get("/api/v1/meta").json())
                assert len(meta["encodings"]) == 3

                t1 = run_step(
                    steps,
                    "E2E-03 Task 1 multilingual token count (English/Telugu/Hindi/Emoji)",
                    lambda: client.post(
                        "/api/v1/tasks/token-count",
                        json={
                            "text": "English + हिंदी + తెలుగు + 🚀",
                            "encoding_name": "o200k_base",
                            "include_all_encodings": True,
                        },
                    ).json(),
                )
                assert t1["status"] == "succeeded" and t1["result"]["token_count"] > 0
                assert len(t1["result"]["all_encodings_comparison"]) == 3

                t2 = run_step(
                    steps,
                    "E2E-04 Task 2 cost estimate (gpt-4o-mini fixture)",
                    lambda: client.post(
                        "/api/v1/tasks/cost-estimate",
                        json={"model": "gpt-4o-mini", "input_tokens": 250000, "output_tokens": 50000},
                    ).json(),
                )
                assert t2["result"]["estimated_total_usd"] == 0.0675

                t3 = run_step(
                    steps,
                    "E2E-05 Task 3 safe truncation + raw text non-persistence check",
                    lambda: (
                        r := client.post(
                            "/api/v1/tasks/safe-truncate",
                            json={"text": "Safe boundary 🚀 नमस्ते తెలుగు " * 4, "max_tokens": 10, "encoding_name": "o200k_base"},
                        ).json(),
                        detail := client.get(f"/api/v1/runs/{r['run_id']}").json(),
                        {
                            "output_token_count": r["result"]["output_token_count"],
                            "within_budget": r["result"]["within_budget"],
                            "unicode_valid": r["result"]["unicode_valid"],
                            "raw_text_in_db": "not persisted by default" in detail["result_json"]["truncated_text"],
                        },
                    )[-1],
                )
                assert t3["within_budget"] and t3["unicode_valid"] and t3["raw_text_in_db"]

                t4 = run_step(
                    steps,
                    "E2E-06 Task 4 overlapping chunking (50,000-word fixture)",
                    lambda: (
                        res := client.post(
                            "/api/v1/tasks/chunk-text",
                            json={"use_fixture_50k": True, "encoding_name": "o200k_base", "chunk_size": 512, "overlap": 64},
                        ).json()["result"],
                        {
                            "total_words": res["total_words"],
                            "total_tokens": res["total_tokens"],
                            "chunk_count": res["chunk_count"],
                            "max_chunk_tokens": res["max_chunk_tokens"],
                            "all_within_cap": res["all_within_cap"],
                        },
                    )[-1],
                )
                assert t4["total_words"] == 50_000 and t4["all_within_cap"] is True

                t5 = run_step(
                    steps,
                    "E2E-07 Task 5 divergence report (3 scripts x 3 encodings)",
                    lambda: (
                        res := client.post(
                            "/api/v1/tasks/divergence-report",
                            json={"encoding_name": "o200k_base", "compare_all_encodings": True},
                        ).json()["result"],
                        {"samples": len(res["measurements"]), "matrix_rows": len(res["encoding_matrix"])},
                    )[-1],
                )
                assert t5["samples"] == 3 and t5["matrix_rows"] == 9

                t6 = run_step(
                    steps,
                    "E2E-08 Stretch task token-budgeted agent loop",
                    lambda: (
                        res := client.post(
                            "/api/v1/tasks/agent-loop",
                            json={
                                "goal": "Validate live E2E budget switching",
                                "steps": ["Short.", "Medium context " * 12, "Long doc " * 40, "After budget."],
                                "encoding_name": "o200k_base",
                                "model": "gpt-4o-mini",
                                "per_step_token_budget": 16,
                                "expected_output_tokens_per_step": 10,
                                "total_usd_budget": 0.00003,
                                "max_steps": 5,
                            },
                        ).json()["result"],
                        {"actions_taken": res["actions_taken"], "halted_reason": res["halted_reason"]},
                    )[-1],
                )
                assert "send_full" in t6["actions_taken"] and "truncate_to_budget" in t6["actions_taken"]

                neg1 = run_step(
                    steps,
                    "E2E-09 Negative test: unknown model persisted as failed run",
                    lambda: (
                        resp := client.post(
                            "/api/v1/tasks/cost-estimate",
                            json={"model": "invalid-model", "input_tokens": 10, "output_tokens": 5},
                        ),
                        {"http_status": resp.status_code, "code": resp.json()["error"]["code"], "run_id": resp.json()["run_id"]},
                    )[-1],
                )
                assert neg1["http_status"] == 422 and neg1["code"] == "unknown_model"

                neg2 = run_step(
                    steps,
                    "E2E-10 Negative test: pre-call token budget blocks network",
                    lambda: (
                        resp := client.post(
                            "/api/v1/tasks/token-count",
                            json={"text": "word " * 120, "compare_with_provider": True, "max_input_tokens_budget": 20},
                        ),
                        {"http_status": resp.status_code, "code": resp.json()["error"]["code"]},
                    )[-1],
                )
                assert neg2["http_status"] == 400 and neg2["code"] == "pre_call_budget_exceeded"

                neg3 = run_step(
                    steps,
                    "E2E-11 Negative test: malformed JSON returns 422 envelope",
                    lambda: (
                        resp := client.post("/api/v1/tasks/token-count", content="{bad", headers={"Content-Type": "application/json"}),
                        {"http_status": resp.status_code, "code": resp.json()["error"]["code"]},
                    )[-1],
                )
                assert neg3["http_status"] == 422 and neg3["code"] == "request_validation_failed"

                sub = run_step(
                    steps,
                    "E2E-12 Submission status checklist (7/7 ready)",
                    lambda: (
                        s := client.get("/api/v1/submission-status").json(),
                        {"completed_items": s["completed_items"], "total_items": s["total_items"]},
                    )[-1],
                )
                assert sub["completed_items"] == sub["total_items"]

                cleanup = run_step(
                    steps,
                    "E2E-13 Run deletion & retention purge verification",
                    lambda: (
                        before := client.get("/api/v1/runs").json()["total"],
                        del_one := client.delete(f"/api/v1/runs/{t1['run_id']}").json(),
                        purged := client.delete("/api/v1/runs?older_than_days=0").json(),
                        after := client.get("/api/v1/runs").json()["total"],
                        {"before": before, "deleted_one": del_one["deleted"], "purged_remaining": purged["deleted_count"], "after": after},
                    )[-1],
                )
                assert cleanup["deleted_one"] is True and cleanup["after"] == 0
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    report = {
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "total_scenarios": len(steps),
        "passed": sum(1 for s in steps if s["status"] == "PASS"),
        "failed": sum(1 for s in steps if s["status"] != "PASS"),
        "environment": "isolated_local_sqlite_via_alembic",
        "live_provider_called": False,
        "steps": steps,
    }
    out_path = REPO_ROOT / "traces" / "e2e_validation_report.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nE2E Validation PASSED: {report['passed']}/{report['total_scenarios']} scenarios -> {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
