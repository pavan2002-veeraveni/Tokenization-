"""Comprehensive API integration tests across all endpoints, persistence, traces, schemas, and error handling."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_root_health_and_meta_endpoints(api_client: TestClient) -> None:
    root = api_client.get("/")
    assert root.status_code == 200
    assert root.headers["content-type"].startswith("application/json")
    assert root.json()["api_prefix"] == "/api/v1"

    h = api_client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.headers["content-type"].startswith("application/json")
    body = h.json()
    assert body["status"] == "ok"
    assert body["persist_raw_text"] is False
    assert body["database"]["connected"] is True

    m = api_client.get("/api/v1/meta")
    assert m.status_code == 200
    meta = m.json()
    assert len(meta["encodings"]) == 3
    assert "gpt-4o-mini" in meta["pricing"]["models"]
    assert len(meta["tasks"]) == 5


def test_all_task_endpoints_filters_purge_and_trace_history(api_client: TestClient) -> None:
    # Task 1
    r1 = api_client.post(
        "/api/v1/tasks/token-count",
        json={"text": "Hello from API test — తెలుగు & हिंदी 🚀", "encoding_name": "o200k_base", "include_all_encodings": True},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["status"] == "succeeded"
    assert d1["result"]["token_count"] > 0
    assert len(d1["traces"]) >= 2

    # Task 2
    r2 = api_client.post(
        "/api/v1/tasks/cost-estimate",
        json={"model": "gpt-4o-mini", "input_tokens": 10000, "output_tokens": 2000},
    )
    assert r2.status_code == 200
    assert r2.json()["result"]["is_estimate"] is True

    # Task 3
    r3 = api_client.post(
        "/api/v1/tasks/safe-truncate",
        json={"text": "One two three four five six seven eight nine ten", "max_tokens": 4, "encoding_name": "cl100k_base"},
    )
    assert r3.status_code == 200
    assert r3.json()["result"]["within_budget"] is True
    assert r3.json()["result"]["output_token_count"] <= 4

    # Verify raw truncated_text is NOT persisted in DB by default
    run3_detail = api_client.get(f"/api/v1/runs/{r3.json()['run_id']}").json()
    assert "not persisted by default" in run3_detail["result_json"]["truncated_text"]

    # Task 4 (fixture path + custom text path)
    r4_custom = api_client.post(
        "/api/v1/tasks/chunk-text",
        json={"use_fixture_50k": False, "text": "token " * 300, "chunk_size": 64, "overlap": 16, "encoding_name": "o200k_base"},
    )
    assert r4_custom.status_code == 200
    assert r4_custom.json()["result"]["all_within_cap"] is True

    r4_fix = api_client.post(
        "/api/v1/tasks/chunk-text",
        json={"use_fixture_50k": True, "chunk_size": 512, "overlap": 64, "encoding_name": "o200k_base"},
    )
    assert r4_fix.status_code == 200
    assert r4_fix.json()["result"]["total_words"] == 50_000
    assert r4_fix.json()["result"]["all_within_cap"] is True

    # Task 5
    r5 = api_client.post(
        "/api/v1/tasks/divergence-report",
        json={"encoding_name": "o200k_base", "compare_all_encodings": True},
    )
    assert r5.status_code == 200
    assert len(r5.json()["result"]["measurements"]) == 3

    # Stretch Task: agent-loop
    r6 = api_client.post(
        "/api/v1/tasks/agent-loop",
        json={
            "goal": "Budgeted workflow via API",
            "steps": ["Short context", "Medium context " * 12, "Long context " * 25],
            "encoding_name": "o200k_base",
            "model": "gpt-4o-mini",
            "per_step_token_budget": 16,
            "expected_output_tokens_per_step": 10,
            "total_usd_budget": 0.01,
            "max_steps": 5,
        },
    )
    assert r6.status_code == 200
    actions = r6.json()["result"]["actions_taken"]
    assert actions == ["send_full", "truncate_to_budget", "chunk_and_select_first"]

    # Run history + filters + pagination
    runs_all = api_client.get("/api/v1/runs").json()
    assert runs_all["total"] == 7
    runs_filtered = api_client.get("/api/v1/runs?task_type=token_count&status=succeeded&limit=10&offset=0").json()
    assert runs_filtered["total"] == 1

    # Submission status
    status = api_client.get("/api/v1/submission-status").json()
    assert all(t["succeeded_runs"] >= 1 for t in status["tasks"])

    # Trace endpoint + delete cascade
    run_id = d1["run_id"]
    traces = api_client.get(f"/api/v1/runs/{run_id}/traces").json()
    assert traces["run_id"] == run_id
    assert len(traces["traces"]) >= 2

    deleted = api_client.delete(f"/api/v1/runs/{run_id}")
    assert deleted.status_code == 200
    assert api_client.get(f"/api/v1/runs/{run_id}").status_code == 404

    # Retention purge (older_than_days=0 deletes all currently existing runs created earlier)
    purged = api_client.delete("/api/v1/runs?older_than_days=0")
    assert purged.status_code == 200
    assert purged.json()["deleted_count"] == 6
    assert api_client.get("/api/v1/runs").json()["total"] == 0


def test_api_records_failed_run_on_invalid_domain_input(api_client: TestClient) -> None:
    resp = api_client.post(
        "/api/v1/tasks/cost-estimate",
        json={"model": "unknown-model", "input_tokens": 100, "output_tokens": 50},
    )
    assert resp.status_code == 422
    payload = resp.json()
    assert payload["error"]["code"] == "unknown_model"
    assert payload["error"]["retryable"] is False
    assert payload["run_id"] is not None

    detail = api_client.get(f"/api/v1/runs/{payload['run_id']}").json()
    assert detail["run"]["status"] == "failed"
    assert detail["run"]["error_category"] == "validation"


def test_api_rejects_malformed_json_extra_fields_strict_types_and_missing_runs(api_client: TestClient) -> None:
    # Malformed JSON
    malformed = api_client.post(
        "/api/v1/tasks/token-count",
        content="{bad json",
        headers={"Content-Type": "application/json"},
    )
    assert malformed.status_code == 422
    assert malformed.json()["error"]["code"] == "request_validation_failed"

    # Extra unexpected field (extra="forbid")
    extra = api_client.post(
        "/api/v1/tasks/token-count",
        json={"text": "hi", "unexpected_field": 123},
    )
    assert extra.status_code == 422
    assert extra.json()["error"]["code"] == "request_validation_failed"

    # Strict integer enforcement (reject string/bool/float)
    for bad_val in ("10", True, 10.5):
        bad_int = api_client.post(
            "/api/v1/tasks/cost-estimate",
            json={"model": "gpt-4o-mini", "input_tokens": bad_val, "output_tokens": 10},
        )
        assert bad_int.status_code == 422

    # Missing required fields
    missing = api_client.post("/api/v1/tasks/safe-truncate", json={"text": "hi"})
    assert missing.status_code == 422

    # Not found endpoints
    assert api_client.get("/api/v1/runs/does-not-exist").status_code == 404
    assert api_client.get("/api/v1/runs/does-not-exist/traces").status_code == 404
    assert api_client.delete("/api/v1/runs/does-not-exist").status_code == 404
    assert api_client.get("/api/v1/unknown-route").status_code == 404


def test_submission_status_standalone_manifest_fallback(
    api_client: TestClient, tmp_path, monkeypatch
) -> None:
    """When backend runs standalone (e.g., Vercel lambda / Docker), manifest fallback keeps status accurate."""
    import json
    from pathlib import Path
    import app.api.routes as routes_mod

    fake_repo_root = tmp_path / "empty_repo_root"
    fake_repo_root.mkdir()
    monkeypatch.setattr(routes_mod, "REPO_ROOT", fake_repo_root)

    manifest_path = Path(routes_mod.BACKEND_ROOT) / "app" / "config" / "deliverable_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    actual_traces = sorted(p.name for p in (Path(routes_mod.BACKEND_ROOT).parent / "traces").glob("*.json"))
    assert manifest["trace_files"] == actual_traces

    resp = api_client.get("/api/v1/submission-status")
    assert resp.status_code == 200
    body = resp.json()
    by_id = {item["id"]: item for item in body["checklist"]}
    assert by_id["pinned_dependencies"]["ok"] is True
    assert by_id["sanitized_traces"]["ok"] is True
    assert by_id["readme_reflection"]["ok"] is True
    assert "manifest snapshot" in by_id["sanitized_traces"]["detail"]
    assert body["trace_files"] == actual_traces
