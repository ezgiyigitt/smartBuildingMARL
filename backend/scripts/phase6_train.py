"""Phase 6: train small SAC and CTDE-PPO controllers and evaluate them.

Development episodes are short. One longer training run per algorithm uses the
full citylearn_challenge_2023_phase_1 episode, then a deterministic evaluation
on that same window. MAPPO is not run. This script trains seed 0 only.
Seeds 1 and 2 of the three learners are written by phase6_extra_seeds.py.

Retrain (weights are gitignored):

    .venv\\Scripts\\python.exe backend\\scripts\\phase6_train.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.simulation.citylearn_adapter.ctde_ppo import (  # noqa: E402
    MAPPO_REASON,
    MAPPO_STATUS,
    load_ppo_checkpoint,
    save_ppo_checkpoint,
    train_ctde_ppo,
)
from app.simulation.citylearn_adapter.env_factory import create_citylearn_env  # noqa: E402
from app.simulation.citylearn_adapter.metrics import load_indoor_relative_humidity  # noqa: E402
from app.simulation.citylearn_adapter.policies import (  # noqa: E402
    CTDEPPOController,
    FixedConstraintComfortController,
    HeuristicComfortFilterController,
    TrainedSACController,
    load_phase4_transfer_quantile,
)
from app.simulation.citylearn_adapter.reward import (  # noqa: E402
    DocumentedWeightedReward,
    reward_documentation,
)
from app.simulation.citylearn_adapter.runner import run_simulation  # noqa: E402
from app.simulation.citylearn_adapter.sac_trainer import (  # noqa: E402
    REWARD_FUNCTION_KWARGS,
    load_sac_checkpoint,
    save_sac_checkpoint,
    train_citylearn_sac,
)
from app.simulation.reporting import render_phase6_markdown, summarize_metrics  # noqa: E402

SCHEMA_PATH = ROOT / "data/raw/citylearn/citylearn_challenge_2023_phase_1/schema.json"
TSV_MODEL = ROOT / "artifacts/models/tsv_transfer_random_forest.joblib"
PHASE4_REPORT = ROOT / "artifacts/reports/phase4_uncertainty.json"
PHASE5_REPORT = ROOT / "artifacts/reports/phase5_baselines.json"
REPORT_PATH = ROOT / "artifacts/reports/phase6_marl.json"
MARKDOWN_PATH = ROOT / "docs/PHASE6_REPORT.md"
EXPERIMENTS_DIR = ROOT / "experiments/runs"

DEV_EPISODES = 2
DEV_END_TIME_STEP = 47
LONGER_SAC_EPISODES = 3
LONGER_PPO_EPISODES = 6
SEED = 0


def main() -> int:
    if not SCHEMA_PATH.exists():
        print(f"BLOCKER: schema not found at {SCHEMA_PATH}")
        return 1

    print("=== Phase 6: live schema check ===")
    _env, metadata, compat = create_citylearn_env(SCHEMA_PATH, central_agent=False)
    actions = list(metadata.action_names[0])
    print(
        f"dataset={metadata.dataset_name} class={metadata.building_class} "
        f"buildings={metadata.building_names} actions={actions} "
        f"cooling_device={'cooling_device' in actions} "
        f"occupant_aware={compat.occupant_aware_hvac_supported}"
    )
    if "Dynamics" not in metadata.building_class:
        raise RuntimeError(
            f"Refusing to attach comfort control to building class {metadata.building_class}."
        )
    if "cooling_device" not in actions:
        raise RuntimeError("cooling_device missing at runtime. Do not attach comfort logic.")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report: dict[str, Any] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase": 6,
        "git_commit": _git_commit(),
        "dataset_name": metadata.dataset_name,
        "schema_path": "data/raw/citylearn/citylearn_challenge_2023_phase_1/schema.json",
        "building_class": metadata.building_class,
        "building_names": metadata.building_names,
        "action_names": actions,
        "observation_count_per_building": len(metadata.observation_names[0]),
        "cooling_device_present": True,
        "full_window_timesteps": int(metadata.time_steps),
        "seed_trained": SEED,
        "seeds_1_and_2": {
            "status": "separate file",
            "reason": (
                "This script trains seed 0 only. Seeds 1 and 2 of independent SAC, "
                "central SAC, and CTDE PPO are in artifacts/reports/phase6_extra_seeds.json."
            ),
        },
        "mappo": MAPPO_STATUS,
        "mappo_reason": MAPPO_REASON,
        "reward": reward_documentation(),
        "diagnostic_tsv_warning": (
            "Predicted TSV is a diagnostic transfer of the Phase 3/4 random forest "
            "on ta, rh, and t_out. It is not a measured comfort vote. Humidity is the "
            "building CSV column, not a controlled state. ASHRAE rows are not merged "
            "with CityLearn timesteps."
        ),
        "retrain_command": r".venv\Scripts\python.exe backend\scripts\phase6_train.py",
        "runs": {},
        "phase5_reference": _phase5_reference(),
        "limitations": [
            "Reward weights are a documented default, not a sensitivity study.",
            "MAPPO was not run. The shared-actor controller is a CTDE PPO variant.",
            "Development episodes are short and are not comparable to the 720-step Phase 5 table.",
            "Only seed 0 was trained.",
            "The conformal filter is heuristic. It is not formally safe.",
            "Predicted TSV is diagnostic only and is not an in-simulator comfort vote.",
            "Indoor relative humidity is not a dynamically controlled state.",
            "Checkpoints under experiments/runs are gitignored. Retrain with the command in this report.",
            "Training environments receive CityLearn random_seed. Deterministic evaluation does not, because that seed changes non-zero-action trajectories relative to the unseeded Phase 5 window. Business-as-usual is unchanged by the seed.",
            "CityLearn reports time_steps=720 at construction. After the episode, env.time_step is 719, which matches the Phase 5 metrics.json files.",
        ],
    }

    sac_agents: dict[str, Any] = {}
    ppo_policy = None

    report["runs"]["independent_sac"] = {
        "dev": _train_sac(stamp, "independent_sac_dev", central=False, episodes=DEV_EPISODES, end=DEV_END_TIME_STEP, keep=None),
        "longer": _train_sac(stamp, "independent_sac_longer", central=False, episodes=LONGER_SAC_EPISODES, end=None, keep=sac_agents),
    }
    report["runs"]["central_sac"] = {
        "dev": _train_sac(stamp, "central_sac_dev", central=True, episodes=DEV_EPISODES, end=DEV_END_TIME_STEP, keep=None),
        "longer": _train_sac(stamp, "central_sac_longer", central=True, episodes=LONGER_SAC_EPISODES, end=None, keep=sac_agents),
    }
    report["runs"]["ctde_ppo"] = {
        "dev": _train_ppo(stamp, "ctde_ppo_dev", episodes=DEV_EPISODES, end=DEV_END_TIME_STEP, keep_box=None),
        "longer": _train_ppo(stamp, "ctde_ppo_longer", episodes=LONGER_PPO_EPISODES, end=None, keep_box={"policy": None}),
    }
    longer_ppo = report["runs"]["ctde_ppo"]["longer"]
    if longer_ppo.get("status") == "completed" and longer_ppo.get("_policy") is not None:
        ppo_policy = longer_ppo.pop("_policy")
    else:
        longer_ppo.pop("_policy", None)

    report["runs"]["fixed_constraint_independent_sac"] = _evaluate_saved(
        stamp,
        "fixed_constraint_independent_sac",
        kind="fixed",
        sac_summary=report["runs"]["independent_sac"]["longer"],
    )
    report["runs"]["proposed_ctde_ppo_heuristic_filter"] = _evaluate_saved(
        stamp,
        "proposed_ctde_ppo_heuristic_filter",
        kind="filter",
        ppo_policy=ppo_policy,
        ppo_summary=report["runs"]["ctde_ppo"]["longer"],
    )

    _write_report(report)
    _print_key_fields(report)
    return 0


def _train_sac(
    stamp: str,
    name: str,
    *,
    central: bool,
    episodes: int,
    end: int | None,
    keep: dict[str, Any] | None,
) -> dict[str, Any]:
    print(f"--- train {name} episodes={episodes} end={end} ---")
    try:
        agent, summary = train_citylearn_sac(
            SCHEMA_PATH,
            central_agent=central,
            seed=SEED,
            episodes=episodes,
            simulation_end_time_step=end,
        )
        run_dir = EXPERIMENTS_DIR / f"{stamp}_{name}_seed{SEED}"
        checkpoint = run_dir / "checkpoints" / "policy.pt"
        save_sac_checkpoint(agent, checkpoint, summary)
        controller = TrainedSACController(agent, name)
        evaluation = _evaluate(controller, run_dir, end=end, central=central, training=summary, checkpoint=checkpoint)
        if keep is not None:
            keep[name] = agent
        print(
            f"{name} train_return={summary['final_episode_return']:.3f} "
            f"eval_kwh={evaluation['district_energy_kwh']:.3f}"
        )
        return {
            "status": "completed",
            "training": summary,
            "evaluation": evaluation,
            "checkpoint": checkpoint.relative_to(ROOT).as_posix(),
            "run_dir": run_dir.relative_to(ROOT).as_posix(),
        }
    except Exception as exc:
        traceback.print_exc()
        print(f"{name} not run: {exc}")
        return {"status": "not run", "reason": f"{type(exc).__name__}: {exc}"}


def _train_ppo(
    stamp: str,
    name: str,
    *,
    episodes: int,
    end: int | None,
    keep_box: dict[str, Any] | None,
) -> dict[str, Any]:
    print(f"--- train {name} episodes={episodes} end={end} ---")
    try:
        policy, summary = train_ctde_ppo(
            SCHEMA_PATH,
            seed=SEED,
            episodes=episodes,
            simulation_end_time_step=end,
        )
        run_dir = EXPERIMENTS_DIR / f"{stamp}_{name}_seed{SEED}"
        checkpoint = run_dir / "checkpoints" / "policy.pt"
        save_ppo_checkpoint(policy, checkpoint, summary)
        controller = CTDEPPOController(policy)
        evaluation = _evaluate(controller, run_dir, end=end, central=False, training=summary, checkpoint=checkpoint)
        result: dict[str, Any] = {
            "status": "completed",
            "training": summary,
            "evaluation": evaluation,
            "checkpoint": checkpoint.relative_to(ROOT).as_posix(),
            "run_dir": run_dir.relative_to(ROOT).as_posix(),
        }
        if keep_box is not None:
            result["_policy"] = policy
        print(
            f"{name} train_return={summary['final_episode_return']:.3f} "
            f"eval_kwh={evaluation['district_energy_kwh']:.3f}"
        )
        return result
    except Exception as exc:
        traceback.print_exc()
        print(f"{name} not run: {exc}")
        return {"status": "not run", "reason": f"{type(exc).__name__}: {exc}"}


def _evaluate_saved(
    stamp: str,
    name: str,
    *,
    kind: str,
    sac_summary: dict[str, Any] | None = None,
    ppo_policy: Any = None,
    ppo_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    print(f"--- evaluate {name} ---")
    try:
        if kind == "fixed":
            if not sac_summary or sac_summary.get("status") != "completed":
                return {"status": "not run", "reason": "independent SAC longer run was not completed"}
            agent = load_sac_checkpoint(ROOT / sac_summary["checkpoint"], SCHEMA_PATH)
            controller = FixedConstraintComfortController(TrainedSACController(agent, "independent_sac"))
            central = False
        elif kind == "filter":
            if ppo_policy is None:
                if not ppo_summary or ppo_summary.get("status") != "completed":
                    return {"status": "not run", "reason": "CTDE PPO longer run was not completed"}
                ppo_policy = load_ppo_checkpoint(ROOT / ppo_summary["checkpoint"])
            if not TSV_MODEL.exists() or not PHASE4_REPORT.exists():
                return {
                    "status": "not run",
                    "reason": "Transfer model or Phase 4 quantile file is missing. Filter was not applied.",
                }
            quantile = load_phase4_transfer_quantile(PHASE4_REPORT)
            model = joblib.load(TSV_MODEL)
            controller = HeuristicComfortFilterController(
                CTDEPPOController(ppo_policy),
                model,
                quantile,
                load_indoor_relative_humidity(SCHEMA_PATH),
            )
            central = False
        else:
            return {"status": "not run", "reason": f"unknown evaluation kind {kind}"}

        run_dir = EXPERIMENTS_DIR / f"{stamp}_{name}_seed{SEED}"
        evaluation = _evaluate(controller, run_dir, end=None, central=central, training=None, checkpoint=None)
        extra: dict[str, Any] = {}
        if isinstance(controller, FixedConstraintComfortController):
            extra["constraint"] = controller.summary()
        if isinstance(controller, HeuristicComfortFilterController):
            extra["filter"] = controller.summary()
        _merge_metrics(run_dir, extra)
        print(f"{name} eval_kwh={evaluation['district_energy_kwh']:.3f}")
        return {"status": "completed", "evaluation": evaluation, "run_dir": run_dir.relative_to(ROOT).as_posix(), **extra}
    except Exception as exc:
        traceback.print_exc()
        print(f"{name} not run: {exc}")
        return {"status": "not run", "reason": f"{type(exc).__name__}: {exc}"}


def _evaluate(
    controller: Any,
    run_dir: Path,
    *,
    end: int | None,
    central: bool,
    training: dict[str, Any] | None,
    checkpoint: Path | None,
) -> dict[str, Any]:
    extra_metrics = {"training": _json_ready(training)} if training is not None else None
    metrics = run_simulation(
        schema_path=SCHEMA_PATH,
        controller=controller,
        seed=SEED,
        simulation_end_time_step=end,
        output_dir=run_dir,
        tsv_model_path=TSV_MODEL if TSV_MODEL.exists() else None,
        central_agent=central,
        reward_function=DocumentedWeightedReward,
        reward_function_kwargs=dict(REWARD_FUNCTION_KWARGS),
        extra_config={
            "stage": "phase6",
            "reward": reward_documentation(),
            "checkpoint": None if checkpoint is None else checkpoint.relative_to(ROOT).as_posix(),
            "weights_gitignored": True,
        },
        extra_metrics=extra_metrics,
    )
    return summarize_metrics(metrics)


def _merge_metrics(run_dir: Path, extra: dict[str, Any]) -> None:
    path = run_dir / "metrics.json"
    if not path.exists() or not extra:
        return
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload.update(extra)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _phase5_reference() -> dict[str, Any]:
    if not PHASE5_REPORT.exists():
        return {"status": "not run", "source": "artifacts/reports/phase5_baselines.json", "note": "Phase 5 report is missing."}
    payload = json.loads(PHASE5_REPORT.read_text(encoding="utf-8"))
    runs = {}
    for name, item in (payload.get("runs") or {}).items():
        buildings = item.get("buildings") or {}
        rates = [
            info.get("setpoint_violation_rate")
            for info in buildings.values()
            if isinstance(info, dict) and isinstance(info.get("setpoint_violation_rate"), (int, float))
        ]
        runs[name] = {
            "status": "completed",
            "district_energy_kwh": item.get("district_energy_kwh"),
            "citylearn_district_kpis": item.get("citylearn_district_kpis"),
            "mean_setpoint_violation_rate": float(sum(rates) / len(rates)) if rates else "not run",
            "source_run_dir": item.get("run_dir"),
        }
    return {
        "status": "completed",
        "source": "artifacts/reports/phase5_baselines.json",
        "note": "Undisturbed Phase 5 baselines on the same schema and full episode. Not recomputed in Phase 6.",
        "runs": runs,
    }


def _write_report(report: dict[str, Any]) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    MARKDOWN_PATH.parent.mkdir(parents=True, exist_ok=True)
    ready = _json_ready(report)
    REPORT_PATH.write_text(json.dumps(ready, indent=2), encoding="utf-8")
    loaded = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    MARKDOWN_PATH.write_text(render_phase6_markdown(loaded), encoding="utf-8")
    print(f"wrote {REPORT_PATH}")
    print(f"wrote {MARKDOWN_PATH}")


def _print_key_fields(report: dict[str, Any]) -> None:
    print("--- phase6 key fields ---")
    for name, payload in report["runs"].items():
        if "status" in payload and "evaluation" not in payload and "longer" not in payload:
            print(f"{name} status={payload['status']}")
            continue
        for stage in ("dev", "longer"):
            block = payload.get(stage)
            if not isinstance(block, dict):
                continue
            evaluation = block.get("evaluation") or {}
            print(
                f"{name}.{stage} status={block.get('status')} "
                f"kwh={evaluation.get('district_energy_kwh', 'not run')} "
                f"violation={evaluation.get('mean_setpoint_violation_rate', 'not run')}"
            )
        if payload.get("evaluation"):
            evaluation = payload["evaluation"]
            print(
                f"{name} status={payload.get('status')} "
                f"kwh={evaluation.get('district_energy_kwh', 'not run')} "
                f"violation={evaluation.get('mean_setpoint_violation_rate', 'not run')}"
            )


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "not run"


def _json_ready(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _json_ready(item) for key, item in value.items() if not str(key).startswith("_")}
    if isinstance(value, (list, tuple)):
        return [_json_ready(item) for item in value]
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:
            return str(value)
    if isinstance(value, Path):
        return value.as_posix()
    return value


if __name__ == "__main__":
    raise SystemExit(main())
