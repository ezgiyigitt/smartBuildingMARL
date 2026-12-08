"""One short CityLearn episode with a per-step series.

Only observation and action names that exist on the live environment are stored.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.simulation.citylearn_adapter.controllers import (
    BusinessAsUsualController,
    CityLearnBasicRBCController,
    ComfortPriceRuleBasedController,
    RandomActionController,
)
from app.simulation.citylearn_adapter.env_factory import create_citylearn_env

TRACKED_OBSERVATIONS = (
    "indoor_dry_bulb_temperature",
    "indoor_dry_bulb_temperature_cooling_set_point",
    "electrical_storage_soc",
    "dhw_storage_soc",
    "occupant_count",
    "solar_generation",
)
TRACKED_ACTIONS = ("cooling_device", "dhw_storage", "electrical_storage")
CONTROLLERS = ("business_as_usual", "basic_rbc", "comfort_price_rbc", "random")


def _controller(name: str, env: Any):
    if name == "business_as_usual":
        return BusinessAsUsualController()
    if name == "basic_rbc":
        return CityLearnBasicRBCController(env)
    if name == "comfort_price_rbc":
        return ComfortPriceRuleBasedController()
    if name == "random":
        return RandomActionController(seed=0)
    raise ValueError(f"unknown controller: {name}")


def _finite(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def run_short_episode(
    schema_path: Path,
    controller_name: str,
    output_path: Path,
    steps: int = 24,
    focus_building: str | None = None,
) -> dict[str, Any]:
    if controller_name not in CONTROLLERS:
        raise ValueError(f"unknown controller: {controller_name}")
    if steps < 1 or steps > 48:
        raise ValueError("short episode length must be from 1 to 48 steps")

    env, metadata, _compat = create_citylearn_env(
        schema_path,
        simulation_end_time_step=steps,
    )
    if "cooling_device" not in {name for names in env.action_names for name in names}:
        raise RuntimeError("cooling_device missing at runtime. Do not attach comfort logic.")

    controller = _controller(controller_name, env)
    observations, _info = env.reset()
    controller.reset()
    present_observations = {name for names in env.observation_names for name in names}
    absent = [name for name in TRACKED_OBSERVATIONS if name not in present_observations]
    series: list[dict[str, Any]] = []
    terminated = False
    truncated = False

    while not (terminated or truncated) and len(series) < steps:
        frame_buildings: dict[str, Any] = {}
        for index, building in enumerate(env.buildings):
            names = list(env.observation_names[index])
            values = observations[index]
            observed = {}
            for key, value in zip(names, values, strict=True):
                if key in TRACKED_OBSERVATIONS:
                    number = _finite(value)
                    if number is not None:
                        observed[key] = number
            frame_buildings[building.name] = {"observations": observed}
        actions = controller.predict(observations, env)
        for index, building in enumerate(env.buildings):
            acted = {}
            for key, value in zip(env.action_names[index], actions[index], strict=True):
                if key in TRACKED_ACTIONS:
                    number = _finite(value)
                    if number is not None:
                        acted[key] = number
            frame_buildings[building.name]["actions"] = acted
        series.append({"step": len(series), "buildings": frame_buildings})
        observations, _rewards, terminated, truncated, _info = env.step(actions)

    if not series:
        raise RuntimeError("episode produced no steps")

    payload = {
        "status": "completed",
        "controller": controller_name,
        "focus_building": focus_building,
        "building_names": metadata.building_names,
        "steps": series,
        "step_count": len(series),
        "absent_channels": absent,
        "dataset_name": metadata.dataset_name,
        "simulation_time_is_not_wall_clock": True,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload), encoding="utf-8")
    return payload
