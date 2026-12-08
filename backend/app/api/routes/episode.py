"""Short CityLearn episode jobs. Completed only after the series file exists."""

from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.core.config import settings
from app.simulation.citylearn_adapter.short_episode import CONTROLLERS, run_short_episode

router = APIRouter(tags=["episode"])
_LOCK = threading.Lock()
_JOBS: dict[str, dict] = {}
SCHEMA = settings.project_root / "data" / "raw" / "citylearn" / "citylearn_challenge_2023_phase_1" / "schema.json"
LATEST = settings.project_root / "artifacts" / "reports" / "short_episode_latest.json"


class EpisodeRequest(BaseModel):
    controller: str = Field(default="business_as_usual")
    building: str = Field(default="Building_1")
    steps: int = Field(default=24, ge=1, le=48)


def _run(job_id: str, body: EpisodeRequest) -> None:
    path = settings.project_root / "artifacts" / "reports" / f"short_episode_{job_id}.json"
    try:
        payload = run_short_episode(
            SCHEMA,
            body.controller,
            path,
            steps=body.steps,
            focus_building=body.building,
        )
        LATEST.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        with _LOCK:
            _JOBS[job_id]["status"] = "completed"
            _JOBS[job_id]["step_count"] = payload["step_count"]
            _JOBS[job_id]["path"] = str(path)
    except Exception as exc:
        with _LOCK:
            _JOBS[job_id]["status"] = "error"
            _JOBS[job_id]["message"] = str(exc)


@router.post("/api/episode/start")
def start_episode(body: EpisodeRequest) -> dict:
    if body.controller not in CONTROLLERS:
        raise HTTPException(status_code=422, detail={"status": "not run", "message": "unknown controller"})
    if not SCHEMA.exists():
        raise HTTPException(status_code=422, detail={"status": "not run", "message": "schema missing"})
    job_id = uuid.uuid4().hex
    with _LOCK:
        _JOBS[job_id] = {"job_id": job_id, "status": "running", "controller": body.controller, "building": body.building}
    threading.Thread(target=_run, args=(job_id, body), daemon=True).start()
    return {"job_id": job_id, "status": "running"}


@router.get("/api/episode/latest")
def latest_episode() -> dict:
    if not LATEST.exists():
        return {"status": "not run"}
    payload = json.loads(LATEST.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or not payload.get("steps"):
        return {"status": "not run"}
    payload["path"] = str(LATEST)
    return payload


@router.get("/api/episode/{job_id}")
def episode_status(job_id: str) -> dict:
    with _LOCK:
        job = _JOBS.get(job_id)
    if job is None:
        return {"status": "not run", "job_id": job_id}
    return job
