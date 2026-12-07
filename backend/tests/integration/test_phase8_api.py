"""Phase 8 serves existing files and does not train."""

from fastapi.testclient import TestClient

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


def test_experiments_list_is_only_on_disk() -> None:
    response = client.get("/api/experiments")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
