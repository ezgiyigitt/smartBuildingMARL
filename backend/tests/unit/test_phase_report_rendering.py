"""Markdown reports must keep real numbers and the words 'not run'."""

from __future__ import annotations

import json
from pathlib import Path

from app.simulation.reporting import render_phase6_markdown, render_phase7_markdown, summarize_metrics

ROOT = Path(__file__).resolve().parents[3]


def test_summarize_metrics_marks_missing_violation_as_not_run() -> None:
    summary = summarize_metrics({"district": {}, "buildings": {}})
    assert summary["mean_setpoint_violation_rate"] == "not run"
    assert summary["diagnostic_comfort_tsv"]["status"] == "not run"


def test_phase6_markdown_prints_numbers_and_not_run() -> None:
    report = {
        "dataset_name": "citylearn_challenge_2023_phase_1",
        "building_class": "LSTMDynamicsBuilding",
        "cooling_device_present": True,
        "mappo": "not run",
        "reward": {
            "status": "documented_default_not_a_sensitivity_study",
            "sensitivity_study": False,
            "weights": {"energy": 1.0, "discomfort": 1.0},
            "discomfort_definition": "ComfortReward setpoint deviation",
            "note": "not a sensitivity study",
        },
        "runs": {
            "independent_sac": {
                "dev": {"status": "not run", "reason": "skipped"},
                "longer": {
                    "status": "completed",
                    "training": {"episodes": 3, "final_episode_return": -12.0},
                    "evaluation": {
                        "district_energy_kwh": 2504.5,
                        "citylearn_district_kpis": {"cost_total": 0.905, "carbon_emissions_total": 0.974},
                        "mean_setpoint_violation_rate": 0.072,
                    },
                },
            }
        },
        "phase5_reference": {"source": "artifacts/reports/phase5_baselines.json", "note": "reference", "runs": {}},
        "limitations": ["Only seed 0 was trained."],
    }
    text = render_phase6_markdown(report)
    assert "not run" in text
    assert "2504.5" in text
    assert "not a sensitivity study" in text
    assert "LSTMDynamicsBuilding" in text


def test_phase7_markdown_prints_delta_and_not_run() -> None:
    report = {
        "dataset_name": "citylearn_challenge_2023_phase_1",
        "window_note": "same window as Phase 5",
        "statistical_test": "not run",
        "statistical_test_reason": "serial dependence",
        "disturbance_definitions": {"observation_noise": "0.5 C indoor dry-bulb"},
        "scenarios": {
            "observation_noise": {
                "note": "mean of seeds",
                "controllers": {
                    "business_as_usual": {
                        "status": "completed",
                        "district_energy_kwh": 1100.0,
                        "delta_district_energy_kwh_vs_nominal": 0.0,
                        "citylearn_district_kpis": {"cost_total": 0.4},
                        "mean_setpoint_violation_rate": 0.98,
                        "delta_mean_setpoint_violation_rate_vs_nominal": 0.0,
                    },
                    "ctde_ppo": {"status": "not run", "reason": "checkpoint missing"},
                },
            }
        },
        "limitations": ["The statistical test is not run."],
    }
    text = render_phase7_markdown(report)
    assert "not run" in text
    assert "1100.0" in text
    assert "0.5 C indoor dry-bulb" in text


def test_phase_report_files_when_present() -> None:
    phase6 = ROOT / "artifacts" / "reports" / "phase6_marl.json"
    phase7 = ROOT / "artifacts" / "reports" / "phase7_robustness.json"
    if phase6.exists():
        payload = json.loads(phase6.read_text(encoding="utf-8"))
        assert payload["phase"] == 6
        assert payload["reward"]["sensitivity_study"] is False
        assert payload["mappo"] == "not run"
        assert payload["seeds_1_and_2"]["status"] == "separate file"
        assert payload["cooling_device_present"] is True
        text = (ROOT / "docs" / "PHASE6_REPORT.md").read_text(encoding="utf-8")
        assert "not run" in text
    if phase7.exists():
        payload = json.loads(phase7.read_text(encoding="utf-8"))
        assert payload["phase"] == 7
        assert payload["statistical_test"] == "not run"
        assert "observation_noise" in payload["scenarios"]
        assert "missing_observations" in payload["scenarios"]
        assert "cooling_actuator_fault" in payload["scenarios"]
        text = (ROOT / "docs" / "PHASE7_REPORT.md").read_text(encoding="utf-8")
        assert "not run" in text
