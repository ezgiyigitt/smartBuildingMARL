"""Phase 7: compare Phase 6 policies with Phase 5 baselines under disturbances.

The window is the full citylearn_challenge_2023_phase_1 episode used in Phase 5.
Observation-noise and missing-observation seeds are 0, 1, and 2. The cooling
actuator fault is deterministic, so only seed 0 is run. No p-value is computed.

Rerun after Phase 6 checkpoints exist:

    .venv\\Scripts\\python.exe backend\\scripts\\phase7_robustness.py
"""

from __future__ import annotations

import json
import subprocess
import sys
import traceback
import warnings
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import joblib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.simulation.citylearn_adapter.controllers import (  # noqa: E402
    BusinessAsUsualController,
    CityLearnBasicRBCController,
    ComfortPriceRuleBasedController,
    RandomActionController,
)
from app.simulation.citylearn_adapter.ctde_ppo import load_ppo_checkpoint  # noqa: E402
from app.simulation.citylearn_adapter.disturbances import (  # noqa: E402
    cooling_actuator_fault,
    missing_observations,
    observation_noise,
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
from app.simulation.citylearn_adapter.reward import DocumentedWeightedReward  # noqa: E402
from app.simulation.citylearn_adapter.runner import run_simulation  # noqa: E402
from app.simulation.citylearn_adapter.sac_trainer import REWARD_FUNCTION_KWARGS, load_sac_checkpoint  # noqa: E402
from app.simulation.reporting import render_phase7_markdown, summarize_metrics  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning, module=r"sklearn\..*")

SCHEMA_PATH = ROOT / "data/raw/citylearn/citylearn_challenge_2023_phase_1/schema.json"
PHASE6_REPORT = ROOT / "artifacts/reports/phase6_marl.json"
PHASE4_REPORT = ROOT / "artifacts/reports/phase4_uncertainty.json"
TSV_MODEL = ROOT / "artifacts/models/tsv_transfer_random_forest.joblib"
REPORT_PATH = ROOT / "artifacts/reports/phase7_robustness.json"
MARKDOWN_PATH = ROOT / "docs/PHASE7_REPORT.md"
EXPERIMENTS_DIR = ROOT / "experiments/runs"
RANDOM_ACTION_SEED = 0


def main() -> int:
    if not SCHEMA_PATH.exists():
        print(f"BLOCKER: schema not found at {SCHEMA_PATH}")
        return 1
    _env, metadata, _compat = create_citylearn_env(SCHEMA_PATH, central_agent=False)
    actions = list(metadata.action_names[0])
    print(f"class={metadata.building_class} actions={actions} steps={metadata.time_steps}")
    if "cooling_device" not in actions:
        raise RuntimeError("cooling_device missing at runtime. Do not attach comfort logic.")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    controllers = _controllers()
    scenarios = _scenarios()
    nominal_by_controller: dict[str, dict[str, Any]] = {}
    scenario_reports: dict[str, Any] = {}

    for scenario_name, spec in scenarios.items():
        print(f"=== {scenario_name} ===")
        controller_reports: dict[str, Any] = {}
        for controller_name, factory, central in controllers:
            seed_payloads: dict[str, Any] = {}
            completed: list[dict[str, Any]] = []
            for seed in spec["seeds"]:
                label = f"{scenario_name}_seed{seed}"
                print(f"  {controller_name} {label}")
                outcome = _run_one(
                    stamp=stamp,
                    controller_name=controller_name,
                    factory=factory,
                    central=central,
                    scenario_name=scenario_name,
                    seed=seed,
                    disturbance_factory=spec["disturbance_factory"],
                )
                seed_payloads[str(seed)] = outcome
                if outcome.get("status") == "completed":
                    completed.append(outcome)
            if completed:
                aggregate = _aggregate(completed)
                aggregate["seeds"] = seed_payloads
                if scenario_name == "nominal":
                    nominal_by_controller[controller_name] = aggregate
                nominal = nominal_by_controller.get(controller_name)
                aggregate["delta_district_energy_kwh_vs_nominal"] = _delta(
                    aggregate.get("district_energy_kwh"),
                    None if nominal is None else nominal.get("district_energy_kwh"),
                )
                aggregate["delta_mean_setpoint_violation_rate_vs_nominal"] = _delta(
                    aggregate.get("mean_setpoint_violation_rate"),
                    None if nominal is None else nominal.get("mean_setpoint_violation_rate"),
                )
                controller_reports[controller_name] = aggregate
            else:
                reason = seed_payloads[str(spec["seeds"][0])].get("reason", "no completed seed")
                controller_reports[controller_name] = {"status": "not run", "reason": reason, "seeds": seed_payloads}
        scenario_reports[scenario_name] = {"note": spec["note"], "controllers": controller_reports}

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase": 7,
        "git_commit": _git_commit(),
        "dataset_name": metadata.dataset_name,
        "schema_path": "data/raw/citylearn/citylearn_challenge_2023_phase_1/schema.json",
        "building_class": metadata.building_class,
        "action_names": actions,
        "timesteps": int(metadata.time_steps),
        "window_note": (
            "Same citylearn_challenge_2023_phase_1 episode as Phase 5. "
            "CityLearn reports time_steps=720 at construction; env.time_step after the episode is 719, "
            "matching the Phase 5 metrics.json files. KPIs come from the simulated plant. "
            "Controllers see disturbed observations when a disturbance is set."
        ),
        "phase6_policy_note": _phase6_note(controllers),
        "statistical_test": "not run",
        "statistical_test_reason": (
            "Three disturbance seeds and three buildings are not independent replicates, "
            "and hours inside an episode are serially dependent. No p-value was computed."
        ),
        "disturbance_definitions": {name: spec["definition"] for name, spec in scenarios.items()},
        "scenarios": scenario_reports,
        "rerun_command": r".venv\Scripts\python.exe backend\scripts\phase7_robustness.py",
        "limitations": [
            "Nominal Phase 5 baselines are recomputed here on the same window so the disturbance comparison shares one code path.",
            "Phase 6 policies are loaded from gitignored checkpoints. A missing checkpoint is not run.",
            "Observation noise and missing observations use seeds 0, 1, and 2. The actuator fault is deterministic, so seeds 1 and 2 were not run for that disturbance.",
            "The statistical test is not run.",
            "The conformal filter remains a heuristic. It is not formally safe.",
            "Predicted TSV, when present, is diagnostic only. ASHRAE rows are not merged with CityLearn hours.",
            "Humidity is not a dynamically controlled state.",
            "Evaluation does not pass random_seed into CityLearnEnv. Passing it changes non-zero-action trajectories relative to Phase 5; business-as-usual does not change.",
        ],
    }
    _write(report)
    _print_keys(report)
    return 0


def _controllers() -> list[tuple[str, Callable[[], Any], bool]]:
    probe, _metadata, _compat = create_citylearn_env(SCHEMA_PATH, central_agent=False)
    rbc = CityLearnBasicRBCController(probe)
    controllers: list[tuple[str, Callable[[], Any], bool]] = [
        ("business_as_usual", BusinessAsUsualController, False),
        ("basic_rbc", lambda: rbc, False),
        ("comfort_price_rbc", ComfortPriceRuleBasedController, False),
        ("random", lambda: RandomActionController(seed=RANDOM_ACTION_SEED), False),
    ]
    phase6 = _load_phase6()
    if phase6 is None:
        print("Phase 6 report missing. RL policies not run.")
        return controllers

    independent = (phase6.get("runs") or {}).get("independent_sac", {}).get("longer", {})
    central = (phase6.get("runs") or {}).get("central_sac", {}).get("longer", {})
    ctde = (phase6.get("runs") or {}).get("ctde_ppo", {}).get("longer", {})
    if independent.get("status") == "completed" and independent.get("checkpoint"):
        try:
            agent = load_sac_checkpoint(ROOT / independent["checkpoint"], SCHEMA_PATH)
            controllers.append(("independent_sac", lambda: TrainedSACController(agent, "independent_sac"), False))
            controllers.append(
                (
                    "fixed_constraint_independent_sac",
                    lambda: FixedConstraintComfortController(TrainedSACController(agent, "independent_sac")),
                    False,
                )
            )
        except Exception as exc:
            print(f"independent SAC checkpoint not run: {exc}")
    else:
        print("independent SAC longer checkpoint not run")

    if central.get("status") == "completed" and central.get("checkpoint"):
        try:
            central_agent = load_sac_checkpoint(ROOT / central["checkpoint"], SCHEMA_PATH)
            controllers.append(("central_sac", lambda: TrainedSACController(central_agent, "central_sac"), True))
        except Exception as exc:
            print(f"central SAC checkpoint not run: {exc}")
    else:
        print("central SAC longer checkpoint not run")

    if ctde.get("status") == "completed" and ctde.get("checkpoint"):
        try:
            policy = load_ppo_checkpoint(ROOT / ctde["checkpoint"])
            controllers.append(("ctde_ppo", lambda: CTDEPPOController(policy), False))
            if TSV_MODEL.exists() and PHASE4_REPORT.exists():
                model = joblib.load(TSV_MODEL)
                quantile = load_phase4_transfer_quantile(PHASE4_REPORT)
                humidity = load_indoor_relative_humidity(SCHEMA_PATH)
                controllers.append(
                    (
                        "proposed_ctde_ppo_heuristic_filter",
                        lambda: HeuristicComfortFilterController(
                            CTDEPPOController(policy),
                            model,
                            quantile,
                            humidity,
                        ),
                        False,
                    )
                )
            else:
                print("heuristic filter not run: transfer model or Phase 4 quantile missing")
        except Exception as exc:
            print(f"CTDE PPO checkpoint not run: {exc}")
    else:
        print("CTDE PPO longer checkpoint not run")
    return controllers


def _scenarios() -> dict[str, dict[str, Any]]:
    return {
        "nominal": {
            "seeds": [0],
            "disturbance_factory": lambda _seed: None,
            "definition": "No added disturbance. Same full episode as Phase 5.",
            "note": "Undisturbed reference for the deltas in the other scenarios. Seed 0 only.",
        },
        "observation_noise": {
            "seeds": [0, 1, 2],
            "disturbance_factory": observation_noise,
            "definition": (
                "Gaussian noise on named sensors only: indoor and outdoor dry-bulb 0.5 °C, "
                "price forecasts 0.005 currency/kWh, storage SOC 0.05, occupant_count 0.5. "
                "Hour and day_type are not noised."
            ),
            "note": "Seeds 0, 1, and 2. Table values are the mean of completed seeds.",
        },
        "missing_observations": {
            "seeds": [0, 1, 2],
            "disturbance_factory": missing_observations,
            "definition": (
                "Independent 15% dropout on indoor dry-bulb, outdoor dry-bulb, electricity price, "
                "electrical storage SOC, and occupant count, then last-observation carry-forward "
                "with 0.0 before any finite value."
            ),
            "note": "Seeds 0, 1, and 2. Imputation happens before the controller. Table values are means.",
        },
        "cooling_actuator_fault": {
            "seeds": [0],
            "disturbance_factory": cooling_actuator_fault,
            "definition": (
                "Executed cooling_device command is multiplied by 0.5. Storage actions are unchanged. "
                "Seeds 1 and 2 were not run because the fault has no random draw."
            ),
            "note": "Deterministic actuator fault, seed 0 only. Seeds 1 and 2: not run.",
        },
    }


def _run_one(
    *,
    stamp: str,
    controller_name: str,
    factory: Callable[[], Any],
    central: bool,
    scenario_name: str,
    seed: int,
    disturbance_factory: Callable[[int], Any],
) -> dict[str, Any]:
    try:
        controller = factory()
        disturbance = disturbance_factory(seed)
        run_dir = EXPERIMENTS_DIR / f"{stamp}_{controller_name}_{scenario_name}_seed{seed}"
        metrics = run_simulation(
            schema_path=SCHEMA_PATH,
            controller=controller,
            seed=RANDOM_ACTION_SEED,
            output_dir=run_dir,
            tsv_model_path=TSV_MODEL if TSV_MODEL.exists() else None,
            central_agent=central,
            disturbance=disturbance,
            reward_function=DocumentedWeightedReward,
            reward_function_kwargs=dict(REWARD_FUNCTION_KWARGS),
            extra_config={"stage": "phase7", "disturbance_seed": seed, "scenario": scenario_name},
        )
        summary = summarize_metrics(metrics)
        summary["status"] = "completed"
        summary["run_dir"] = run_dir.relative_to(ROOT).as_posix()
        summary["disturbance_seed"] = seed
        return summary
    except Exception as exc:
        traceback.print_exc()
        return {"status": "not run", "reason": f"{type(exc).__name__}: {exc}", "disturbance_seed": seed}


def _aggregate(completed: list[dict[str, Any]]) -> dict[str, Any]:
    energy = _mean([item.get("district_energy_kwh") for item in completed])
    violation = _mean([item.get("mean_setpoint_violation_rate") for item in completed])
    occupant = _mean([item.get("occupant_weighted_violation_degree_hours") for item in completed])
    cost = _mean([(item.get("citylearn_district_kpis") or {}).get("cost_total") for item in completed])
    carbon = _mean([(item.get("citylearn_district_kpis") or {}).get("carbon_emissions_total") for item in completed])
    return {
        "status": "completed",
        "n_seeds_completed": len(completed),
        "district_energy_kwh": energy,
        "mean_setpoint_violation_rate": violation,
        "occupant_weighted_violation_degree_hours": occupant,
        "citylearn_district_kpis": {"cost_total": cost, "carbon_emissions_total": carbon},
        "timesteps": completed[0].get("timesteps"),
    }


def _mean(values: list[Any]) -> float | str:
    numeric = [float(value) for value in values if isinstance(value, (int, float))]
    if len(numeric) != len(values) or not numeric:
        return "not run"
    return float(sum(numeric) / len(numeric))


def _delta(value: Any, baseline: Any) -> float | str:
    if not isinstance(value, (int, float)) or not isinstance(baseline, (int, float)):
        return "not run"
    return float(value) - float(baseline)


def _load_phase6() -> dict[str, Any] | None:
    if not PHASE6_REPORT.exists():
        return None
    return json.loads(PHASE6_REPORT.read_text(encoding="utf-8"))


def _phase6_note(controllers: list[tuple[str, Callable[[], Any], bool]]) -> str:
    names = [name for name, _factory, _central in controllers]
    rl = [name for name in names if name not in {"business_as_usual", "basic_rbc", "comfort_price_rbc", "random"}]
    if not rl:
        return "Phase 6 policies were not loaded. Only Phase 5 baselines were evaluated. RL rows are not run."
    return "Loaded Phase 6 controllers: " + ", ".join(rl) + ". Checkpoints are gitignored."


def _write(report: dict[str, Any]) -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    MARKDOWN_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    loaded = json.loads(REPORT_PATH.read_text(encoding="utf-8"))
    MARKDOWN_PATH.write_text(render_phase7_markdown(loaded), encoding="utf-8")
    print(f"wrote {REPORT_PATH}")
    print(f"wrote {MARKDOWN_PATH}")


def _print_keys(report: dict[str, Any]) -> None:
    print("--- phase7 key fields ---")
    for scenario_name, scenario in report["scenarios"].items():
        for name, payload in scenario["controllers"].items():
            print(
                f"{scenario_name} {name} status={payload.get('status')} "
                f"kwh={payload.get('district_energy_kwh', 'not run')} "
                f"delta_kwh={payload.get('delta_district_energy_kwh_vs_nominal', 'not run')}"
            )


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "not run"


if __name__ == "__main__":
    raise SystemExit(main())
