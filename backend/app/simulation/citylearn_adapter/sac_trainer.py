"""Independent and central SAC trainers using CityLearn 3.5 ``SAC``.

``citylearn.agents.sac.SAC`` with ``central_agent=False`` keeps one actor-critic
per building. That is independent SAC. ``central_agent=True`` is the single-agent
controller. Neither is MAPPO. CityLearn 3.5.0 does not ship a MAPPO class.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import torch
from citylearn.agents.sac import SAC

from app.simulation.citylearn_adapter.env_factory import create_citylearn_env
from app.simulation.citylearn_adapter.reward import DocumentedWeightedReward, reward_documentation

CITYLEARN_SAC_CLASS = "citylearn.agents.sac.SAC"
REWARD_FUNCTION_KWARGS = {
    "comfort_band": 1.0,
    "lower_exponent": 2.0,
    "higher_exponent": 3.0,
}


def sac_hyperparameters(episode_steps: int) -> dict[str, Any]:
    """Schedule that fits the live episode length.

    CityLearn refuses an explicit schedule that cannot standardize the replay
    buffer before exploration ends, so the batch and exploration cutoff shrink
    with the episode instead of assuming the schema's 2928-step warmup.
    """
    steps = max(int(episode_steps), 2)
    batch_size = min(64, max(2, steps // 4))
    explore_end = min(steps - 1, max(batch_size, steps // 3))
    if explore_end + 1 < batch_size:
        explore_end = batch_size - 1
    return {
        "hidden_dimension": [64, 64],
        "batch_size": int(batch_size),
        "standardize_start_time_step": int(batch_size),
        "end_exploration_time_step": int(explore_end),
        "replay_buffer_capacity": int(max(20000, batch_size)),
        "update_per_time_step": 1,
        "lr": 3e-4,
    }


def train_citylearn_sac(
    schema_path: str | Path,
    *,
    central_agent: bool,
    seed: int,
    episodes: int,
    simulation_end_time_step: int | None = None,
) -> tuple[SAC, dict[str, Any]]:
    """Train CityLearn SAC and return the agent plus a JSON-safe summary."""
    if episodes < 1:
        raise ValueError("episodes must be >= 1")
    env, metadata, _compat = create_citylearn_env(
        schema_path,
        central_agent=central_agent,
        simulation_end_time_step=simulation_end_time_step,
        random_seed=seed,
        reward_function=DocumentedWeightedReward,
        reward_function_kwargs=dict(REWARD_FUNCTION_KWARGS),
    )
    hyper = sac_hyperparameters(int(env.time_steps))
    agent = SAC(env, **hyper)
    episode_returns: list[float] = []
    for episode_index in range(episodes):
        observations, _info = env.reset()
        terminated = False
        truncated = False
        total = 0.0
        while not (terminated or truncated):
            actions = agent.predict(observations, deterministic=False)
            next_observations, rewards, terminated, truncated, _info = env.step(actions)
            agent.update(
                observations,
                actions,
                rewards,
                next_observations,
                terminated=terminated,
                truncated=truncated,
            )
            total += float(sum(float(reward) for reward in rewards))
            observations = next_observations
        episode_returns.append(total)
        print(
            f"sac episode {episode_index + 1}/{episodes} "
            f"central_agent={central_agent} return={total:.3f}",
            flush=True,
        )

    algorithm = "central_sac" if central_agent else "independent_sac"
    summary = {
        "algorithm": algorithm,
        "citylearn_class": CITYLEARN_SAC_CLASS,
        "central_agent": central_agent,
        "seed": seed,
        "episodes": episodes,
        "episode_returns": episode_returns,
        "mean_episode_return": float(np.mean(episode_returns)),
        "final_episode_return": float(episode_returns[-1]),
        "window_timesteps": int(env.time_steps),
        "hyperparameters": hyper,
        "reward": reward_documentation(),
        "building_class": metadata.building_class,
        "action_names": list(metadata.action_names[0]),
        "dataset_name": metadata.dataset_name,
        "mappo": "not run",
    }
    return agent, summary


def save_sac_checkpoint(agent: SAC, path: str | Path, summary: dict[str, Any]) -> None:
    """Save policy weights and normalization stats. The env is not serialized."""
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "metadata": {
                "algorithm": summary["algorithm"],
                "central_agent": summary["central_agent"],
                "seed": summary["seed"],
                "hyperparameters": summary["hyperparameters"],
                "dataset_name": summary["dataset_name"],
                "action_names": summary["action_names"],
            },
            "norm_mean": [_array_or_none(value) for value in agent.norm_mean],
            "norm_std": [_array_or_none(value) for value in agent.norm_std],
            "policy_state_dicts": [net.state_dict() for net in agent.policy_net],
        },
        destination,
    )


def load_sac_checkpoint(
    path: str | Path,
    schema_path: str | Path,
    *,
    simulation_end_time_step: int | None = None,
) -> SAC:
    """Rebuild a SAC agent on a fresh env and load the saved policy."""
    payload = torch.load(Path(path), map_location="cpu", weights_only=False)
    metadata = payload["metadata"]
    hyper = dict(metadata["hyperparameters"])
    env, _info, _compat = create_citylearn_env(
        schema_path,
        central_agent=bool(metadata["central_agent"]),
        simulation_end_time_step=simulation_end_time_step,
        random_seed=int(metadata["seed"]),
        reward_function=DocumentedWeightedReward,
        reward_function_kwargs=dict(REWARD_FUNCTION_KWARGS),
    )
    agent = SAC(env, **hyper)
    for net, state in zip(agent.policy_net, payload["policy_state_dicts"], strict=True):
        net.load_state_dict(state)
    agent.norm_mean = [_restore_array(value) for value in payload["norm_mean"]]
    agent.norm_std = [_restore_array(value) for value in payload["norm_std"]]
    if any(value is None for value in agent.norm_mean):
        raise RuntimeError("SAC checkpoint has no observation normalization; training did not standardize.")
    return agent


def _array_or_none(value: Any) -> list[float] | None:
    if value is None:
        return None
    return np.asarray(value, dtype=float).tolist()


def _restore_array(value: list[float] | None) -> np.ndarray | None:
    if value is None:
        return None
    return np.asarray(value, dtype=float)
