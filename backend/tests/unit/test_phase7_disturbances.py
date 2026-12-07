"""Unit tests for Phase 7 disturbances. No robustness numbers are invented here."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.simulation.citylearn_adapter.controllers import BusinessAsUsualController
from app.simulation.citylearn_adapter.disturbances import (
    ObservationSanitizer,
    SimulationDisturbance,
    cooling_actuator_fault,
    missing_observations,
    observation_noise,
)
from app.simulation.citylearn_adapter.metrics import load_indoor_relative_humidity
from app.simulation.citylearn_adapter.runner import run_simulation

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_PATH = ROOT / "data/raw/citylearn/citylearn_challenge_2023_phase_1/schema.json"


def test_observation_noise_touches_only_named_channels() -> None:
    disturbance = observation_noise(seed=0)
    observations = [[12.0, 23.0, 0.04, 1.0]]
    names = [[
        "hour",
        "indoor_dry_bulb_temperature",
        "electricity_pricing",
        "electrical_storage_soc",
    ]]
    disturbed = disturbance.transform_observations(observations, names)
    assert disturbed[0][0] == pytest.approx(12.0)
    assert disturbed[0][1] != pytest.approx(23.0)
    assert disturbed[0][2] != pytest.approx(0.04)
    assert disturbed[0][3] != pytest.approx(1.0)
    assert "hour" not in disturbance.noise_std_by_observation
    assert disturbance.to_dict()["formal_robustness_certificate"] is False


def test_missing_observations_are_imputed_with_last_finite_value() -> None:
    sanitizer = ObservationSanitizer(fallback_value=0.0, mode="locf")
    first = sanitizer.sanitize([[np.nan, 3.0]])
    second = sanitizer.sanitize([[np.nan, np.nan]])
    assert first == [[0.0, 3.0]]
    assert second == [[0.0, 3.0]]
    assert sanitizer.imputed_count == 3

    constant = ObservationSanitizer(fallback_value=22.0, mode="constant")
    assert constant.sanitize([[np.nan, 1.0]]) == [[22.0, 1.0]]


def test_cooling_actuator_fault_scales_only_cooling() -> None:
    disturbance = cooling_actuator_fault(seed=1)
    scaled = disturbance.transform_actions(
        [[0.4, -0.2, 0.8]],
        [["dhw_storage", "electrical_storage", "cooling_device"]],
    )
    assert scaled == [[0.4, -0.2, pytest.approx(0.4)]]
    assert disturbance.cooling_actions_scaled == 1
    assert disturbance.cooling_action_scale == 0.5


def test_phase7_factories_use_distinct_names() -> None:
    names = {item.name for item in (observation_noise(0), missing_observations(0), cooling_actuator_fault(0))}
    assert names == {"observation_noise", "missing_observations", "cooling_actuator_fault"}


def test_humidity_loader_does_not_invent_a_controlled_state() -> None:
    if not SCHEMA_PATH.exists():
        pytest.skip(f"CityLearn schema file not found at {SCHEMA_PATH}")
    series = load_indoor_relative_humidity(SCHEMA_PATH)
    assert set(series) == {"Building_1", "Building_2", "Building_3"}
    assert all(len(values) >= 720 for values in series.values())


def test_short_episode_survives_total_temperature_dropout(tmp_path: Path) -> None:
    if not SCHEMA_PATH.exists():
        pytest.skip(f"CityLearn schema file not found at {SCHEMA_PATH}")
    disturbance = SimulationDisturbance(
        "missing_observations",
        seed=0,
        dropout_prob=1.0,
        dropout_observations=("indoor_dry_bulb_temperature",),
        impute=True,
    )
    metrics = run_simulation(
        schema_path=SCHEMA_PATH,
        controller=BusinessAsUsualController(),
        seed=0,
        simulation_start_time_step=0,
        simulation_end_time_step=3,
        output_dir=tmp_path / "dropout",
        disturbance=disturbance,
    )
    assert metrics["disturbance"]["imputed_count"] > 0
    assert metrics["disturbance"]["formal_robustness_certificate"] is False
    assert np.isfinite(metrics["district"]["total_electricity_consumption_kwh"])
    assert "episode_return" in metrics
