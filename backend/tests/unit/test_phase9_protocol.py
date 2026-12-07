"""Phase 9 freezes the protocol and does not invent a result."""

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
    assert "Seeds 1 and 2 of training were not run" in protocol
    assert "not formally safe" in protocol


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
