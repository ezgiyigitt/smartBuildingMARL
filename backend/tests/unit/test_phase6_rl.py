"""Short Phase 6 controller tests. They do not claim a full-horizon result."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from app.simulation.citylearn_adapter.controllers import BaseController
from app.simulation.citylearn_adapter.ctde_ppo import MAPPO_STATUS, load_ppo_checkpoint, save_ppo_checkpoint, train_ctde_ppo
from app.simulation.citylearn_adapter.env_factory import create_citylearn_env
from app.simulation.citylearn_adapter.policies import (
    CTDEPPOController,
    FixedConstraintComfortController,
    HeuristicComfortFilterController,
    TrainedSACController,
    load_phase4_transfer_quantile,
)
from app.simulation.citylearn_adapter.sac_trainer import load_sac_checkpoint, save_sac_checkpoint, train_citylearn_sac

ROOT = Path(__file__).resolve().parents[3]
SCHEMA_PATH = ROOT / "data/raw/citylearn/citylearn_challenge_2023_phase_1/schema.json"
PHASE4_REPORT = ROOT / "artifacts/reports/phase4_uncertainty.json"


class _ConstantController(BaseController):
    def __init__(self, cooling: float) -> None:
        super().__init__(name="constant")
        self.cooling = cooling

    def predict(self, observations: list[list[float]], env: object) -> list[list[float]]:
        return [[0.0, 0.0, self.cooling]]


class _Space:
    def __init__(self) -> None:
        self.low = np.array([-1.0, -1.0, 0.0])
        self.high = np.array([1.0, 1.0, 1.0])


class _Building:
    def __init__(self, name: str) -> None:
        self.name = name
        self.action_space = _Space()


class _FakeEnv:
    def __init__(self) -> None:
        self.time_step = 0
        self.buildings = [_Building("Building_1")]
        self.observation_names = [[
            "indoor_dry_bulb_temperature",
            "outdoor_dry_bulb_temperature",
            "indoor_dry_bulb_temperature_cooling_set_point",
        ]]
        self.action_names = [["dhw_storage", "electrical_storage", "cooling_device"]]


class _HotModel:
    classes_ = np.array([-3, -2, -1, 0, 1, 2, 3])

    def predict_proba(self, frame: object) -> np.ndarray:
        probabilities = np.zeros((len(frame), 7))
        probabilities[:, 6] = 0.95
        probabilities[:, 5] = 0.05
        return probabilities


class _ColdModel:
    classes_ = np.array([-3, -2, -1, 0, 1, 2, 3])

    def predict_proba(self, frame: object) -> np.ndarray:
        probabilities = np.zeros((len(frame), 7))
        probabilities[:, 0] = 0.95
        probabilities[:, 1] = 0.05
        return probabilities


class _WideModel:
    classes_ = np.array([-3, -2, -1, 0, 1, 2, 3])

    def predict_proba(self, frame: object) -> np.ndarray:
        return np.full((len(frame), 7), 1.0 / 7.0)


def _filter(model: object, quantile: float, cooling: float) -> tuple[HeuristicComfortFilterController, _FakeEnv]:
    controller = HeuristicComfortFilterController(
        _ConstantController(cooling),
        model,
        quantile,
        {"Building_1": [45.0]},
    )
    return controller, _FakeEnv()


def test_phase4_transfer_quantile_uses_overlapping_features_only() -> None:
    if not PHASE4_REPORT.exists():
        pytest.skip("phase4_uncertainty.json is not on disk")
    quantile = load_phase4_transfer_quantile(PHASE4_REPORT)
    assert 0.0 < quantile < 1.0


def test_heuristic_filter_overrides_only_one_sided_sets() -> None:
    hot, env = _filter(_HotModel(), quantile=0.2, cooling=0.1)
    hot_actions = hot.predict([[25.0, 30.0, 22.0]], env)
    assert hot_actions[0][2] == pytest.approx(0.70)
    assert hot.summary()["formal_safety_claim"] is False
    assert hot.summary()["ashrae_rows_merged_with_citylearn"] is False
    assert hot.summary()["comfort_votes_claimed_inside_simulator"] is False

    cold, env = _filter(_ColdModel(), quantile=0.2, cooling=0.90)
    cold_actions = cold.predict([[18.0, 10.0, 22.0]], env)
    assert cold_actions[0][2] == pytest.approx(0.15)

    wide, env = _filter(_WideModel(), quantile=0.9, cooling=0.40)
    wide_actions = wide.predict([[22.0, 20.0, 22.0]], env)
    assert wide_actions[0][2] == pytest.approx(0.40)
    assert wide.interventions == 0


def test_fixed_constraint_stops_when_cooling_device_is_missing() -> None:
    class _Env:
        buildings = [_Building("Building_1")]
        action_names = [["electrical_storage"]]
        observation_names = [["indoor_dry_bulb_temperature"]]

    controller = FixedConstraintComfortController(_ConstantController(0.2))
    with pytest.raises(RuntimeError, match="cooling_device"):
        controller.predict([[22.0]], _Env())


def test_fixed_constraint_raises_cooling_when_hot() -> None:
    env = _FakeEnv()
    controller = FixedConstraintComfortController(_ConstantController(0.1))
    actions = controller.predict([[26.0, 30.0, 22.0]], env)
    assert actions[0][2] == pytest.approx(0.60)
    assert controller.summary()["formal_safety_claim"] is False


def test_independent_sac_learns_a_finite_policy_and_reloads(tmp_path: Path) -> None:
    if not SCHEMA_PATH.exists():
        pytest.skip(f"CityLearn schema file not found at {SCHEMA_PATH}")
    agent, summary = train_citylearn_sac(
        SCHEMA_PATH,
        central_agent=False,
        seed=0,
        episodes=1,
        simulation_end_time_step=4,
    )
    assert summary["algorithm"] == "independent_sac"
    assert summary["citylearn_class"] == "citylearn.agents.sac.SAC"
    assert summary["mappo"] == "not run"
    assert summary["reward"]["sensitivity_study"] is False
    assert np.isfinite(summary["episode_returns"][0])
    checkpoint = tmp_path / "sac.pt"
    save_sac_checkpoint(agent, checkpoint, summary)
    reloaded = load_sac_checkpoint(checkpoint, SCHEMA_PATH, simulation_end_time_step=4)
    env, _metadata, _compat = create_citylearn_env(SCHEMA_PATH, simulation_end_time_step=4, random_seed=0)
    observations, _info = env.reset()
    original = TrainedSACController(agent, "independent_sac")
    copy = TrainedSACController(reloaded, "independent_sac_reloaded")
    original_actions = original.predict(observations, env)
    copied_actions = copy.predict(observations, env)
    assert len(original_actions) == 3
    for left, right, building in zip(original_actions, copied_actions, env.buildings, strict=True):
        assert np.allclose(left, right, atol=1e-5)
        low = np.asarray(building.action_space.low, dtype=float)
        high = np.asarray(building.action_space.high, dtype=float)
        assert np.all(np.asarray(left) >= low - 1e-4)
        assert np.all(np.asarray(left) <= high + 1e-4)


def test_ctde_ppo_is_not_labeled_mappo_and_stays_in_bounds(tmp_path: Path) -> None:
    if not SCHEMA_PATH.exists():
        pytest.skip(f"CityLearn schema file not found at {SCHEMA_PATH}")
    policy, summary = train_ctde_ppo(
        SCHEMA_PATH,
        seed=0,
        episodes=1,
        simulation_end_time_step=4,
    )
    assert summary["algorithm"] == "parameter_sharing_ctde_ppo"
    assert summary["mappo"] == MAPPO_STATUS
    assert "not MAPPO" in summary["mappo_reason"] or "not recorded as MAPPO" in summary["mappo_reason"]
    assert summary["reward"]["humidity_in_reward"] is False
    assert np.isfinite(summary["episode_returns"][0])
    checkpoint = tmp_path / "ppo.pt"
    save_ppo_checkpoint(policy, checkpoint, summary)
    reloaded = load_ppo_checkpoint(checkpoint)
    env, _metadata, _compat = create_citylearn_env(SCHEMA_PATH, central_agent=False, simulation_end_time_step=4)
    observations, _info = env.reset()
    controller = CTDEPPOController(reloaded)
    actions = controller.predict(observations, env)
    assert len(actions) == 3
    for row, building in zip(actions, env.buildings, strict=True):
        low = np.asarray(building.action_space.low, dtype=float)
        high = np.asarray(building.action_space.high, dtype=float)
        assert np.all(np.asarray(row) >= low - 1e-4)
        assert np.all(np.asarray(row) <= high + 1e-4)
