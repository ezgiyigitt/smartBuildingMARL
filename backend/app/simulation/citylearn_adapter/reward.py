"""Documented scalar reward for Phase 6.

This is a simple default, not a sensitivity study. The scalar is the sum of:

* CityLearn's non-negative grid-electricity penalty (kWh), and
* ``citylearn.reward_function.ComfortReward`` (setpoint deviation on the schema
  band and exponents).

Cost, carbon, peak, and an extra constraint term stay at weight 0 unless a
caller sets cost or carbon. Peak and constraint weights cannot be set above 0
because those terms are not implemented. Cost and carbon remain CityLearn KPIs
even when their reward weights are 0.

The discomfort term is CityLearn setpoint error. It is not an ASHRAE thermal
sensation vote. ASHRAE occupant rows must not be row-merged with CityLearn
timesteps. Indoor relative humidity is not a reward input and is not a
dynamically controlled state.
"""

from __future__ import annotations

from typing import Any, Mapping

from citylearn.reward_function import ComfortReward, RewardFunction

REWARD_WEIGHT_STATUS = "documented_default_not_a_sensitivity_study"

# Equal-weight sum of grid kWh and schema ComfortReward. Not tuned.
DEFAULT_REWARD_WEIGHTS: dict[str, float] = {
    "energy": 1.0,
    "cost": 0.0,
    "carbon": 0.0,
    "discomfort": 1.0,
    "peak": 0.0,
    "constraint_violation": 0.0,
}

# Schema citylearn_challenge_2023_phase_1 reward_function attributes.
SCHEMA_COMFORT_BAND = 1.0
SCHEMA_LOWER_EXPONENT = 2.0
SCHEMA_HIGHER_EXPONENT = 3.0

_UNIMPLEMENTED_WEIGHTS = ("peak", "constraint_violation")


def reward_documentation() -> dict[str, Any]:
    """JSON-serializable description of the default reward."""
    return {
        "status": REWARD_WEIGHT_STATUS,
        "weights": dict(DEFAULT_REWARD_WEIGHTS),
        "comfort_band": SCHEMA_COMFORT_BAND,
        "lower_exponent": SCHEMA_LOWER_EXPONENT,
        "higher_exponent": SCHEMA_HIGHER_EXPONENT,
        "discomfort_definition": (
            "citylearn.reward_function.ComfortReward setpoint deviation. "
            "Not an ASHRAE TSV and not a comfort vote inside the simulator."
        ),
        "humidity_in_reward": False,
        "ashrae_rows_merged_with_citylearn": False,
        "sensitivity_study": False,
        "note": (
            "Weights were not selected by a sensitivity study. "
            "Cost, carbon, peak, and constraint_violation stay at 0 in the "
            "scalar; cost and carbon are still logged as CityLearn KPIs."
        ),
    }


class DocumentedWeightedReward(RewardFunction):
    """Equal-weight electricity plus ComfortReward. Not a sensitivity study."""

    def __init__(
        self,
        env_metadata: Mapping[str, Any] | None,
        comfort_band: float = SCHEMA_COMFORT_BAND,
        lower_exponent: float = SCHEMA_LOWER_EXPONENT,
        higher_exponent: float = SCHEMA_HIGHER_EXPONENT,
        weights: Mapping[str, float] | None = None,
        **kwargs: Any,
    ) -> None:
        self._comfort: ComfortReward | None = None
        super().__init__(env_metadata, **kwargs)
        self.weights = dict(DEFAULT_REWARD_WEIGHTS if weights is None else weights)
        self._comfort = ComfortReward(
            self._comfort_metadata(env_metadata),
            band=comfort_band,
            lower_exponent=lower_exponent,
            higher_exponent=higher_exponent,
        )

    @property
    def weights(self) -> dict[str, float]:
        return self._weights

    @weights.setter
    def weights(self, weights: Mapping[str, float]) -> None:
        merged = dict(DEFAULT_REWARD_WEIGHTS)
        merged.update({str(k): float(v) for k, v in weights.items()})
        unknown = set(merged) - set(DEFAULT_REWARD_WEIGHTS)
        if unknown:
            raise ValueError(f"Unknown reward weights: {sorted(unknown)}")
        for name in _UNIMPLEMENTED_WEIGHTS:
            if merged[name] != 0.0:
                raise ValueError(
                    f"Reward weight '{name}' is not implemented. Leave it at 0. "
                    "This default is not a sensitivity study."
                )
        self._weights = merged

    @RewardFunction.env_metadata.setter
    def env_metadata(self, env_metadata: Mapping[str, Any] | None) -> None:
        RewardFunction.env_metadata.fset(self, env_metadata)
        comfort = getattr(self, "_comfort", None)
        if comfort is not None:
            comfort.env_metadata = self._comfort_metadata(env_metadata)

    def calculate(self, observations: list[Mapping[str, Any]]) -> list[float]:
        if self._comfort is None:
            raise RuntimeError("ComfortReward was not initialized.")
        comfort_rewards = self._comfort.calculate(list(observations))
        weights = self._weights
        combined: list[float] = []
        for observation, comfort_reward in zip(observations, comfort_rewards, strict=True):
            energy_kwh = max(float(observation.get("net_electricity_consumption", 0.0)), 0.0)
            price = float(observation.get("electricity_pricing", 0.0))
            carbon = float(observation.get("carbon_intensity", 0.0))
            # Humidity is intentionally unread. ASHRAE rows are not an input.
            reward = (
                -weights["energy"] * energy_kwh
                - weights["cost"] * price * energy_kwh
                - weights["carbon"] * carbon * energy_kwh
                + weights["discomfort"] * float(comfort_reward)
            )
            combined.append(float(reward))

        if self.central_agent:
            return [float(sum(combined))]
        return combined

    def get_required_observation_names(self) -> tuple[str, ...]:
        comfort_names = self._comfort.get_required_observation_names() if self._comfort else ()
        extra = ("net_electricity_consumption", "electricity_pricing", "carbon_intensity")
        return tuple(dict.fromkeys((*tuple(comfort_names or ()), *extra)))

    @staticmethod
    def _comfort_metadata(env_metadata: Mapping[str, Any] | None) -> dict[str, Any] | None:
        """Per-building ComfortReward; this class does the central-agent sum."""
        if not env_metadata:
            return None
        copied = dict(env_metadata)
        copied["central_agent"] = False
        return copied
