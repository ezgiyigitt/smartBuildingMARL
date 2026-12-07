# Phase 9: Paper-facing freeze

This file states what a manuscript may claim. It does not add a result. Every number belongs in the artifact named below. If that file is missing, write `not run`.

## Where the numbers are

| Claim source | File |
| --- | --- |
| Phase 5 baselines | `artifacts/reports/phase5_baselines.json` and `docs/PHASE5_REPORT.md` |
| Phase 6 controllers | `artifacts/reports/phase6_marl.json` and `docs/PHASE6_REPORT.md` |
| Phase 7 disturbances | `artifacts/reports/phase7_robustness.json` and `docs/PHASE7_REPORT.md` |
| Dashboard | `GET /api/overview`, copied from the Phase 7 file |

The Markdown reports are rendered from the JSON files. Do not type a new table by hand.

## What was run

- Dataset `citylearn_challenge_2023_phase_1`, class `LSTMDynamicsBuilding`, with `cooling_device` in the action list.
- Seed 0 training for independent SAC, central SAC, and a parameter-sharing CTDE PPO. The same seed was evaluated with a fixed temperature constraint and with a heuristic conformal filter.
- Phase 7 compared those policies with the Phase 5 baselines on the same window: nominal, observation noise, missing observations, and a cooling actuator fault.
- Noise and missing-observation tables use seeds 0–2. The actuator fault uses seed 0 only.

## What was not run

- MAPPO: `not run`. CityLearn 3.5.0 does not provide it. The shared-actor method is a CTDE PPO variant.
- Seeds 1 and 2 of independent SAC, central SAC, and CTDE PPO: recorded in `artifacts/reports/phase6_extra_seeds.json`. The heuristic filter on those seeds: `not run`. A 10-seed study: `not run`.
- A 10-seed final study: `not run`.
- A statistical test: `not run`. No p-value.
- A reward-weight sensitivity study: `not run`. The scalar is a documented default.
- Formal safety for the conformal filter: not claimed. Predicted TSV is diagnostic only.
- Comfort votes collected inside the simulator: `not run`. ASHRAE subjects are not CityLearn occupants, and the two tables are not row-merged.
- Humidity as a controlled state: `not run`.

## Wording that stays allowed

- The undisturbed Phase 5 baselines match the Phase 7 nominal window after evaluation stopped passing `random_seed` into CityLearn.
- The executed episode is 719 steps. The construction field `time_steps` is 720. Phase 5 metric files use 719 as well.
- Lower electricity is not, by itself, a better controller. Business-as-usual leaves cooling off, so energy falls while the indoor temperature leaves the setpoint band.
- The Flutter screen does not train. It shows the saved Phase 7 comparison, or `not run` when the file is absent.

## Reproduce

```
.venv\Scripts\python.exe backend\scripts\phase6_train.py
.venv\Scripts\python.exe backend\scripts\phase7_robustness.py
```

Checkpoints under `experiments/runs` are gitignored. Re-running the scripts rewrites the JSON files. Until that rewrite exists on disk, the paper cites the committed reports and does not invent a replacement number.
