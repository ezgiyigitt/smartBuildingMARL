"""Train Phase 6 learners on seeds 1 and 2 without replacing the seed-0 report.

The heuristic filter and a statistical test are not run here.
Retrain:

    .venv\\Scripts\\python.exe backend\\scripts\\phase6_extra_seeds.py
"""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORT_PATH = ROOT / "artifacts" / "reports" / "phase6_extra_seeds.json"
MARKDOWN_PATH = ROOT / "docs" / "PHASE6_EXTRA_SEEDS.md"

spec = importlib.util.spec_from_file_location("phase6_train", ROOT / "backend" / "scripts" / "phase6_train.py")
phase6 = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(phase6)


def main() -> int:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    seeds: dict[str, dict] = {}
    for seed in (1, 2):
        phase6.SEED = seed
        print(f"=== extra seed {seed} ===")
        seeds[str(seed)] = {
            "independent_sac": phase6._train_sac(
                stamp,
                f"independent_sac_seed{seed}",
                central=False,
                episodes=phase6.LONGER_SAC_EPISODES,
                end=None,
                keep=None,
            ),
            "central_sac": phase6._train_sac(
                stamp,
                f"central_sac_seed{seed}",
                central=True,
                episodes=phase6.LONGER_SAC_EPISODES,
                end=None,
                keep=None,
            ),
            "ctde_ppo": phase6._train_ppo(
                stamp,
                f"ctde_ppo_seed{seed}",
                episodes=phase6.LONGER_PPO_EPISODES,
                end=None,
                keep_box=None,
            ),
            "heuristic_filter": {
                "status": "not run",
                "reason": "The extra-seed run does not apply the conformal filter.",
            },
        }
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "phase": "6-extra-seeds",
        "does_not_replace": "artifacts/reports/phase6_marl.json",
        "dataset_name": "citylearn_challenge_2023_phase_1",
        "seeds_trained": [1, 2],
        "statistical_test": "not run",
        "statistical_test_reason": "Two extra seeds are not a hypothesis test. Hours inside an episode stay serially dependent. No p-value.",
        "mappo": "not run",
        "seeds": phase6._json_ready(seeds),
    }
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    MARKDOWN_PATH.write_text(_markdown(report), encoding="utf-8")
    print(f"wrote {REPORT_PATH}")
    return 0


def _markdown(report: dict) -> str:
    lines = [
        "# Phase 6 extra seeds",
        "",
        "Numbers below are copied from `artifacts/reports/phase6_extra_seeds.json`.",
        "They do not replace the seed-0 table in `docs/PHASE6_REPORT.md`.",
        "MAPPO was not run. The conformal filter was not run on these seeds. No p-value was computed.",
        "",
        "| Seed | Controller | Status | Eval kWh | Mean violation |",
        "| --- | --- | --- | --- | --- |",
    ]
    for seed, block in report["seeds"].items():
        for name, result in block.items():
            evaluation = result.get("evaluation") if isinstance(result, dict) else None
            if isinstance(evaluation, dict) and isinstance(evaluation.get("district_energy_kwh"), (int, float)):
                kwh = f"{evaluation['district_energy_kwh']:.1f}"
                rate = evaluation.get("mean_setpoint_violation_rate")
                violation = f"{rate * 100:.1f}%" if isinstance(rate, (int, float)) else "not run"
            else:
                kwh = "not run"
                violation = "not run"
            status = result.get("status", "not run") if isinstance(result, dict) else "not run"
            lines.append(f"| {seed} | {name} | {status} | {kwh} | {violation} |")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
