"""Unit tests for the Phase 6 documented reward. No sensitivity study is claimed."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from app.simulation.citylearn_adapter.reward import (
    DEFAULT_REWARD_WEIGHTS,
    REWARD_WEIGHT_STATUS,
    DocumentedWeightedReward,
    reward_documentation,
)

ROOT = Path(__file__).resolve().parents[3]


def _observation(
    *,
    indoor_temp: float = 25.0,
    setpoint: float = 22.0,
    energy_kwh: float = 1.0,
    price: float = 0.04,
    carbon: float = 0.2,
    humidity: float = 40.0,
) -> dict[str, float]:
    return {
        "heating_demand": 0.0,
        "cooling_demand": 1.0,
        "hvac_mode": 1,
        "indoor_dry_bulb_temperature": indoor_temp,
        "indoor_dry_bulb_temperature_cooling_set_point": setpoint,
        "indoor_dry_bulb_temperature_heating_set_point": 20.0,
        "comfort_band": 1.0,
        "net_electricity_consumption": energy_kwh,
        "electricity_pricing": price,
        "carbon_intensity": carbon,
        "indoor_relative_humidity": humidity,
    }


def _reward(**kwargs: object) -> DocumentedWeightedReward:
    reward = DocumentedWeightedReward(None, **kwargs)
    reward.env_metadata = {"central_agent": False}
    return reward


def test_default_weights_are_labeled_as_not_a_sensitivity_study() -> None:
    documented = reward_documentation()
    assert documented["status"] == REWARD_WEIGHT_STATUS
    assert documented["sensitivity_study"] is False
    assert documented["ashrae_rows_merged_with_citylearn"] is False
    assert documented["humidity_in_reward"] is False
    assert documented["weights"] == DEFAULT_REWARD_WEIGHTS
    assert documented["weights"]["energy"] == 1.0
    assert documented["weights"]["discomfort"] == 1.0
    assert documented["weights"]["cost"] == 0.0
    assert documented["weights"]["carbon"] == 0.0
    assert documented["weights"]["peak"] == 0.0

    config = yaml.safe_load((ROOT / "configs" / "experiment_defaults.yaml").read_text(encoding="utf-8"))
    assert config["reward_weights"]["status"] == REWARD_WEIGHT_STATUS
    assert config["reward_weights"]["sensitivity_study"] is False
    assert config["reward_weights"]["energy"] == 1.0
    assert config["reward_weights"]["discomfort"] == 1.0


def test_unimplemented_weights_are_rejected() -> None:
    with pytest.raises(ValueError, match="peak"):
        _reward(weights={**DEFAULT_REWARD_WEIGHTS, "peak": 1.0})
    with pytest.raises(ValueError, match="constraint_violation"):
        _reward(weights={**DEFAULT_REWARD_WEIGHTS, "constraint_violation": 1.0})


def test_electricity_and_comfort_both_enter_the_scalar() -> None:
    baseline = _reward()
    mild = baseline.calculate([_observation(indoor_temp=22.0, energy_kwh=1.0)])[0]
    hot = baseline.calculate([_observation(indoor_temp=26.0, energy_kwh=1.0)])[0]
    thirsty = baseline.calculate([_observation(indoor_temp=22.0, energy_kwh=4.0)])[0]
    assert hot < mild
    assert thirsty < mild


def test_humidity_and_price_do_not_change_the_default_scalar() -> None:
    reward = _reward()
    dry = reward.calculate([_observation(humidity=20.0, price=0.01)])[0]
    humid = reward.calculate([_observation(humidity=90.0, price=0.20)])[0]
    assert dry == pytest.approx(humid)


def test_cost_weight_uses_price_when_explicitly_set() -> None:
    reward = _reward(weights={**DEFAULT_REWARD_WEIGHTS, "cost": 1.0})
    cheap = reward.calculate([_observation(price=0.01, energy_kwh=2.0)])[0]
    expensive = reward.calculate([_observation(price=0.20, energy_kwh=2.0)])[0]
    assert expensive < cheap


def test_central_agent_sums_building_rewards() -> None:
    reward = _reward()
    reward.env_metadata = {"central_agent": True}
    per_building = reward.calculate(
        [
            _observation(energy_kwh=1.0, indoor_temp=22.0),
            _observation(energy_kwh=2.0, indoor_temp=22.0),
        ]
    )
    assert len(per_building) == 1
    reward.env_metadata = {"central_agent": False}
    separate = reward.calculate(
        [
            _observation(energy_kwh=1.0, indoor_temp=22.0),
            _observation(energy_kwh=2.0, indoor_temp=22.0),
        ]
    )
    assert len(separate) == 2
    assert per_building[0] == pytest.approx(sum(separate))


def test_reward_module_states_ashrae_rows_must_not_be_merged() -> None:
    text = Path(DocumentedWeightedReward.__module__.replace(".", "/") + ".py")
    # Module path is package-relative; read the source next to the installed app tree.
    source = Path(__file__).resolve().parents[2] / "app" / "simulation" / "citylearn_adapter" / "reward.py"
    assert source.is_file()
    body = source.read_text(encoding="utf-8").lower()
    assert "must not be row-merged" in body
    assert "not a sensitivity study" in body
    assert text.name == "reward.py"
