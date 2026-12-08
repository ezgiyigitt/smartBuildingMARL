"""A short episode must write real steps or fail. It must not invent channels."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import settings
from app.simulation.citylearn_adapter.short_episode import run_short_episode

SCHEMA = settings.project_root / "data" / "raw" / "citylearn" / "citylearn_challenge_2023_phase_1" / "schema.json"


@pytest.mark.skipif(not SCHEMA.exists(), reason="schema not in this checkout")
def test_short_episode_writes_real_steps(tmp_path: Path) -> None:
    output = tmp_path / "series.json"
    payload = run_short_episode(SCHEMA, "business_as_usual", output, steps=4, focus_building="Building_1")
    assert payload["status"] == "completed"
    assert payload["step_count"] == 4
    saved = json.loads(output.read_text(encoding="utf-8"))
    building = saved["steps"][0]["buildings"]["Building_1"]
    assert "cooling_device" in building["actions"]
    assert "dhw_storage" in building["actions"]
    assert "electrical_storage" in building["actions"]
    assert "indoor_dry_bulb_temperature" in building["observations"]
    if "solar_generation" not in building["observations"]:
        assert "solar_generation" in saved["absent_channels"]


def test_unknown_controller_does_not_write(tmp_path: Path) -> None:
    output = tmp_path / "missing.json"
    with pytest.raises(ValueError, match="unknown controller"):
        run_short_episode(SCHEMA, "not_a_controller", output, steps=1)
    assert not output.exists()
