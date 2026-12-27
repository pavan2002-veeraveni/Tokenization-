"""End-to-end API integration tests across all endpoints, persistence, traces, and errors."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_and_meta_endpoints(api_client: TestClient) -> None:
    h = api_client.get("/api/v1/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["persist_raw_text"] is False

    m = api_client.get("/api/v1/meta")
    assert m.status_code == 200
    meta = m.json()
    assert len(meta["encodings"]) == 3
    assert "gpt-4o-mini" in meta["pricing"]["models"]


def test_all_five_task_endpoints_and_trace_history(api_client: TestClient) -> None:
    # Task 1
    r1 = api_client.post(
        "/api/v1/tasks/token-count",
        json={"text": "Hello from API test", "encoding_name": "o200k_base", "include_all_encodings": True},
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

    # Check raw truncated_text is NOT persisted in DB by default
    run3_detail = api_client.get(f"/api/v1/runs/{r3.json()['run_id']}").json()
    assert "not persisted by default" in run3_detail["result_json"]["truncated_text"]

    # Task 4 (custom short text for fast API test)
    r4 = api_client.post(
        "/api/v1/tasks/chunk-text",
        json={"use_fixture_50k": False, "text": "token " * 300, "chunk_size": 64, "overlap": 16, "encoding_name": "o200k_base"},
    )
    assert r4.status_code == 200
    assert r4.json()["result"]["all_within_cap"] is True

    # Task 5
    r5 = api_client.post(
        "/api/v1/tasks/divergence-report",
        json={"encoding_name": "o200k_base", "compare_all_encodings": True},
    )
    assert r5.status_code == 200
    assert len(r5.json()["result"]["measurements"]) == 3

    # Run history + submission status
    runs = api_client.get("/api/v1/runs").json()
    assert runs["total"] == 5

    status = api_client.get("/api/v1/submission-status").json()
    assert all(t["succeeded_runs"] == 1 for t in status["tasks"])

    # Trace endpoint + delete cascade
    run_id = d1["run_id"]
    traces = api_client.get(f"/api/v1/runs/{run_id}/traces").json()
    assert traces["run_id"] == run_id
    assert len(traces["traces"]) >= 2

    deleted = api_client.delete(f"/api/v1/runs/{run_id}")
    assert deleted.status_code == 200
    assert api_client.get(f"/api/v1/runs/{run_id}").status_code == 404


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
