"""Render Phase 6 and Phase 7 Markdown from report JSON only.

Missing or failed runs stay the string ``not run``. This module does not invent
metrics.
"""

from __future__ import annotations

from typing import Any


def summarize_metrics(metrics: dict[str, Any]) -> dict[str, Any]:
    """Compact KPI summary. Diagnostic TSV is copied through unchanged."""
    buildings_in = metrics.get("buildings") or {}
    buildings: dict[str, Any] = {}
    violation_rates: list[float] = []
    occupant_weighted = 0.0
    for name, info in buildings_in.items():
        buildings[name] = {
            "electricity_consumption_kwh": info.get("electricity_consumption_kwh"),
            "mean_indoor_temperature_c": info.get("mean_indoor_temperature_c"),
            "setpoint_violation_rate": info.get("setpoint_violation_rate"),
            "max_overheat_delta_c": info.get("max_overheat_delta_c"),
            "occupant_weighted_violation_degree_hours": info.get("occupant_weighted_violation_degree_hours"),
        }
        rate = info.get("setpoint_violation_rate")
        if isinstance(rate, (int, float)):
            violation_rates.append(float(rate))
        weighted = info.get("occupant_weighted_violation_degree_hours")
        if isinstance(weighted, (int, float)):
            occupant_weighted += float(weighted)
    district = metrics.get("district") or {}
    return {
        "timesteps": metrics.get("timesteps"),
        "district_energy_kwh": district.get("total_electricity_consumption_kwh"),
        "citylearn_district_kpis": district.get("citylearn_kpis") or {},
        "mean_setpoint_violation_rate": (
            float(sum(violation_rates) / len(violation_rates)) if violation_rates else "not run"
        ),
        "occupant_weighted_violation_degree_hours": occupant_weighted if buildings else "not run",
        "buildings": buildings,
        "diagnostic_comfort_tsv": metrics.get("diagnostic_comfort_tsv") or {"status": "not run"},
        "episode_return": metrics.get("episode_return", "not run"),
    }


def render_phase6_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Phase 6 Report: MARL / RL Controllers",
        "",
        "Numbers in this file are copied from `artifacts/reports/phase6_marl.json`.",
        "Cells that were not executed say `not run`.",
        "",
        "## 1. Live schema check",
        "",
        f"- Dataset: `{_get(report, 'dataset_name')}`",
        f"- Schema: `{_get(report, 'schema_path')}`",
        f"- Building class: `{_get(report, 'building_class')}`",
        f"- Buildings: `{_get(report, 'building_names')}`",
        f"- Active actions: `{_get(report, 'action_names')}`",
        f"- `cooling_device` present: `{_get(report, 'cooling_device_present')}`",
        f"- Full-window timesteps: `{_get(report, 'full_window_timesteps')}`",
        "",
        "## 2. Reward",
        "",
        "This is a documented default, not a sensitivity study.",
        "",
        f"- Status: `{_get(report, 'reward', 'status')}`",
        f"- Weights: `{_get(report, 'reward', 'weights')}`",
        f"- Sensitivity study: `{_get(report, 'reward', 'sensitivity_study')}`",
        f"- Discomfort term: {_get(report, 'reward', 'discomfort_definition')}",
        f"- Note: {_get(report, 'reward', 'note')}",
        "",
        "## 3. Algorithms",
        "",
        f"- MAPPO: `{_get(report, 'mappo')}`",
        f"- Reason: {_get(report, 'mappo_reason')}",
        "- Independent SAC: `citylearn.agents.sac.SAC` with `central_agent=False` (one actor-critic per building).",
        "- Single-agent RL: `citylearn.agents.sac.SAC` with `central_agent=True`.",
        "- Proposed controller: parameter-sharing CTDE PPO, evaluated with and without the heuristic conformal filter.",
        "- Fixed-constraint controller: independent SAC plus a 0.5 °C setpoint band on the cooling action.",
        "",
        "## 4. Development runs",
        "",
        "Short episodes for debugging. Do not compare these kilowatt-hours with the 720-step Phase 5 table.",
        "",
        _markdown_table(_run_rows(report, "dev")),
        "",
        "## 5. Longer deterministic evaluation",
        "",
        "Same schema window as Phase 5 (full `citylearn_challenge_2023_phase_1` episode). "
        "Training returns include exploration. The table is a separate deterministic evaluation.",
        "",
        _markdown_table(_run_rows(report, "longer")),
        "",
        "## 6. Phase 5 reference (not recomputed)",
        "",
        f"Source: `{_get(report, 'phase5_reference', 'source')}`. {_get(report, 'phase5_reference', 'note')}",
        "",
        _markdown_table(_phase5_rows(report)),
        "",
        "## 7. Heuristic filter and fixed constraint",
        "",
        _filter_section(report),
        "",
        "## 8. Diagnostic TSV",
        "",
        _get(report, "diagnostic_tsv_warning"),
        "",
        "Predicted TSV is not an occupant vote collected inside CityLearn, and ASHRAE subjects are not row-merged with simulation hours.",
        "",
        "## 9. Limitations",
        "",
    ]
    for item in report.get("limitations") or ["not run"]:
        lines.append(f"- {item}")
    lines.extend(
        [
            "",
            "## 10. Retrain",
            "",
            "Policy weights are gitignored (`*.pth`, `experiments/runs/**`).",
            "",
            "```",
            _get(report, "retrain_command"),
            "```",
            "",
            f"Commit recorded by the script: `{_get(report, 'git_commit')}`",
            "",
        ]
    )
    return "\n".join(lines)


def render_phase7_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Phase 7 Report: Disturbance Robustness",
        "",
        "Numbers in this file are copied from `artifacts/reports/phase7_robustness.json`.",
        "Comparisons that were not executed say `not run`.",
        "",
        "## 1. Window and policies",
        "",
        f"- Dataset: `{_get(report, 'dataset_name')}`",
        f"- Window: {_get(report, 'window_note')}",
        f"- Timesteps: `{_get(report, 'timesteps')}`",
        f"- Phase 6 policies: {_get(report, 'phase6_policy_note')}",
        f"- Statistical test: `{_get(report, 'statistical_test')}`",
        f"- Reason: {_get(report, 'statistical_test_reason')}",
        "",
        "## 2. Disturbances",
        "",
    ]
    disturbances = report.get("disturbance_definitions") or {}
    if not disturbances:
        lines.append("not run")
    for name, definition in disturbances.items():
        lines.append(f"- `{name}`: {definition}")
    lines.extend(["", "## 3. Results", ""])
    scenarios = report.get("scenarios") or {}
    if not scenarios:
        lines.append("not run")
        lines.append("")
    for name, scenario in scenarios.items():
        lines.append(f"### {name}")
        lines.append("")
        lines.append(_get(scenario, "note"))
        lines.append("")
        lines.append(_markdown_table(_scenario_rows(scenario)))
        lines.append("")
    lines.extend(["## 4. Limitations", ""])
    for item in report.get("limitations") or ["not run"]:
        lines.append(f"- {item}")
    lines.extend(
        [
            "",
            "## 5. Rerun",
            "",
            "```",
            _get(report, "rerun_command"),
            "```",
            "",
            f"Commit recorded by the script: `{_get(report, 'git_commit')}`",
            "",
        ]
    )
    return "\n".join(lines)


def _run_rows(report: dict[str, Any], stage: str) -> list[list[str]]:
    header = ["Run", "Status", "Episodes", "Train return (last)", "Eval kWh", "Cost KPI", "Carbon KPI", "Mean violation"]
    rows = [header]
    runs = report.get("runs") or {}
    for name, payload in runs.items():
        if not isinstance(payload, dict):
            continue
        block = payload.get(stage)
        if not isinstance(block, dict):
            continue
        evaluation = block.get("evaluation") if isinstance(block.get("evaluation"), dict) else {}
        training = block.get("training") if isinstance(block.get("training"), dict) else {}
        kpis = evaluation.get("citylearn_district_kpis") if isinstance(evaluation, dict) else {}
        if not isinstance(kpis, dict):
            kpis = {}
        rows.append(
            [
                name,
                str(block.get("status", "not run")),
                _fmt(training.get("episodes"), 0),
                _fmt(training.get("final_episode_return"), 1),
                _fmt(evaluation.get("district_energy_kwh"), 1),
                _fmt(kpis.get("cost_total"), 3),
                _fmt(kpis.get("carbon_emissions_total"), 3),
                _fmt_rate(evaluation.get("mean_setpoint_violation_rate")),
            ]
        )
    if len(rows) == 1:
        rows.append(["not run", "not run", "not run", "not run", "not run", "not run", "not run", "not run"])
    return rows


def _phase5_rows(report: dict[str, Any]) -> list[list[str]]:
    header = ["Baseline", "Status", "kWh", "Cost KPI", "Carbon KPI", "Mean violation"]
    rows = [header]
    reference = report.get("phase5_reference") if isinstance(report.get("phase5_reference"), dict) else {}
    runs = reference.get("runs") if isinstance(reference, dict) else None
    if not isinstance(runs, dict) or not runs:
        rows.append(["not run", "not run", "not run", "not run", "not run", "not run"])
        return rows
    for name, payload in runs.items():
        if not isinstance(payload, dict):
            rows.append([name, "not run", "not run", "not run", "not run", "not run"])
            continue
        kpis = payload.get("citylearn_district_kpis") if isinstance(payload.get("citylearn_district_kpis"), dict) else {}
        rows.append(
            [
                name,
                str(payload.get("status", "completed")),
                _fmt(payload.get("district_energy_kwh"), 1),
                _fmt(kpis.get("cost_total"), 3),
                _fmt(kpis.get("carbon_emissions_total"), 3),
                _fmt_rate(payload.get("mean_setpoint_violation_rate")),
            ]
        )
    return rows


def _scenario_rows(scenario: dict[str, Any]) -> list[list[str]]:
    header = ["Controller", "Status", "kWh", "Delta kWh vs nominal", "Cost KPI", "Mean violation", "Delta violation"]
    rows = [header]
    controllers = scenario.get("controllers") if isinstance(scenario.get("controllers"), dict) else {}
    if not controllers:
        rows.append(["not run", "not run", "not run", "not run", "not run", "not run", "not run"])
        return rows
    for name, payload in controllers.items():
        if not isinstance(payload, dict):
            rows.append([name, "not run", "not run", "not run", "not run", "not run", "not run"])
            continue
        kpis = payload.get("citylearn_district_kpis") if isinstance(payload.get("citylearn_district_kpis"), dict) else {}
        rows.append(
            [
                name,
                str(payload.get("status", "not run")),
                _fmt(payload.get("district_energy_kwh"), 1),
                _fmt(payload.get("delta_district_energy_kwh_vs_nominal"), 1),
                _fmt(kpis.get("cost_total"), 3),
                _fmt_rate(payload.get("mean_setpoint_violation_rate")),
                _fmt_rate(payload.get("delta_mean_setpoint_violation_rate_vs_nominal")),
            ]
        )
    return rows


def _filter_section(report: dict[str, Any]) -> str:
    proposed = (report.get("runs") or {}).get("proposed_ctde_ppo_heuristic_filter")
    fixed = (report.get("runs") or {}).get("fixed_constraint_independent_sac")
    chunks = []
    if not isinstance(proposed, dict):
        chunks.append("Proposed filter: not run")
    else:
        info = proposed.get("filter") if isinstance(proposed.get("filter"), dict) else {"status": proposed.get("status", "not run")}
        chunks.append(
            "Proposed filter: "
            f"status `{proposed.get('status', 'not run')}`, "
            f"formal safety claim `{info.get('formal_safety_claim', info.get('formally_safe', 'not run'))}`, "
            f"interventions `{info.get('interventions', 'not run')}`, "
            f"evaluations `{info.get('evaluations', 'not run')}`."
        )
        if info.get("domain_shift_warning"):
            chunks.append(str(info["domain_shift_warning"]))
    if not isinstance(fixed, dict):
        chunks.append("Fixed constraint: not run")
    else:
        info = fixed.get("constraint") if isinstance(fixed.get("constraint"), dict) else {}
        chunks.append(
            "Fixed constraint: "
            f"status `{fixed.get('status', 'not run')}`, "
            f"overrides `{info.get('overrides', 'not run')}`, "
            f"evaluations `{info.get('evaluations', 'not run')}`."
        )
    return "\n\n".join(chunks)


def _markdown_table(rows: list[list[str]]) -> str:
    if not rows:
        return "not run"
    header = "| " + " | ".join(rows[0]) + " |"
    sep = "| " + " | ".join("---" for _ in rows[0]) + " |"
    body = ["| " + " | ".join(row) + " |" for row in rows[1:]]
    return "\n".join([header, sep, *body])


def _fmt(value: Any, digits: int) -> str:
    if value is None or value == "not run":
        return "not run"
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return f"{float(value):.{digits}f}"
    return "not run"


def _fmt_rate(value: Any) -> str:
    if value is None or value == "not run":
        return "not run"
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)):
        return f"{float(value) * 100:.1f}%"
    return "not run"


def _get(payload: dict[str, Any], *keys: str) -> str:
    current: Any = payload
    for key in keys:
        if not isinstance(current, dict) or key not in current:
            return "not run"
        current = current[key]
    if current is None:
        return "not run"
    return str(current)
