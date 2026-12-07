# Experiment protocol

The sections after "Frozen execution" are the intended design. The frozen section is what this repository actually ran. Kilowatt-hour tables are not copied here. They are in `artifacts/reports/phase6_marl.json` and `artifacts/reports/phase7_robustness.json`, and in the Markdown rendered from those files.

## Frozen execution

Status: frozen for the paper text. Do not put an unrun plan in place of these statements.

- Dataset: `citylearn_challenge_2023_phase_1`, building class `LSTMDynamicsBuilding`, actions include `cooling_device`.
- Comparative runs exist. An earlier draft of this file said that none had been run. That sentence is withdrawn.
- Training seed 0 is the table in `artifacts/reports/phase6_marl.json`. Seeds 1 and 2 of independent SAC, central SAC, and the CTDE PPO were trained on the same longer window and stored in `artifacts/reports/phase6_extra_seeds.json`. That file does not replace the seed-0 report. The heuristic filter was not run on seeds 1 and 2. The "up to 10 seeds" final stage was not run.
- Controllers that were run: business-as-usual, basic rule-based, comfort-and-price rule-based, random, central SAC, independent SAC, fixed-constraint independent SAC, parameter-sharing CTDE PPO, and that PPO plus a heuristic conformal filter.
- MAPPO: not run. CityLearn 3.5.0 ships SAC and MARLISA, not MAPPO. The shared-actor controller is a CTDE PPO variant.
- Disturbances that were run: nominal, named-sensor Gaussian noise, missing observations with last-observation carry-forward, and a cooling actuator fault that multiplies the cooling command by 0.5. Noise and missing observations used seeds 0–2. The actuator fault used seed 0 only, because it has no random draw.
- Statistical test: not run. No p-value.
- Reward weights: a documented default (electricity plus schema comfort), not a sensitivity study.
- The conformal filter is not formally safe. Predicted TSV is diagnostic only. ASHRAE rows were not merged into CityLearn hours. Humidity was not a controlled state.
- Evaluation did not pass `random_seed` into CityLearn. That seed changes non-zero-action trajectories, so the undisturbed baselines would no longer match Phase 5.
- The stepped episode length is 719. Construction metadata `time_steps` is 720. Phase 5 metric files use the same 719-step count.
- A missing artifact stays `not run`. The dashboard reads `GET /api/overview` from the Phase 7 file and does not train.

## Intended procedure

The rest of this file is the design that the frozen run followed where it could, and did not finish where the frozen section says `not run`.

## Run identity

Each run has a UUID and a directory:

```
experiments/runs/<utc_timestamp>_<algorithm>_<seed>/
  config.yaml
  versions.json
  git.txt
  metrics.json
  logs/
  checkpoints/   # optional, git-ignored
```

`versions.json` records Python, CityLearn, NumPy, PyTorch, scikit-learn, and Flutter/API versions used to *launch* the run.

## Development vs final

| Stage | Seeds | Purpose |
| --- | --- | --- |
| Dev | 0, 1, 2 | Debugging, reward shaping, do not over-claim |
| Final | up to 10 | Baseline comparison, if compute allows |

## Controllers (validity checked per schema)

1. BAU / environment baseline  
2. Rule-based (documented if-then on SOC, price, temperature band)  
3. Single-agent RL (`central_agent=True`)  
4. Independent PPO or independent SAC  
5. Fixed-constraint comfort-aware RL  
6. Proposed: CTDE (MAPPO candidate) + uncertainty-gated filter  

If MAPPO is unstable or incompatible with the action spaces, the proposed method is recorded as “CTDE PPO variant actually implemented,” not as MAPPO.

## Metrics

Energy: kWh, cost, carbon if the schema provides carbon intensity, peak demand.  
Occupant-related: occupancy-weighted predicted TSV risk, temperature-band violations, constraint events.  
RL: episode return, seed variance.  
Robustness: delta vs. Scenario 1 for each disturbance.

## Reporting rule

Tables and dashboard charts bind only to `metrics.json` files on disk. Empty results show “not run,” never a fabricated number.
