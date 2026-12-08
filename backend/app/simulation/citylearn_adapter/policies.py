"""Evaluation controllers for the Phase 6 policies.

The conformal filter is a heuristic. It does not certify safety. Predicted TSV
sets are transferred from the Phase 4 ASHRAE model on ``ta``, ``rh``, and
``t_out`` only. ASHRAE subjects are not row-merged with CityLearn hours, and
the filter does not report those sets as comfort votes inside the simulator.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
from citylearn.agents.sac import SAC
from citylearn.citylearn import CityLearnEnv

from app.ml.uncertainty.gating import ComfortGatingFilter
from app.simulation.citylearn_adapter.controllers import BaseController
from app.simulation.citylearn_adapter.ctde_ppo import ALGORITHM_NAME, CTDEPPOPolicy

TRANSFER_FEATURES = ["ta", "rh", "t_out"]
HOT_COOLING_FLOOR = 0.70
COLD_COOLING_CEILING = 0.15
FIXED_OVERHEAT_C = 0.5
FIXED_OVERCOOL_C = 0.5
FIXED_MIN_COOLING_WHEN_HOT = 0.60
FIXED_MAX_COOLING_WHEN_COLD = 0.15

DOMAIN_SHIFT_WARNING = (
    "Diagnostic transfer only. The Phase 4 split-conformal quantile was fit on "
    "ASHRAE buildings using ta, rh, and t_out. It is not a CityLearn calibration, "
    "exchangeability does not hold under closed-loop control, and the filter is "
    "not formally safe. Indoor relative humidity is the dataset CSV column, not "
    "a dynamically controlled state. ASHRAE rows are not merged with CityLearn timesteps."
)


class TrainedSACController(BaseController):
    """Deterministic CityLearn SAC policy. Training stays outside this class."""

    def __init__(self, agent: SAC, name: str) -> None:
        super().__init__(name=name)
        self.agent = agent

    def reset(self) -> None:
        self.agent.reset()

    def predict(self, observations: list[list[float]], env: CityLearnEnv) -> list[list[float]]:
        self.agent.env = env
        actions = self.agent.predict(observations, deterministic=True)
        return [[float(action) for action in row] for row in actions]


class CTDEPPOController(BaseController):
    """Deterministic evaluation of the parameter-sharing CTDE PPO variant."""

    def __init__(self, policy: CTDEPPOPolicy) -> None:
        super().__init__(name=ALGORITHM_NAME)
        self.policy = policy

    def predict(self, observations: list[list[float]], env: CityLearnEnv) -> list[list[float]]:
        flat_actions = {name for names in env.action_names for name in names}
        if "cooling_device" not in flat_actions:
            raise RuntimeError("cooling_device missing at runtime. Do not attach comfort logic.")
        actions, _logp, _normalized = self.policy.act(np.asarray(observations, dtype=float), deterministic=True)
        return [[float(action) for action in row] for row in actions]


class FixedConstraintComfortController(BaseController):
    """Clip cooling when indoor temperature leaves a fixed band around the setpoint.

    The thresholds are the same 0.5 °C band used by the Phase 5 comfort-price
    rule. This is a fixed constraint, not a learned shield and not a conformal
    certificate.
    """

    def __init__(self, inner: BaseController) -> None:
        super().__init__(name=f"{inner.name}_fixed_constraint")
        self.inner = inner
        self.overrides = 0
        self.evaluations = 0

    def reset(self) -> None:
        self.inner.reset()
        self.overrides = 0
        self.evaluations = 0

    def predict(self, observations: list[list[float]], env: CityLearnEnv) -> list[list[float]]:
        actions = [[float(action) for action in row] for row in self.inner.predict(observations, env)]
        if len(actions) != len(env.buildings):
            raise RuntimeError(
                "Fixed-constraint comfort control expects one action vector per building. "
                "central_agent=True is not used for this controller."
            )
        for index, names in enumerate(env.action_names):
            if "cooling_device" not in names:
                raise RuntimeError("cooling_device missing at runtime. Do not attach comfort logic.")
            obs = {name: value for name, value in zip(env.observation_names[index], observations[index], strict=True)}
            indoor = float(obs["indoor_dry_bulb_temperature"])
            setpoint = float(obs["indoor_dry_bulb_temperature_cooling_set_point"])
            cooling_index = names.index("cooling_device")
            self.evaluations += 1
            if indoor > setpoint + FIXED_OVERHEAT_C:
                updated = max(actions[index][cooling_index], FIXED_MIN_COOLING_WHEN_HOT)
            elif indoor < setpoint - FIXED_OVERCOOL_C:
                updated = min(actions[index][cooling_index], FIXED_MAX_COOLING_WHEN_COLD)
            else:
                updated = actions[index][cooling_index]
            if updated != actions[index][cooling_index]:
                self.overrides += 1
            actions[index][cooling_index] = float(updated)
        return actions

    def summary(self) -> dict[str, Any]:
        return {
            "kind": "fixed_temperature_band_constraint",
            "formal_safety_claim": False,
            "overheat_threshold_c": FIXED_OVERHEAT_C,
            "overcool_threshold_c": FIXED_OVERCOOL_C,
            "min_cooling_when_hot": FIXED_MIN_COOLING_WHEN_HOT,
            "max_cooling_when_cold": FIXED_MAX_COOLING_WHEN_COLD,
            "overrides": self.overrides,
            "evaluations": self.evaluations,
        }


class HeuristicComfortFilterController(BaseController):
    """One-sided cooling override from a transferred conformal prediction set.

    Large or two-sided sets do not change the action. Phase 4 found that
    transfer sets are usually wide, so a hard freeze would override almost
    every hour. Overrides happen only when the set is entirely on the hot side
    or entirely on the cold side of the severe classes.
    """

    def __init__(
        self,
        inner: BaseController,
        model: Any,
        quantile: float,
        rh_by_building: dict[str, Sequence[float]],
    ) -> None:
        super().__init__(name=f"{inner.name}_heuristic_filter")
        self.inner = inner
        self.model = model
        self.quantile = float(quantile)
        self.rh_by_building = {name: list(values) for name, values in rh_by_building.items()}
        self.gate = ComfortGatingFilter()
        self.interventions = 0
        self.evaluations = 0
        self.skipped_missing_rh = 0
        self.direction_counts: dict[str, int] = {}

    def reset(self) -> None:
        self.inner.reset()
        self.interventions = 0
        self.evaluations = 0
        self.skipped_missing_rh = 0
        self.direction_counts = {}

    def predict(self, observations: list[list[float]], env: CityLearnEnv) -> list[list[float]]:
        actions = [[float(action) for action in row] for row in self.inner.predict(observations, env)]
        if len(actions) != len(env.buildings):
            raise RuntimeError("Heuristic filter expects decentralized per-building actions.")
        for index, building in enumerate(env.buildings):
            names = env.action_names[index]
            if "cooling_device" not in names:
                raise RuntimeError("cooling_device missing at runtime. Do not attach comfort logic.")
            obs = {
                name: value
                for name, value in zip(env.observation_names[index], observations[index], strict=True)
            }
            decision = self._decision(building.name, obs, int(env.time_step))
            if decision is None:
                continue
            direction = decision.discomfort_direction
            self.direction_counts[direction] = self.direction_counts.get(direction, 0) + 1
            self.evaluations += 1
            cooling_index = names.index("cooling_device")
            current = actions[index][cooling_index]
            if direction == "hot_risk":
                updated = max(current, HOT_COOLING_FLOOR)
            elif direction == "cold_risk":
                updated = min(current, COLD_COOLING_CEILING)
            else:
                updated = current
            if updated != current:
                self.interventions += 1
            low = float(building.action_space.low[cooling_index])
            high = float(building.action_space.high[cooling_index])
            actions[index][cooling_index] = float(np.clip(updated, low, high))
        return actions

    def _decision(self, building_name: str, obs: dict[str, float], time_step: int) -> Any | None:
        series = self.rh_by_building.get(building_name)
        if series is None or time_step < 0 or time_step >= len(series):
            self.skipped_missing_rh += 1
            return None
        frame = pd.DataFrame(
            [
                {
                    "ta": float(obs["indoor_dry_bulb_temperature"]),
                    "rh": float(series[time_step]),
                    "t_out": float(obs["outdoor_dry_bulb_temperature"]),
                }
            ]
        )
        probabilities = np.asarray(self.model.predict_proba(frame)[0], dtype=float)
        classes = np.asarray(self.model.classes_)
        threshold = 1.0 - self.quantile
        included = [int(label) for label, probability in zip(classes, probabilities, strict=True) if probability >= threshold]
        if not included:
            included = [int(classes[int(np.argmax(probabilities))])]
        return self.gate.evaluate_set(included)

    def summary(self) -> dict[str, Any]:
        return {
            "kind": "heuristic_conformal_filter",
            "formal_safety_claim": False,
            "formally_safe": False,
            "quantile": self.quantile,
            "quantile_source": "phase4 comfort_transfer_features.random_forest.conformal_uncalibrated",
            "transfer_features": list(TRANSFER_FEATURES),
            "domain_shift_warning": DOMAIN_SHIFT_WARNING,
            "override_rule": (
                "Raise cooling to at least 0.70 on hot_risk and cap it at 0.15 on cold_risk. "
                "dual_risk, neutral, and wide sets do not change the action."
            ),
            "interventions": self.interventions,
            "evaluations": self.evaluations,
            "skipped_missing_rh": self.skipped_missing_rh,
            "direction_counts": dict(self.direction_counts),
            "ashrae_rows_merged_with_citylearn": False,
            "comfort_votes_claimed_inside_simulator": False,
        }


def load_phase4_transfer_quantile(path: str | Path) -> float:
    """Read the Phase 4 transfer-model conformal quantile. Features must be ta, rh, t_out."""
    report = json.loads(Path(path).read_text(encoding="utf-8"))
    block = report["comfort_transfer_features"]
    features = list(block["features"])
    if features != TRANSFER_FEATURES:
        raise ValueError(
            "Refusing to transfer a conformal quantile onto features other than "
            f"{TRANSFER_FEATURES}. Found {features}."
        )
    quantile = float(block["models"]["random_forest"]["conformal_uncalibrated"]["quantile"])
    if not 0.0 < quantile < 1.0:
        raise ValueError(f"Phase 4 transfer quantile is outside (0, 1): {quantile}")
    return quantile
