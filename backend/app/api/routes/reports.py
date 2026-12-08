"""Read-only experiment reports. This route does not train."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["reports"])


def load_report(filename: str) -> dict:
    path = Path(settings.project_root) / "artifacts" / "reports" / filename
    if not path.exists():
        return {"status": "not run", "path": path.as_posix()}
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/api/reports/phase6")
def phase6_report() -> dict:
    return load_report("phase6_marl.json")


@router.get("/api/reports/phase7")
def phase7_report() -> dict:
    return load_report("phase7_robustness.json")
