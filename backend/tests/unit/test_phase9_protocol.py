"""Phase 9 freezes the protocol and does not invent a result."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def _text(relative: str) -> str:
    return (ROOT / relative).read_text(encoding="utf-8")


def test_protocol_records_the_runs_that_exist() -> None:
    protocol = _text("EXPERIMENT_PROTOCOL.md")
    assert "No comparative experiments have been run" not in protocol
    assert "Comparative runs exist" in protocol
    assert "MAPPO: not run" in protocol
    assert "Statistical test: not run" in protocol
    assert "phase6_extra_seeds.json" in protocol
    assert "heuristic filter was not run on seeds 1 and 2" in protocol
    assert "not formally safe" in protocol


def test_extra_seeds_keep_the_filter_and_pvalue_unrun() -> None:
    report = json.loads(_text("artifacts/reports/phase6_extra_seeds.json"))
    assert report["statistical_test"] == "not run"
    assert report["mappo"] == "not run"
    assert report["does_not_replace"] == "artifacts/reports/phase6_marl.json"
    assert set(report["seeds"]) == {"1", "2"}
    assert report["seeds"]["1"]["heuristic_filter"]["status"] == "not run"
    assert isinstance(report["seeds"]["1"]["independent_sac"]["evaluation"]["district_energy_kwh"], float)


def test_phase9_report_points_at_artifacts_and_refuses_a_pvalue() -> None:
    report = _text("docs/PHASE9_REPORT.md")
    assert "artifacts/reports/phase6_marl.json" in report
    assert "artifacts/reports/phase7_robustness.json" in report
    assert "MAPPO: `not run`" in report
    assert "No p-value" in report
    assert "p <" not in report
    assert "p=" not in report
    lowered = report.lower()
    assert "significant" not in lowered
