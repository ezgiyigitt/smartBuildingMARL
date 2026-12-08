"""Observation and actuator disturbances for Phase 7 robustness runs.

Phase 5 smoke-tested ``ObservationDisturbanceWrapper`` and ``ObservationSanitizer``.
Phase 7 composes named, documented disturbances:

* Gaussian noise on selected physical observations (not a single std on every channel).
* Missing observations (NaN) followed by last-observation-carried-forward imputation.
* A cooling-actuator fault that scales the executed ``cooling_device`` command.

KPIs stay on the simulated plant. The controller sees the disturbed observation.
"""

from __future__ import annotations

from typing import Sequence

import numpy as np


class ObservationDisturbanceWrapper:
    """Wrapper stub for injecting synthetic sensor noise or observation dropouts.

    Full robustness and domain randomization suites are reserved for Phase 7.
    """

    def __init__(
        self,
        noise_std: float = 0.0,
        dropout_prob: float = 0.0,
        seed: int = 0,
    ) -> None:
        self.noise_std = noise_std
        self.dropout_prob = dropout_prob
        self.rng = np.random.default_rng(seed)

    def apply(self, observations: Sequence[Sequence[float]]) -> list[list[float]]:
        disturbed: list[list[float]] = []
        for b_obs in observations:
            obs_arr = np.asarray(b_obs, dtype=float).copy()

            # Additive Gaussian noise
            if self.noise_std > 0.0:
                noise = self.rng.normal(0.0, self.noise_std, size=obs_arr.shape)
                obs_arr += noise

            # Missing observation / sensor dropout (represented by NaN)
            if self.dropout_prob > 0.0:
                mask = self.rng.random(size=obs_arr.shape) < self.dropout_prob
                obs_arr[mask] = np.nan

            disturbed.append([float(x) for x in obs_arr])
        return disturbed


class ObservationSanitizer:
    """Replace missing observations.

    ``mode="constant"`` is the Phase 5 smoke-test fallback.
    ``mode="locf"`` carries forward the last finite value and uses
    ``fallback_value`` only before any finite value has been seen.
    """

    def __init__(self, fallback_value: float = 0.0, mode: str = "constant") -> None:
        if mode not in {"constant", "locf"}:
            raise ValueError("mode must be 'constant' or 'locf'")
        self.fallback_value = fallback_value
        self.mode = mode
        self._last: list[list[float | None]] | None = None
        self.imputed_count = 0

    def reset(self) -> None:
        self._last = None
        self.imputed_count = 0

    def sanitize(self, observations: Sequence[Sequence[float]]) -> list[list[float]]:
        if self.mode == "constant":
            return [
                [self.fallback_value if _is_missing(x) else float(x) for x in b_obs]
                for b_obs in observations
            ]

        if self._last is None or len(self._last) != len(observations):
            self._last = [[None] * len(b_obs) for b_obs in observations]

        sanitized: list[list[float]] = []
        for b_idx, b_obs in enumerate(observations):
            if len(self._last[b_idx]) != len(b_obs):
                self._last[b_idx] = [None] * len(b_obs)
            row: list[float] = []
            for i, value in enumerate(b_obs):
                if _is_missing(value):
                    previous = self._last[b_idx][i]
                    filled = self.fallback_value if previous is None else float(previous)
                    row.append(filled)
                    self.imputed_count += 1
                else:
                    row.append(float(value))
            self._last[b_idx] = [float(x) for x in row]
            sanitized.append(row)
        return sanitized


def _is_missing(value: object) -> bool:
    if value is None:
        return True
    try:
        return bool(np.isnan(float(value)))
    except (TypeError, ValueError):
        return False


# Documented sensor scales for citylearn_challenge_2023_phase_1 observations.
# A single std on all 29 channels would scramble hour and day_type, so noise is
# restricted to named physical channels.
OBSERVATION_NOISE_STD: dict[str, float] = {
    "indoor_dry_bulb_temperature": 0.5,
    "outdoor_dry_bulb_temperature": 0.5,
    "outdoor_dry_bulb_temperature_predicted_1": 0.5,
    "outdoor_dry_bulb_temperature_predicted_2": 0.5,
    "outdoor_dry_bulb_temperature_predicted_3": 0.5,
    "electricity_pricing": 0.005,
    "electricity_pricing_predicted_1": 0.005,
    "electricity_pricing_predicted_2": 0.005,
    "electricity_pricing_predicted_3": 0.005,
    "electrical_storage_soc": 0.05,
    "dhw_storage_soc": 0.05,
    "occupant_count": 0.5,
}

MISSING_OBSERVATION_CHANNELS: tuple[str, ...] = (
    "indoor_dry_bulb_temperature",
    "outdoor_dry_bulb_temperature",
    "electricity_pricing",
    "electrical_storage_soc",
    "occupant_count",
)

MISSING_OBSERVATION_PROBABILITY = 0.15
COOLING_ACTUATOR_FAULT_SCALE = 0.5


class SimulationDisturbance:
    """One named disturbance applied around a controller.

    Observation noise and missing values affect only the vector passed to the
    controller. The cooling-actuator fault scales the executed ``cooling_device``
    command. Storage actions are unchanged. This is not a formal robustness
    certificate.
    """

    def __init__(
        self,
        name: str,
        *,
        seed: int,
        noise_std_by_observation: dict[str, float] | None = None,
        dropout_prob: float = 0.0,
        dropout_observations: tuple[str, ...] = (),
        cooling_action_scale: float = 1.0,
        impute: bool = True,
    ) -> None:
        self.name = name
        self.seed = seed
        self.noise_std_by_observation = dict(noise_std_by_observation or {})
        self.dropout_prob = float(dropout_prob)
        self.dropout_observations = tuple(dropout_observations)
        self.cooling_action_scale = float(cooling_action_scale)
        self.impute = impute
        self.rng = np.random.default_rng(seed)
        self.sanitizer = ObservationSanitizer(fallback_value=0.0, mode="locf")
        self.noise_applications = 0
        self.dropout_count = 0
        self.cooling_actions_scaled = 0

    def reset(self) -> None:
        self.rng = np.random.default_rng(self.seed)
        self.sanitizer.reset()
        self.noise_applications = 0
        self.dropout_count = 0
        self.cooling_actions_scaled = 0

    def transform_observations(
        self,
        observations: Sequence[Sequence[float]],
        observation_names: Sequence[Sequence[str]],
    ) -> list[list[float]]:
        disturbed: list[list[float]] = []
        for b_obs, names in zip(observations, observation_names, strict=True):
            arr = np.asarray(b_obs, dtype=float).copy()
            index = {name: i for i, name in enumerate(names)}
            for name, std in self.noise_std_by_observation.items():
                if std > 0.0 and name in index:
                    arr[index[name]] += float(self.rng.normal(0.0, std))
                    self.noise_applications += 1
            if self.dropout_prob > 0.0:
                for name in self.dropout_observations:
                    if name in index and float(self.rng.random()) < self.dropout_prob:
                        arr[index[name]] = np.nan
                        self.dropout_count += 1
            disturbed.append([float(x) for x in arr])
        if self.impute and self.dropout_prob > 0.0:
            return self.sanitizer.sanitize(disturbed)
        return disturbed

    def transform_actions(
        self,
        actions: Sequence[Sequence[float]],
        action_names: Sequence[Sequence[str]],
    ) -> list[list[float]]:
        if self.cooling_action_scale == 1.0:
            return [[float(a) for a in row] for row in actions]
        scaled: list[list[float]] = []
        for acts, names in zip(actions, action_names, strict=True):
            row: list[float] = []
            for action, name in zip(acts, names, strict=True):
                if name == "cooling_device":
                    row.append(float(action) * self.cooling_action_scale)
                    self.cooling_actions_scaled += 1
                else:
                    row.append(float(action))
            scaled.append(row)
        return scaled

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "seed": self.seed,
            "noise_std_by_observation": self.noise_std_by_observation,
            "dropout_prob": self.dropout_prob,
            "dropout_observations": list(self.dropout_observations),
            "cooling_action_scale": self.cooling_action_scale,
            "imputation": "locf_fallback_0" if self.impute else "none",
            "noise_applications": self.noise_applications,
            "dropout_count": self.dropout_count,
            "imputed_count": self.sanitizer.imputed_count,
            "cooling_actions_scaled": self.cooling_actions_scaled,
            "formal_robustness_certificate": False,
        }


def observation_noise(seed: int) -> SimulationDisturbance:
    """Additive Gaussian noise on documented sensor channels."""
    return SimulationDisturbance(
        "observation_noise",
        seed=seed,
        noise_std_by_observation=dict(OBSERVATION_NOISE_STD),
        impute=False,
    )


def missing_observations(seed: int) -> SimulationDisturbance:
    """Random NaNs on selected channels, then last-observation carry-forward."""
    return SimulationDisturbance(
        "missing_observations",
        seed=seed,
        dropout_prob=MISSING_OBSERVATION_PROBABILITY,
        dropout_observations=MISSING_OBSERVATION_CHANNELS,
        impute=True,
    )


def cooling_actuator_fault(seed: int) -> SimulationDisturbance:
    """Execute half of the commanded cooling. Storage actions are unchanged."""
    return SimulationDisturbance(
        "cooling_actuator_fault",
        seed=seed,
        cooling_action_scale=COOLING_ACTUATOR_FAULT_SCALE,
        impute=False,
    )


def phase7_disturbances(seed: int) -> list[SimulationDisturbance]:
    return [
        observation_noise(seed),
        missing_observations(seed),
        cooling_actuator_fault(seed),
    ]
