"""Unit tests for deterministic load & tariff anomaly detector."""

from pathlib import Path

import pytest

from gridpilot_engine import (
    ProvenanceTag,
    detect_anomalies,
    load_tariff_schedule,
    parse_meter_csv_file,
)

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "data" / "fixtures" / "sample_meter_7d_15min.csv"
TARIFF = ROOT / "data" / "tariffs" / "sample_residential_placeholder.json"


def test_detects_overnight_drift_peak_and_low_pf_on_fixture():
    schedule = load_tariff_schedule(TARIFF)
    ingested = parse_meter_csv_file(FIXTURE, timestamp_convention="interval_end")
    result = detect_anomalies(ingested.readings, schedule=schedule, pf_threshold=0.90)

    types = {f.anomaly_type for f in result.findings}
    assert "overnight_baseload_drift" in types
    assert "low_power_factor" in types
    assert "peak_window_concentration" in types

    for finding in result.findings:
        impact = finding.estimated_monthly_rupee_impact
        assert impact.tag is ProvenanceTag.ESTIMATE
        assert 0.0 <= impact.low <= impact.high
        assert finding.formula_id
        assert finding.evidence_window

    # Check high severity is ranked before low/medium
    sev_rank = {"high": 3, "medium": 2, "low": 1}
    ranks = [sev_rank[f.severity] for f in result.findings]
    assert ranks == sorted(ranks, reverse=True)


def test_empty_readings_and_invalid_threshold():
    empty = detect_anomalies([])
    assert empty.findings == ()
    assert empty.reading_count == 0

    with pytest.raises(ValueError):
        detect_anomalies([], pf_threshold=0.0)
    with pytest.raises(ValueError):
        detect_anomalies([], base_rate_per_kwh=-1.0)
