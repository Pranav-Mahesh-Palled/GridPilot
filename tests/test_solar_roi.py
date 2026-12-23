"""Unit tests for rooftop solar + optional battery ROI & subsidy engine."""

from pathlib import Path

import pytest

from gridpilot_engine import (
    BatteryConfig,
    ProvenanceTag,
    SolarRoiRequest,
    compute_subsidy_amount,
    evaluate_solar_roi,
    load_subsidy_policy,
    load_tariff_schedule,
)

ROOT = Path(__file__).resolve().parent.parent
POLICY_PATH = ROOT / "data" / "policies" / "solar_subsidy_sample.json"
COMMERCIAL_TOD = ROOT / "data" / "tariffs" / "sample_commercial_tod_placeholder.json"


def test_subsidy_policy_metadata_and_tiered_math():
    policy = load_subsidy_policy(POLICY_PATH)
    assert policy.effective_until == "2027-03-31"
    assert policy.application_status == "reopening_scheduled_per_mnre_om"
    assert policy.source_url == "https://pmsuryaghar.gov.in/"

    # Residential: 30000/kW <= 2 kW, 18000/kW 2..3 kW, cap 78000
    assert compute_subsidy_amount(policy, 2.0, consumer_type="residential") == 60000.0
    assert compute_subsidy_amount(policy, 3.0, consumer_type="residential") == 78000.0
    assert compute_subsidy_amount(policy, 5.0, consumer_type="residential") == 78000.0
    assert compute_subsidy_amount(policy, 3.0, consumer_type="residential", is_special_state=True) == 85800.0

    # GHS/RWA: 18000/kW up to 500 kW at 3 kW/house
    assert compute_subsidy_amount(policy, 100.0, consumer_type="ghs_rwa", households_count=20) == 60 * 18000.0
    assert compute_subsidy_amount(policy, 600.0, consumer_type="ghs_rwa", households_count=300) == 500 * 18000.0


def test_dual_view_bands_25y_curve_and_tod_energy_only():
    policy = load_subsidy_policy(POLICY_PATH)
    tod = load_tariff_schedule(COMMERCIAL_TOD)

    req = SolarRoiRequest(
        roof_area_sqm=50.0,
        system_size_kw=3.0,
        unit_capex_per_kw=55000.0,
        annual_yield_kwh_per_kw=1450.0,
        tariff_rate_per_kwh=8.0,
        battery=BatteryConfig(capacity_kwh=5.0, round_trip_efficiency=0.90, cycle_cost_per_kwh=1.0),
    )
    res = evaluate_solar_roi(req, policy=policy, tod_schedule=tod)

    assert set(res.unsubsidized.keys()) == {"conservative", "base", "optimistic"}
    assert set(res.subsidized.keys()) == {"conservative", "base", "optimistic"}
    assert len(res.unsubsidized["base"].annual_generation_kwh_25y) == 25
    assert len(res.subsidized["base"].annual_generation_kwh_25y) == 25

    # Solar midday window (10:00..15:59) in sample commercial pack has multiplier 0.75
    assert res.tod_energy_multiplier_applied == pytest.approx(0.75, abs=1e-4)

    # Subsidized payback must be strictly faster than unsubsidized payback
    sub_pb = res.subsidized["base"].simple_payback_years
    unsub_pb = res.unsubsidized["base"].simple_payback_years
    assert sub_pb is not None and unsub_pb is not None
    assert sub_pb < unsub_pb

    # ESTIMATE assumption ranges must be populated
    assert res.assumption_ranges["annual_yield_kwh_per_kw"].tag is ProvenanceTag.ESTIMATE
    assert res.assumption_ranges["self_consumption_ratio"].tag is ProvenanceTag.ESTIMATE
    assert res.policy_effective_until == "2027-03-31"
    assert res.policy_risk_note
