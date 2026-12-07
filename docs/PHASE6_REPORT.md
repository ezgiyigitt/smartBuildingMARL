# Phase 6 Report: MARL / RL Controllers

Numbers in this file are copied from `artifacts/reports/phase6_marl.json`.
Cells that were not executed say `not run`.
Seeds 1 and 2 of the three learners are a separate run in `docs/PHASE6_EXTRA_SEEDS.md`. They do not replace this seed-0 table.

## 1. Live schema check

- Dataset: `citylearn_challenge_2023_phase_1`
- Schema: `data/raw/citylearn/citylearn_challenge_2023_phase_1/schema.json`
- Building class: `LSTMDynamicsBuilding`
- Buildings: `['Building_1', 'Building_2', 'Building_3']`
- Active actions: `['dhw_storage', 'electrical_storage', 'cooling_device']`
- `cooling_device` present: `True`
- Full-window timesteps: `720`

## 2. Reward

This is a documented default, not a sensitivity study.

- Status: `documented_default_not_a_sensitivity_study`
- Weights: `{'energy': 1.0, 'cost': 0.0, 'carbon': 0.0, 'discomfort': 1.0, 'peak': 0.0, 'constraint_violation': 0.0}`
- Sensitivity study: `False`
- Discomfort term: citylearn.reward_function.ComfortReward setpoint deviation. Not an ASHRAE TSV and not a comfort vote inside the simulator.
- Note: Weights were not selected by a sensitivity study. Cost, carbon, peak, and constraint_violation stay at 0 in the scalar; cost and carbon are still logged as CityLearn KPIs.

## 3. Algorithms

- MAPPO: `not run`
- Reason: CityLearn 3.5.0 exposes citylearn.agents.sac.SAC and citylearn.agents.marlisa.MARLISA, not MAPPO. This controller is a clipped-surrogate PPO with a shared actor and a centralized value function. It is not recorded as MAPPO.
- Independent SAC: `citylearn.agents.sac.SAC` with `central_agent=False` (one actor-critic per building).
- Single-agent RL: `citylearn.agents.sac.SAC` with `central_agent=True`.
- Proposed controller: parameter-sharing CTDE PPO, evaluated with and without the heuristic conformal filter.
- Fixed-constraint controller: independent SAC plus a 0.5 °C setpoint band on the cooling action.

## 4. Development runs

Short episodes for debugging. Do not compare these kilowatt-hours with the 720-step Phase 5 table.

| Run | Status | Episodes | Train return (last) | Eval kWh | Cost KPI | Carbon KPI | Mean violation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| independent_sac | completed | 2 | -2360.4 | 155.5 | 0.785 | 0.799 | 46.8% |
| central_sac | completed | 2 | -2394.2 | 154.3 | 0.777 | 0.790 | 47.5% |
| ctde_ppo | completed | 2 | -20633.9 | 228.7 | 1.148 | 1.165 | 17.7% |

## 5. Longer deterministic evaluation

Same schema window as Phase 5 (full `citylearn_challenge_2023_phase_1` episode). Training returns include exploration. The table is a separate deterministic evaluation.

| Run | Status | Episodes | Train return (last) | Eval kWh | Cost KPI | Carbon KPI | Mean violation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| independent_sac | completed | 3 | -6863.6 | 2312.7 | 0.875 | 0.893 | 38.0% |
| central_sac | completed | 3 | -13153.3 | 2012.0 | 0.730 | 0.749 | 60.8% |
| ctde_ppo | completed | 6 | -745958.2 | 3708.3 | 1.338 | 1.401 | 6.6% |

## 6. Phase 5 reference (not recomputed)

Source: `artifacts/reports/phase5_baselines.json`. Undisturbed Phase 5 baselines on the same schema and full episode. Not recomputed in Phase 6.

| Baseline | Status | kWh | Cost KPI | Carbon KPI | Mean violation |
| --- | --- | --- | --- | --- | --- |
| business_as_usual | completed | 1096.9 | 0.382 | 0.408 | 98.2% |
| basic_rbc | completed | 4942.5 | 1.837 | 1.881 | 0.0% |
| comfort_price_rbc | completed | 2504.0 | 0.905 | 0.974 | 7.2% |
| random | completed | 4315.0 | 1.587 | 1.634 | 3.1% |

## 7. Heuristic filter and fixed constraint

Proposed filter: status `completed`, formal safety claim `False`, interventions `1580`, evaluations `2157`.

Diagnostic transfer only. The Phase 4 split-conformal quantile was fit on ASHRAE buildings using ta, rh, and t_out. It is not a CityLearn calibration, exchangeability does not hold under closed-loop control, and the filter is not formally safe. Indoor relative humidity is the dataset CSV column, not a dynamically controlled state. ASHRAE rows are not merged with CityLearn timesteps.

Fixed constraint: status `completed`, overrides `639`, evaluations `2157`.

## 8. Diagnostic TSV

Predicted TSV is a diagnostic transfer of the Phase 3/4 random forest on ta, rh, and t_out. It is not a measured comfort vote. Humidity is the building CSV column, not a controlled state. ASHRAE rows are not merged with CityLearn timesteps.

Predicted TSV is not an occupant vote collected inside CityLearn, and ASHRAE subjects are not row-merged with simulation hours.

## 9. Limitations

- Reward weights are a documented default, not a sensitivity study.
- MAPPO was not run. The shared-actor controller is a CTDE PPO variant.
- Development episodes are short and are not comparable to the 720-step Phase 5 table.
- Only seed 0 was trained.
- The conformal filter is heuristic. It is not formally safe.
- Predicted TSV is diagnostic only and is not an in-simulator comfort vote.
- Indoor relative humidity is not a dynamically controlled state.
- Checkpoints under experiments/runs are gitignored. Retrain with the command in this report.
- Training environments receive CityLearn random_seed. Deterministic evaluation does not, because that seed changes non-zero-action trajectories relative to the unseeded Phase 5 window. Business-as-usual is unchanged by the seed.
- CityLearn reports time_steps=720 at construction. After the episode, env.time_step is 719, which matches the Phase 5 metrics.json files.

## 10. Retrain

Policy weights are gitignored (`*.pth`, `experiments/runs/**`).

```
.venv\Scripts\python.exe backend\scripts\phase6_train.py
```

Commit recorded by the script: `d94f2b4f46fe90381a24ce0ac83ff84a9738fb4e`
