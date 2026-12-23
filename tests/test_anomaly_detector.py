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


def test_kerc_pf_threshold_and_capped_penalty():
    from datetime import datetime, timedelta
    from gridpilot_engine.meter_ingestion import MeterReading

    lt3a = load_tariff_schedule(ROOT / "data" / "tariffs" / "kerc_hescom_lt3a_commercial_fy2627.json")
    base = datetime(2026, 5, 1, 0, 0)
    readings_087 = [
        MeterReading(
            interval_start=base + timedelta(minutes=15 * i),
            interval_end=base + timedelta(minutes=15 * (i + 1)),
            kwh=1.0,
            power_factor=0.87,
        )
        for i in range(96)
    ]

    # Default 0.90 flags PF=0.87; KERC 0.85 does NOT flag PF=0.87
    default_res = detect_anomalies(readings_087)
    assert any(f.anomaly_type == "low_power_factor" for f in default_res.findings)

    kerc_ok = detect_anomalies(readings_087, schedule=lt3a)
    assert not any(f.anomaly_type == "low_power_factor" for f in kerc_ok.findings)

    # PF=0.82 flags under KERC 0.85 using step penalty (3 steps * 2 paise = 6 paise/kWh <= 30 cap)
    readings_082 = [
        MeterReading(
            interval_start=base + timedelta(minutes=15 * i),
            interval_end=base + timedelta(minutes=15 * (i + 1)),
            kwh=1.0,
            power_factor=0.82,
        )
        for i in range(96)
    ]
    kerc_low = detect_anomalies(readings_082, schedule=lt3a)
    pf_finding = next(f for f in kerc_low.findings if f.anomaly_type == "low_power_factor")
    assert pf_finding.formula_id == "power_factor_step_penalty_v1"
    assert pf_finding.baseline_value == pytest.approx(0.85)
    assert pf_finding.estimated_monthly_rupee_impact.tag is ProvenanceTag.ESTIMATE
    # 96 kWh/day * 30 = 2880 kWh/mo; at 6 paise/kWh = ₹172.80 midpoint (far below 30p cap = ₹864)
    mid = (pf_finding.estimated_monthly_rupee_impact.low + pf_finding.estimated_monthly_rupee_impact.high) / 2.0
    assert mid == pytest.approx(172.8, abs=1.0)

    # Very low PF=0.60 hits the 30 paise/kWh cap (2880 * 0.30 = ₹864 midpoint)
    readings_060 = [
        MeterReading(
            interval_start=base + timedelta(minutes=15 * i),
            interval_end=base + timedelta(minutes=15 * (i + 1)),
            kwh=1.0,
            power_factor=0.60,
        )
        for i in range(96)
    ]
    kerc_capped = detect_anomalies(readings_060, schedule=lt3a)
    cap_finding = next(f for f in kerc_capped.findings if f.anomaly_type == "low_power_factor")
    cap_mid = (cap_finding.estimated_monthly_rupee_impact.low + cap_finding.estimated_monthly_rupee_impact.high) / 2.0
    assert cap_mid == pytest.approx(864.0, abs=1.0)
