"""Phase 8: serve existing artifacts. This module does not train."""

from __future__ import annotations

import csv
import io
import json

import yaml
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.core.config import settings

router = APIRouter(tags=["product"])

REPORT_FILES = {
    "phase2": "phase2_quality.json",
    "phase3": "phase3_metrics.json",
    "phase4": "phase4_uncertainty.json",
    "phase5": "phase5_baselines.json",
    "phase6": "phase6_marl.json",
    "phase7": "phase7_robustness.json",
}
SCRIPTS = {
    "phase6_train": r".venv\Scripts\python.exe backend\scripts\phase6_train.py",
    "phase7_robustness": r".venv\Scripts\python.exe backend\scripts\phase7_robustness.py",
}
_JOBS: dict[str, dict] = {}
_LOCK = threading.Lock()


class TrainingStart(BaseModel):
    script: str = Field(default="phase6_train")


def _reports_dir() -> Path:
    return Path(settings.project_root) / "artifacts" / "reports"


def _runs_dir() -> Path:
    return Path(settings.project_root) / "experiments" / "runs"


def _read_report(report_id: str) -> dict:
    filename = REPORT_FILES.get(report_id)
    if filename is None:
        return {"status": "not run", "reason": f"unknown report id {report_id}"}
    path = _reports_dir() / filename
    if not path.exists():
        return {"status": "not run", "path": path.as_posix()}
    return json.loads(path.read_text(encoding="utf-8"))


def _rows(payload: dict) -> list[dict]:
    rows: list[dict] = []
    runs = payload.get("runs")
    if isinstance(runs, dict):
        for name, block in runs.items():
            if not isinstance(block, dict):
                rows.append({"name": str(name), "status": "not run"})
                continue
            if "district_energy_kwh" in block:
                rows.append(
                    {
                        "name": str(name),
                        "status": str(block.get("status", "completed")),
                        "district_energy_kwh": block.get("district_energy_kwh", "not run"),
                    }
                )
                continue
            staged = False
            for stage in ("dev", "longer"):
                stage_block = block.get(stage)
                if not isinstance(stage_block, dict):
                    continue
                staged = True
                evaluation = stage_block.get("evaluation") if isinstance(stage_block.get("evaluation"), dict) else {}
                rows.append(
                    {
                        "name": str(name),
                        "stage": stage,
                        "status": str(stage_block.get("status", "not run")),
                        "district_energy_kwh": evaluation.get("district_energy_kwh", "not run"),
                    }
                )
            if not staged and isinstance(block.get("evaluation"), dict):
                rows.append(
                    {
                        "name": str(name),
                        "status": str(block.get("status", "not run")),
                        "district_energy_kwh": block["evaluation"].get("district_energy_kwh", "not run"),
                    }
                )
    scenarios = payload.get("scenarios")
    if isinstance(scenarios, dict):
        for scenario_name, scenario in scenarios.items():
            controllers = scenario.get("controllers") if isinstance(scenario, dict) else None
            if not isinstance(controllers, dict):
                rows.append({"scenario": str(scenario_name), "status": "not run"})
                continue
            for controller_name, controller in controllers.items():
                if not isinstance(controller, dict):
                    rows.append({"scenario": str(scenario_name), "controller": str(controller_name), "status": "not run"})
                    continue
                rows.append(
                    {
                        "scenario": str(scenario_name),
                        "controller": str(controller_name),
                        "status": str(controller.get("status", "not run")),
                        "district_energy_kwh": controller.get("district_energy_kwh", "not run"),
                    }
                )
    if not rows:
        rows.append({"status": str(payload.get("status", "not run"))})
    return rows


def _csv_text(rows: list[dict]) -> str:
    fields: list[str] = []
    for row in rows:
        for key in row:
            if key not in fields:
                fields.append(key)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def _pdf(text: str) -> bytes:
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")[:400]
    stream = f"BT /F1 10 Tf 48 760 Td ({safe}) Tj ET".encode("latin-1", errors="replace")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        b"4 0 obj << /Length " + str(len(stream)).encode() + b" >> stream\n" + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(pdf)


def _safe_run_id(run_id: str) -> str:
    if run_id != Path(run_id).name or ".." in run_id:
        raise HTTPException(status_code=400, detail={"status": "not run", "reason": "invalid run id"})
    return run_id


@router.get("/api/experiments")
def list_experiments() -> list[dict]:
    root = _runs_dir()
    if not root.exists():
        return []
    found = []
    for path in sorted(p for p in root.iterdir() if p.is_dir()):
        metrics = path / "metrics.json"
        if metrics.exists():
            found.append({"id": path.name, "has_metrics": True})
    return found


@router.get("/api/experiments/{run_id}")
def get_experiment(run_id: str) -> dict:
    run_dir = _runs_dir() / _safe_run_id(run_id)
    metrics_path = run_dir / "metrics.json"
    if not metrics_path.exists():
        return {"status": "not run", "id": run_id}
    payload = {"id": run_id, "metrics": json.loads(metrics_path.read_text(encoding="utf-8"))}
    config_path = run_dir / "config.yaml"
    if config_path.exists():
        payload["config_yaml"] = config_path.read_text(encoding="utf-8")
    return payload


@router.get("/api/results/{result_id}")
def get_result(result_id: str) -> dict:
    if result_id in REPORT_FILES:
        payload = _read_report(result_id)
        return {"id": result_id, "status": payload.get("status", "completed"), "rows": _rows(payload)}
    return get_experiment(result_id)


@router.get("/api/reports")
def list_reports() -> list[dict]:
    items = []
    for report_id, filename in REPORT_FILES.items():
        path = _reports_dir() / filename
        items.append(
            {
                "id": report_id,
                "filename": filename,
                "status": "completed" if path.exists() else "not run",
            }
        )
    return items


@router.get("/api/reports/{report_id}")
def get_report(report_id: str) -> dict:
    if report_id not in REPORT_FILES:
        return {"status": "not run", "reason": f"unknown report id {report_id}"}
    return _read_report(report_id)


_OVERVIEW_CONTROLLERS = (
    "business_as_usual",
    "basic_rbc",
    "comfort_price_rbc",
    "random",
    "independent_sac",
    "fixed_constraint_independent_sac",
    "central_sac",
    "ctde_ppo",
    "proposed_ctde_ppo_heuristic_filter",
)
_OVERVIEW_SCENARIOS = (
    "nominal",
    "observation_noise",
    "missing_observations",
    "cooling_actuator_fault",
)


def _building_names() -> list[str] | None:
    phase6 = _read_report("phase6")
    names = phase6.get("building_names") if isinstance(phase6, dict) else None
    if isinstance(names, list) and all(isinstance(item, str) for item in names):
        return names
    return None


def _overview_row(controller_id: str, controller: object) -> dict:
    if not isinstance(controller, dict):
        return {
            "id": controller_id,
            "status": "not run",
            "district_energy_kwh": None,
            "mean_setpoint_violation_rate": None,
            "delta_district_energy_kwh_vs_nominal": None,
            "cost_total": None,
            "carbon_emissions_total": None,
        }
    kpis = controller.get("citylearn_district_kpis")
    kpis = kpis if isinstance(kpis, dict) else {}
    return {
        "id": controller_id,
        "status": controller.get("status", "not run"),
        "district_energy_kwh": controller.get("district_energy_kwh"),
        "mean_setpoint_violation_rate": controller.get("mean_setpoint_violation_rate"),
        "delta_district_energy_kwh_vs_nominal": controller.get("delta_district_energy_kwh_vs_nominal"),
        "cost_total": kpis.get("cost_total"),
        "carbon_emissions_total": kpis.get("carbon_emissions_total"),
    }


@router.get("/api/lab/categories")
def lab_categories() -> dict:
    path = Path(settings.project_root) / "configs" / "experiment_categories.yaml"
    if not path.exists():
        return {"status": "not run", "categories": []}
    payload = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    categories = payload.get("categories") if isinstance(payload, dict) else None
    if not isinstance(categories, list):
        return {"status": "not run", "categories": []}
    return {"status": "completed", "categories": categories, "formal_safety_claim": False}


@router.get("/api/overview")
def overview() -> dict:
    """Numbers copied from the Phase 7 report already on disk. This does not train."""
    payload = _read_report("phase7")
    if payload.get("status") == "not run" or not isinstance(payload.get("scenarios"), dict):
        return {
            "status": "not run",
            "formal_safety_claim": False,
            "mappo_status": "not run",
            "scenarios": [],
        }
    scenarios = payload["scenarios"]
    episode_steps = None
    built = []
    for scenario_id in _OVERVIEW_SCENARIOS:
        scenario = scenarios.get(scenario_id)
        controllers = scenario.get("controllers") if isinstance(scenario, dict) else None
        if not isinstance(controllers, dict):
            built.append({"id": scenario_id, "status": "not run", "rows": []})
            continue
        if episode_steps is None:
            for controller in controllers.values():
                steps = controller.get("timesteps") if isinstance(controller, dict) else None
                if isinstance(steps, int):
                    episode_steps = steps
                    break
        built.append(
            {
                "id": scenario_id,
                "status": "completed",
                "rows": [_overview_row(controller_id, controllers.get(controller_id)) for controller_id in _OVERVIEW_CONTROLLERS],
            }
        )
    return {
        "status": "completed",
        "dataset_name": payload.get("dataset_name"),
        "building_names": _building_names(),
        "episode_steps": episode_steps,
        "statistical_test": payload.get("statistical_test", "not run"),
        "formal_safety_claim": False,
        "mappo_status": "not run",
        "scenarios": built,
    }


@router.get("/api/reports/{report_id}/export")
def export_report(report_id: str, format: str = "json") -> Response:
    payload = _read_report(report_id) if report_id in REPORT_FILES else {"status": "not run", "reason": "unknown report id"}
    kind = format.lower()
    if kind == "json":
        body = json.dumps(payload, indent=2).encode("utf-8")
        media = "application/json"
    elif kind == "csv":
        body = _csv_text(_rows(payload)).encode("utf-8")
        media = "text/csv"
    elif kind == "pdf":
        status = payload.get("status", "completed" if payload.get("phase") else "not run")
        body = _pdf(f"{report_id} status={status}. Numbers are only those already in the JSON report.")
        media = "application/pdf"
    else:
        raise HTTPException(status_code=422, detail={"status": "not run", "reason": "format must be json, csv, or pdf"})
    return Response(content=body, media_type=media)


@router.post("/api/training/start")
def start_training(body: TrainingStart) -> dict:
    command = SCRIPTS.get(body.script)
    if command is None:
        raise HTTPException(status_code=422, detail={"status": "not run", "reason": "unknown script"})
    job_id = uuid.uuid4().hex
    job = {
        "job_id": job_id,
        "script": body.script,
        "status": "not_run",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "message": "This API does not run CityLearn training. No metrics were produced.",
        "retrain_command": command,
    }
    with _LOCK:
        _JOBS[job_id] = job
    return job


@router.get("/api/training/{job_id}/status")
def training_status(job_id: str) -> dict:
    with _LOCK:
        job = _JOBS.get(job_id)
    if job is None:
        return {"status": "not run", "job_id": job_id}
    return job


@router.post("/api/training/{job_id}/stop")
def stop_training(job_id: str) -> dict:
    with _LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            missing = True
        else:
            missing = False
            job["stop_requested"] = True
            if job["status"] == "not_run":
                job["message"] = "Nothing was running. Training is not executed by this API."
    if missing:
        return {"status": "not run", "job_id": job_id}
    return job
