"""Phase 8 serves existing files and does not train."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_training_start_does_not_train() -> None:
    response = client.post("/api/training/start", json={"script": "phase6_train"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "not_run"
    assert "does not run CityLearn" in body["message"]
    status = client.get(f"/api/training/{body['job_id']}/status")
    assert status.json()["status"] == "not_run"
    stopped = client.post(f"/api/training/{body['job_id']}/stop")
    assert stopped.json()["stop_requested"] is True


def test_unknown_training_script_is_not_run() -> None:
    response = client.post("/api/training/start", json={"script": "invent_results"})
    assert response.status_code == 422
    assert response.json()["detail"]["status"] == "not run"


def test_missing_job_is_not_run() -> None:
    response = client.get("/api/training/missing-job/status")
    assert response.json()["status"] == "not run"


def test_report_export_uses_real_file_or_not_run() -> None:
    listed = client.get("/api/reports")
    assert listed.status_code == 200
    ids = {item["id"] for item in listed.json()}
    assert {"phase5", "phase6", "phase7"} <= ids

    exported = client.get("/api/reports/phase6/export", params={"format": "csv"})
    assert exported.status_code == 200
    text = exported.text
    assert "status" in text
    assert "district_energy_kwh" in text or "not run" in text

    pdf = client.get("/api/reports/missing/export", params={"format": "pdf"})
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    missing = client.get("/api/reports/missing")
    assert missing.json()["status"] == "not run"


def test_experiment_id_rejects_traversal() -> None:
    response = client.get("/api/experiments/a..b")
    assert response.status_code == 400
    assert response.json()["detail"]["status"] == "not run"


def test_overview_copies_phase7_or_says_not_run() -> None:
    response = client.get("/api/overview")
    assert response.status_code == 200
    body = response.json()
    assert body["formal_safety_claim"] is False
    assert body["mappo_status"] == "not run"
    if body["status"] == "not run":
        assert body["scenarios"] == []
        return
    report_path = Path(settings.project_root) / "artifacts" / "reports" / "phase7_robustness.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    expected = report["scenarios"]["nominal"]["controllers"]["business_as_usual"]["district_energy_kwh"]
    nominal = next(item for item in body["scenarios"] if item["id"] == "nominal")
    row = next(item for item in nominal["rows"] if item["id"] == "business_as_usual")
    assert row["district_energy_kwh"] == expected


def test_lab_categories_leave_unsupported_runs_not_run() -> None:
    response = client.get("/api/lab/categories")
    assert response.status_code == 200
    body = response.json()
    by_id = {item["id"]: item for item in body["categories"]}
    assert by_id["F"]["status"] == "not run"
    assert by_id["G"]["status"] == "not run"
    assert by_id["J"]["status"] == "not run"
    assert "10%" in by_id["J"]["reason"] or "20%" in by_id["J"]["reason"]
    assert body["formal_safety_claim"] is False


def test_home_page_is_the_results_screen() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Gerçek klimayı açmaz" in response.text
    assert "Bu kayıt ne diyor?" in response.text
    assert "not run" in response.text
    assert "/api/overview" in response.text


def test_experiments_list_is_only_on_disk() -> None:
    response = client.get("/api/experiments")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
