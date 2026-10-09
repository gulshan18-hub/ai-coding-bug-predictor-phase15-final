"""End-to-end API tests for the analysis flow: kick off an analysis
against the demo repo, poll status, list files, fetch one file's detail.

Needs the full stack (fastapi, sklearn, xgboost, shap, GitPython, radon)
plus an actual trained model at settings.model_dir — run
`python scripts/create_demo_data.py && python scripts/train.py` before
this suite, same as a fresh clone would need to.
"""
import time

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


def _wait_for_completion(client, analysis_id, timeout_seconds=30):
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        response = client.get(f"/api/analysis/{analysis_id}")
        if response.json()["status"] in ("DONE", "FAILED"):
            return response.json()
        time.sleep(0.5)
    raise TimeoutError(f"Analysis {analysis_id} did not finish within {timeout_seconds}s")


@pytest.mark.skipif(
    not get_settings().demo_repo_path.exists(),
    reason="demo repo not generated — run scripts/create_demo_data.py first",
)
def test_demo_analysis_end_to_end(client):
    kickoff = client.post("/api/repository/demo")
    assert kickoff.status_code == 202
    analysis_id = kickoff.json()["analysis_id"]

    status = _wait_for_completion(client, analysis_id)
    assert status["status"] == "DONE"
    assert status["files_analyzed"] > 0
    assert status["overall_risk"] in ("LOW", "MEDIUM", "HIGH")

    files_response = client.get(f"/api/analysis/{analysis_id}/files")
    assert files_response.status_code == 200
    files = files_response.json()["files"]
    assert len(files) == status["files_analyzed"]
    # default sort is bug_probability descending
    probabilities = [f["bug_probability"] for f in files]
    assert probabilities == sorted(probabilities, reverse=True)

    heatmap_response = client.get(f"/api/analysis/{analysis_id}/heatmap")
    assert heatmap_response.status_code == 200

    file_id = files[0]["id"]
    detail_response = client.get(f"/api/file/{file_id}")
    assert detail_response.status_code == 200
    detail = detail_response.json()
    assert detail["id"] == file_id
    assert "top_factors" in detail
    assert len(detail["top_factors"]) > 0


def test_get_unknown_analysis_returns_structured_404(client):
    response = client.get("/api/analysis/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert "error" in body
    assert "code" in body["error"] and "message" in body["error"]


def test_get_unknown_file_returns_structured_404(client):
    response = client.get("/api/file/does-not-exist")
    assert response.status_code == 404
    assert "error" in response.json()


def test_analyze_rejects_disallowed_host(client):
    response = client.post("/api/repository/analyze", json={"github_url": "https://evil.example.com/x/y"})
    assert response.status_code == 400
    assert "error" in response.json()


def test_analyze_rejects_non_https(client):
    response = client.post("/api/repository/analyze", json={"github_url": "http://github.com/x/y"})
    assert response.status_code == 400
