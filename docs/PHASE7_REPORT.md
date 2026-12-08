# Phase 7 Report: Disturbance Robustness

Numbers in this file are copied from `artifacts/reports/phase7_robustness.json`.
Comparisons that were not executed say `not run`.

## 1. Window and policies

- Dataset: `citylearn_challenge_2023_phase_1`
- Window: Same citylearn_challenge_2023_phase_1 episode as Phase 5. CityLearn reports time_steps=720 at construction; env.time_step after the episode is 719, matching the Phase 5 metrics.json files. KPIs come from the simulated plant. Controllers see disturbed observations when a disturbance is set.
- Timesteps: `720`
- Phase 6 policies: Loaded Phase 6 controllers: independent_sac, fixed_constraint_independent_sac, central_sac, ctde_ppo, proposed_ctde_ppo_heuristic_filter. Checkpoints are gitignored.
- Statistical test: `not run`
- Reason: Three disturbance seeds and three buildings are not independent replicates, and hours inside an episode are serially dependent. No p-value was computed.

## 2. Disturbances

- `nominal`: No added disturbance. Same full episode as Phase 5.
- `observation_noise`: Gaussian noise on named sensors only: indoor and outdoor dry-bulb 0.5 °C, price forecasts 0.005 currency/kWh, storage SOC 0.05, occupant_count 0.5. Hour and day_type are not noised.
- `missing_observations`: Independent 15% dropout on indoor dry-bulb, outdoor dry-bulb, electricity price, electrical storage SOC, and occupant count, then last-observation carry-forward with 0.0 before any finite value.
- `cooling_actuator_fault`: Executed cooling_device command is multiplied by 0.5. Storage actions are unchanged. Seeds 1 and 2 were not run because the fault has no random draw.

## 3. Results

### nominal

Undisturbed reference for the deltas in the other scenarios. Seed 0 only.

| Controller | Status | kWh | Delta kWh vs nominal | Cost KPI | Mean violation | Delta violation |
| --- | --- | --- | --- | --- | --- | --- |
| business_as_usual | completed | 1096.9 | 0.0 | 0.382 | 98.2% | 0.0% |
| basic_rbc | completed | 4942.5 | 0.0 | 1.837 | 0.0% | 0.0% |
| comfort_price_rbc | completed | 2504.0 | 0.0 | 0.905 | 7.2% | 0.0% |
| random | completed | 4315.0 | 0.0 | 1.587 | 3.1% | 0.0% |
| independent_sac | completed | 2312.7 | 0.0 | 0.875 | 38.0% | 0.0% |
| fixed_constraint_independent_sac | completed | 2269.1 | 0.0 | 0.866 | 14.3% | 0.0% |
| central_sac | completed | 2012.0 | 0.0 | 0.730 | 60.8% | 0.0% |
| ctde_ppo | completed | 3708.3 | 0.0 | 1.338 | 6.6% | 0.0% |
| proposed_ctde_ppo_heuristic_filter | completed | 2502.6 | 0.0 | 0.947 | 11.2% | 0.0% |

### observation_noise

Seeds 0, 1, and 2. Table values are the mean of completed seeds.

| Controller | Status | kWh | Delta kWh vs nominal | Cost KPI | Mean violation | Delta violation |
| --- | --- | --- | --- | --- | --- | --- |
| business_as_usual | completed | 1096.9 | 0.0 | 0.382 | 98.2% | 0.0% |
| basic_rbc | completed | 4942.5 | 0.0 | 1.837 | 0.0% | 0.0% |
| comfort_price_rbc | completed | 2544.3 | 40.4 | 0.922 | 7.2% | -0.0% |
| random | completed | 4315.0 | 0.0 | 1.587 | 3.1% | 0.0% |
| independent_sac | completed | 2285.7 | -27.0 | 0.867 | 38.9% | 0.8% |
| fixed_constraint_independent_sac | completed | 2277.9 | 8.9 | 0.870 | 14.7% | 0.4% |
| central_sac | completed | 2006.3 | -5.6 | 0.727 | 59.3% | -1.5% |
| ctde_ppo | completed | 3711.5 | 3.2 | 1.341 | 6.6% | -0.0% |
| proposed_ctde_ppo_heuristic_filter | completed | 2542.1 | 39.5 | 0.960 | 10.6% | -0.6% |

### missing_observations

Seeds 0, 1, and 2. Imputation happens before the controller. Table values are means.

| Controller | Status | kWh | Delta kWh vs nominal | Cost KPI | Mean violation | Delta violation |
| --- | --- | --- | --- | --- | --- | --- |
| business_as_usual | completed | 1096.9 | 0.0 | 0.382 | 98.2% | 0.0% |
| basic_rbc | completed | 4942.5 | 0.0 | 1.837 | 0.0% | 0.0% |
| comfort_price_rbc | completed | 2549.5 | 45.6 | 0.924 | 8.0% | 0.8% |
| random | completed | 4315.0 | 0.0 | 1.587 | 3.1% | 0.0% |
| independent_sac | completed | 2317.3 | 4.6 | 0.877 | 37.9% | -0.1% |
| fixed_constraint_independent_sac | completed | 2305.6 | 36.6 | 0.879 | 17.0% | 2.7% |
| central_sac | completed | 2012.4 | 0.5 | 0.730 | 60.9% | 0.1% |
| ctde_ppo | completed | 3708.8 | 0.6 | 1.339 | 6.6% | -0.0% |
| proposed_ctde_ppo_heuristic_filter | completed | 2517.5 | 14.9 | 0.951 | 11.9% | 0.7% |

### cooling_actuator_fault

Deterministic actuator fault, seed 0 only. Seeds 1 and 2: not run.

| Controller | Status | kWh | Delta kWh vs nominal | Cost KPI | Mean violation | Delta violation |
| --- | --- | --- | --- | --- | --- | --- |
| business_as_usual | completed | 1096.9 | 0.0 | 0.382 | 98.2% | 0.0% |
| basic_rbc | completed | 2948.2 | -1994.3 | 1.075 | 9.8% | 9.8% |
| comfort_price_rbc | completed | 2291.6 | -212.4 | 0.818 | 21.9% | 14.7% |
| random | completed | 2836.6 | -1478.3 | 1.042 | 23.8% | 20.7% |
| independent_sac | completed | 1910.0 | -402.7 | 0.704 | 92.5% | 54.5% |
| fixed_constraint_independent_sac | completed | 2078.6 | -190.5 | 0.774 | 45.3% | 31.1% |
| central_sac | completed | 1769.7 | -242.3 | 0.628 | 87.1% | 26.2% |
| ctde_ppo | completed | 2332.5 | -1375.8 | 0.835 | 34.0% | 27.4% |
| proposed_ctde_ppo_heuristic_filter | completed | 2127.9 | -374.7 | 0.790 | 43.9% | 32.6% |

## 4. Limitations

- Nominal Phase 5 baselines are recomputed here on the same window so the disturbance comparison shares one code path.
- Phase 6 policies are loaded from gitignored checkpoints. A missing checkpoint is not run.
- Observation noise and missing observations use seeds 0, 1, and 2. The actuator fault is deterministic, so seeds 1 and 2 were not run for that disturbance.
- The statistical test is not run.
- The conformal filter remains a heuristic. It is not formally safe.
- Predicted TSV, when present, is diagnostic only. ASHRAE rows are not merged with CityLearn hours.
- Humidity is not a dynamically controlled state.
- Evaluation does not pass random_seed into CityLearnEnv. Passing it changes non-zero-action trajectories relative to Phase 5; business-as-usual does not change.

## 5. Rerun

```
.venv\Scripts\python.exe backend\scripts\phase7_robustness.py
```

Commit recorded by the script: `d94f2b4f46fe90381a24ce0ac83ff84a9738fb4e`
