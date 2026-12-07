"""Parameter-sharing CTDE PPO.

CityLearn 3.5.0 ships SAC and MARLISA. It does not ship MAPPO. This module is a
clipped-surrogate PPO with one shared actor and one centralized critic. It is a
CTDE PPO variant, not the Yu et al. MAPPO algorithm, and it must not be reported
as MAPPO.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn

from app.simulation.citylearn_adapter.env_factory import create_citylearn_env
from app.simulation.citylearn_adapter.reward import DocumentedWeightedReward, reward_documentation

ALGORITHM_NAME = "parameter_sharing_ctde_ppo"
MAPPO_STATUS = "not run"
MAPPO_REASON = (
    "CityLearn 3.5.0 exposes citylearn.agents.sac.SAC and citylearn.agents.marlisa.MARLISA, "
    "not MAPPO. This controller is a clipped-surrogate PPO with a shared actor and a "
    "centralized value function. It is not recorded as MAPPO."
)
REWARD_FUNCTION_KWARGS = {
    "comfort_band": 1.0,
    "lower_exponent": 2.0,
    "higher_exponent": 3.0,
}


class RunningMeanStd:
    """Observation normalizer. Frozen at evaluation time."""

    def __init__(self, shape: int) -> None:
        self.mean = np.zeros(shape, dtype=np.float64)
        self.var = np.ones(shape, dtype=np.float64)
        self.count = 1e-4

    def update(self, batch: np.ndarray) -> None:
        batch = np.asarray(batch, dtype=np.float64)
        if batch.ndim == 1:
            batch = batch.reshape(1, -1)
        batch_mean = batch.mean(axis=0)
        batch_var = batch.var(axis=0)
        batch_count = batch.shape[0]
        delta = batch_mean - self.mean
        total = self.count + batch_count
        new_mean = self.mean + delta * batch_count / total
        m_a = self.var * self.count
        m_b = batch_var * batch_count
        m2 = m_a + m_b + np.square(delta) * self.count * batch_count / total
        self.mean = new_mean
        self.var = m2 / total
        self.count = total

    def normalize(self, batch: np.ndarray) -> np.ndarray:
        batch = np.asarray(batch, dtype=np.float64)
        scaled = (batch - self.mean) / np.sqrt(self.var + 1e-8)
        return np.clip(scaled, -5.0, 5.0)


class _Actor(nn.Module):
    def __init__(self, obs_dim: int, act_dim: int, hidden_size: int, low: torch.Tensor, high: torch.Tensor) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(obs_dim, hidden_size),
            nn.Tanh(),
            nn.Linear(hidden_size, hidden_size),
            nn.Tanh(),
        )
        self.mean_head = nn.Linear(hidden_size, act_dim)
        self.log_std = nn.Parameter(torch.zeros(act_dim))
        self.register_buffer("low", low)
        self.register_buffer("high", high)

    def _mean_std(self, obs: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        hidden = self.net(obs)
        mean = self.mean_head(hidden)
        std = self.log_std.clamp(-2.0, 1.0).exp().expand_as(mean)
        return mean, std

    def sample(self, obs: torch.Tensor, deterministic: bool) -> tuple[torch.Tensor, torch.Tensor]:
        mean, std = self._mean_std(obs)
        if deterministic:
            raw = mean
        else:
            raw = mean + std * torch.randn_like(mean)
        return self._squash(raw, mean, std)

    def log_prob(self, obs: torch.Tensor, action: torch.Tensor) -> torch.Tensor:
        mean, std = self._mean_std(obs)
        span = (self.high - self.low).clamp_min(1e-6)
        unit = (2.0 * (action - self.low) / span - 1.0).clamp(-1.0 + 1e-6, 1.0 - 1e-6)
        raw = torch.atanh(unit)
        _action, log_prob = self._squash(raw, mean, std)
        return log_prob

    def _squash(
        self,
        raw: torch.Tensor,
        mean: torch.Tensor,
        std: torch.Tensor,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        squashed = torch.tanh(raw)
        span = (self.high - self.low).clamp_min(1e-6)
        action = self.low + (squashed + 1.0) * 0.5 * span
        var = std.pow(2)
        log_prob = -0.5 * ((raw - mean).pow(2) / var + torch.log(var) + math.log(2.0 * math.pi))
        log_prob = log_prob - torch.log(1.0 - squashed.pow(2) + 1e-6)
        log_prob = log_prob.sum(dim=-1)
        log_prob = log_prob - torch.log(span * 0.5).sum()
        return action, log_prob


class _Critic(nn.Module):
    def __init__(self, input_dim: int, hidden_size: int) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, hidden_size),
            nn.Tanh(),
            nn.Linear(hidden_size, hidden_size),
            nn.Tanh(),
            nn.Linear(hidden_size, 1),
        )

    def forward(self, obs: torch.Tensor) -> torch.Tensor:
        return self.net(obs).squeeze(-1)


class CTDEPPOPolicy:
    """Shared actor plus centralized critic. Evaluation does not update the normalizer."""

    def __init__(
        self,
        obs_dim: int,
        act_dim: int,
        n_buildings: int,
        low: np.ndarray,
        high: np.ndarray,
        hidden_size: int = 64,
        gamma: float = 0.99,
        gae_lambda: float = 0.95,
        clip_eps: float = 0.2,
        lr: float = 3e-4,
        epochs: int = 4,
        entropy_coef: float = 0.01,
        value_coef: float = 0.5,
        max_grad_norm: float = 0.5,
    ) -> None:
        self.obs_dim = obs_dim
        self.act_dim = act_dim
        self.n_buildings = n_buildings
        self.gamma = gamma
        self.gae_lambda = gae_lambda
        self.clip_eps = clip_eps
        self.epochs = epochs
        self.entropy_coef = entropy_coef
        self.value_coef = value_coef
        self.max_grad_norm = max_grad_norm
        self.rms = RunningMeanStd(obs_dim)
        low_t = torch.tensor(low, dtype=torch.float32)
        high_t = torch.tensor(high, dtype=torch.float32)
        self.actor = _Actor(obs_dim, act_dim, hidden_size, low_t, high_t)
        self.critic = _Critic(obs_dim * n_buildings, hidden_size)
        self.optimizer = torch.optim.Adam(
            list(self.actor.parameters()) + list(self.critic.parameters()),
            lr=lr,
        )
        self.hidden_size = hidden_size
        self.lr = lr

    def act(self, observations: np.ndarray, deterministic: bool) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return actions, log-probs, and the normalized observations that produced them."""
        raw = np.nan_to_num(np.asarray(observations, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
        if not deterministic:
            self.rms.update(raw)
        normalized = self.rms.normalize(raw).astype(np.float32)
        obs_t = torch.tensor(normalized, dtype=torch.float32)
        with torch.no_grad():
            action_t, logp_t = self.actor.sample(obs_t, deterministic=deterministic)
        return action_t.numpy(), logp_t.numpy(), normalized

    def value(self, normalized_obs: np.ndarray) -> float:
        flat = torch.tensor(normalized_obs.reshape(1, -1), dtype=torch.float32)
        with torch.no_grad():
            return float(self.critic(flat).item())

    def update(
        self,
        normalized_obs: np.ndarray,
        actions: np.ndarray,
        old_logp: np.ndarray,
        advantages: np.ndarray,
        returns: np.ndarray,
    ) -> None:
        """One PPO update. Arrays are shaped [T, n_buildings, ...]."""
        t_steps, n_buildings, _obs = normalized_obs.shape
        obs_t = torch.tensor(normalized_obs, dtype=torch.float32)
        act_t = torch.tensor(actions, dtype=torch.float32)
        old_logp_t = torch.tensor(old_logp, dtype=torch.float32)
        adv_t = torch.tensor(np.repeat(advantages, n_buildings), dtype=torch.float32)
        adv_t = (adv_t - adv_t.mean()) / (adv_t.std() + 1e-8)
        ret_t = torch.tensor(returns, dtype=torch.float32)
        global_obs = obs_t.reshape(t_steps, -1)
        flat_obs = obs_t.reshape(t_steps * n_buildings, -1)
        flat_act = act_t.reshape(t_steps * n_buildings, -1)
        flat_old = old_logp_t.reshape(-1)

        for _epoch in range(self.epochs):
            new_logp = self.actor.log_prob(flat_obs, flat_act)
            ratio = torch.exp(new_logp - flat_old)
            surr1 = ratio * adv_t
            surr2 = torch.clamp(ratio, 1.0 - self.clip_eps, 1.0 + self.clip_eps) * adv_t
            policy_loss = -torch.min(surr1, surr2).mean()
            values = self.critic(global_obs)
            value_loss = (values - ret_t).pow(2).mean()
            entropy = (-new_logp).mean()
            loss = policy_loss + self.value_coef * value_loss - self.entropy_coef * entropy
            self.optimizer.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(
                list(self.actor.parameters()) + list(self.critic.parameters()),
                self.max_grad_norm,
            )
            self.optimizer.step()

    def hyperparameters(self) -> dict[str, Any]:
        return {
            "hidden_size": self.hidden_size,
            "gamma": self.gamma,
            "gae_lambda": self.gae_lambda,
            "clip_eps": self.clip_eps,
            "lr": self.lr,
            "epochs": self.epochs,
            "entropy_coef": self.entropy_coef,
            "value_coef": self.value_coef,
            "max_grad_norm": self.max_grad_norm,
        }


def train_ctde_ppo(
    schema_path: str | Path,
    *,
    seed: int,
    episodes: int,
    simulation_end_time_step: int | None = None,
) -> tuple[CTDEPPOPolicy, dict[str, Any]]:
    """Train the CTDE PPO variant on the decentralized 2023 phase-1 schema."""
    if episodes < 1:
        raise ValueError("episodes must be >= 1")
    torch.manual_seed(seed)
    np.random.seed(seed)
    env, metadata, _compat = create_citylearn_env(
        schema_path,
        central_agent=False,
        simulation_end_time_step=simulation_end_time_step,
        random_seed=seed,
        reward_function=DocumentedWeightedReward,
        reward_function_kwargs=dict(REWARD_FUNCTION_KWARGS),
    )
    action_names = list(metadata.action_names[0])
    if "cooling_device" not in action_names:
        raise RuntimeError("cooling_device missing at runtime. Do not attach comfort logic.")
    if any(list(names) != action_names for names in metadata.action_names):
        raise RuntimeError("Parameter sharing requires identical per-building action names.")
    obs_dim = len(metadata.observation_names[0])
    low = np.asarray(env.buildings[0].action_space.low, dtype=np.float32)
    high = np.asarray(env.buildings[0].action_space.high, dtype=np.float32)
    policy = CTDEPPOPolicy(
        obs_dim=obs_dim,
        act_dim=len(action_names),
        n_buildings=metadata.n_buildings,
        low=low,
        high=high,
    )
    episode_returns: list[float] = []
    for episode_index in range(episodes):
        episode_return = _rollout_and_update(env, policy)
        episode_returns.append(episode_return)
        print(
            f"ctde_ppo episode {episode_index + 1}/{episodes} return={episode_return:.3f}",
            flush=True,
        )

    summary = {
        "algorithm": ALGORITHM_NAME,
        "mappo": MAPPO_STATUS,
        "mappo_reason": MAPPO_REASON,
        "central_agent": False,
        "seed": seed,
        "episodes": episodes,
        "episode_returns": episode_returns,
        "mean_episode_return": float(np.mean(episode_returns)),
        "final_episode_return": float(episode_returns[-1]),
        "window_timesteps": int(env.time_steps),
        "hyperparameters": policy.hyperparameters(),
        "reward": reward_documentation(),
        "building_class": metadata.building_class,
        "action_names": action_names,
        "dataset_name": metadata.dataset_name,
        "team_reward": "sum of per-building documented rewards",
    }
    return policy, summary


def _rollout_and_update(env: Any, policy: CTDEPPOPolicy) -> float:
    observations, _info = env.reset()
    terminated = False
    truncated = False
    norm_steps: list[np.ndarray] = []
    action_steps: list[np.ndarray] = []
    logp_steps: list[np.ndarray] = []
    rewards: list[float] = []
    values: list[float] = []
    total = 0.0
    while not (terminated or truncated):
        actions, logp, normalized = policy.act(observations, deterministic=False)
        values.append(policy.value(normalized))
        next_observations, reward_list, terminated, truncated, _info = env.step(actions.tolist())
        team_reward = float(sum(float(reward) for reward in reward_list))
        total += team_reward
        norm_steps.append(normalized)
        action_steps.append(actions)
        logp_steps.append(logp)
        rewards.append(team_reward)
        observations = next_observations

    bootstrap = 0.0
    if not terminated:
        _actions, _logp, next_norm = policy.act(observations, deterministic=True)
        bootstrap = policy.value(next_norm)
    advantages, returns = _gae(rewards, values, bootstrap, policy.gamma, policy.gae_lambda, terminated)
    policy.update(
        np.stack(norm_steps),
        np.stack(action_steps),
        np.stack(logp_steps),
        np.asarray(advantages, dtype=np.float32),
        np.asarray(returns, dtype=np.float32),
    )
    return total


def _gae(
    rewards: list[float],
    values: list[float],
    bootstrap: float,
    gamma: float,
    gae_lambda: float,
    terminated: bool,
) -> tuple[list[float], list[float]]:
    advantages: list[float] = []
    gae = 0.0
    next_value = 0.0 if terminated else bootstrap
    for reward, value in zip(reversed(rewards), reversed(values), strict=True):
        delta = reward + gamma * next_value - value
        gae = delta + gamma * gae_lambda * gae
        advantages.append(gae)
        next_value = value
    advantages.reverse()
    returns = [advantage + value for advantage, value in zip(advantages, values, strict=True)]
    return advantages, returns


def save_ppo_checkpoint(policy: CTDEPPOPolicy, path: str | Path, summary: dict[str, Any]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "metadata": {
                "algorithm": summary["algorithm"],
                "seed": summary["seed"],
                "hyperparameters": summary["hyperparameters"],
                "action_names": summary["action_names"],
                "dataset_name": summary["dataset_name"],
                "mappo": MAPPO_STATUS,
                "mappo_reason": MAPPO_REASON,
            },
            "obs_dim": policy.obs_dim,
            "act_dim": policy.act_dim,
            "n_buildings": policy.n_buildings,
            "low": policy.actor.low.detach().cpu().tolist(),
            "high": policy.actor.high.detach().cpu().tolist(),
            "actor": policy.actor.state_dict(),
            "critic": policy.critic.state_dict(),
            "rms_mean": policy.rms.mean.tolist(),
            "rms_var": policy.rms.var.tolist(),
            "rms_count": float(policy.rms.count),
        },
        destination,
    )


def load_ppo_checkpoint(path: str | Path) -> CTDEPPOPolicy:
    payload = torch.load(Path(path), map_location="cpu", weights_only=False)
    hyper = payload["metadata"]["hyperparameters"]
    policy = CTDEPPOPolicy(
        obs_dim=int(payload["obs_dim"]),
        act_dim=int(payload["act_dim"]),
        n_buildings=int(payload["n_buildings"]),
        low=np.asarray(payload["low"], dtype=np.float32),
        high=np.asarray(payload["high"], dtype=np.float32),
        hidden_size=int(hyper["hidden_size"]),
        gamma=float(hyper["gamma"]),
        gae_lambda=float(hyper["gae_lambda"]),
        clip_eps=float(hyper["clip_eps"]),
        lr=float(hyper["lr"]),
        epochs=int(hyper["epochs"]),
        entropy_coef=float(hyper["entropy_coef"]),
        value_coef=float(hyper["value_coef"]),
        max_grad_norm=float(hyper["max_grad_norm"]),
    )
    policy.actor.load_state_dict(payload["actor"])
    policy.critic.load_state_dict(payload["critic"])
    policy.rms.mean = np.asarray(payload["rms_mean"], dtype=np.float64)
    policy.rms.var = np.asarray(payload["rms_var"], dtype=np.float64)
    policy.rms.count = float(payload["rms_count"])
    return policy
