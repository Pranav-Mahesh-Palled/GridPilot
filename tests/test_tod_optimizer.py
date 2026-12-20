"""Unit tests verifying ToD energy conservation, constraints, and non-negative bounds."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from gridpilot_engine import (
    FlexibleLoad,
    ProvenanceTag,
    load_tariff_schedule,
    optimize_tod_schedule,
)

TARIFF_DIR = Path(__file__).resolve().parent.parent / "data" / "tariffs"


@pytest.fixture
def commercial_schedule():
    return load_tariff_schedule(TARIFF_DIR / "sample_commercial_tod_placeholder.json")


def test_tod_energy_conservation_and_savings(commercial_schedule):
    loads = [
        FlexibleLoad(
            load_id="ev-1",
            name="EV Charger",
            energy_kwh=12.0,
            max_power_kw=4.0,
            allowed_hours=tuple(range(24)),
            baseline_hours=(18, 19, 20),  # peak evening (multiplier 1.35)
        ),
        FlexibleLoad(
            load_id="pump-1",
            name="Water Pump",
            energy_kwh=4.0,
            max_power_kw=2.0,
            allowed_hours=(6, 7, 8, 9, 10, 11, 12, 13, 18, 19),
            baseline_hours=(18, 19),
        ),
    ]
    baseload = [0.5] * 24

    res = optimize_tod_schedule(
        commercial_schedule,
        loads=loads,
        base_rate_per_kwh=10.0,
        max_hourly_kwh=5.0,
        fixed_hourly_baseload_kwh=baseload,
    )

    expected_total = 12.0 + 4.0 + sum(baseload)
    assert res.total_energy_kwh == pytest.approx(expected_total, abs=1e-6)
    assert sum(res.baseline_hourly_kwh) == pytest.approx(expected_total, abs=1e-6)
    assert sum(res.optimized_hourly_kwh) == pytest.approx(expected_total, abs=1e-6)

    # Zero-negative & grid cap invariants
    assert all(v >= 0.0 for v in res.baseline_hourly_kwh)
    assert all(v >= 0.0 for v in res.optimized_hourly_kwh)
    assert all(v <= 5.0 + 1e-6 for v in res.optimized_hourly_kwh)
    assert res.estimated_savings > 0.0
    assert res.optimized_cost <= res.baseline_cost

    # Per-load energy conservation & allowed-hour enforcement
    load_map = {ld.load_id: ld for ld in loads}
    for alloc in res.allocations:
        ld = load_map[alloc.load_id]
        assert sum(alloc.baseline_hourly_kwh) == pytest.approx(ld.energy_kwh, abs=1e-6)
        assert sum(alloc.optimized_hourly_kwh) == pytest.approx(ld.energy_kwh, abs=1e-6)
        for h, val in enumerate(alloc.optimized_hourly_kwh):
            if val > 1e-6:
                assert h in ld.allowed_hours
                assert val <= ld.max_power_kw + 1e-6

    assert res.is_placeholder_sample is True
    assert res.provenance.entries["estimated_savings"].provenance.tag is ProvenanceTag.COMPUTED


def test_zero_energy_and_negative_bounds(commercial_schedule):
    zero_load = FlexibleLoad(
        load_id="idle",
        name="Zero Load",
        energy_kwh=0.0,
        max_power_kw=1.0,
        allowed_hours=(10, 11),
    )
    res = optimize_tod_schedule(commercial_schedule, loads=[zero_load], base_rate_per_kwh=8.0)
    assert res.total_energy_kwh == 0.0
    assert res.baseline_cost == 0.0
    assert res.optimized_cost == 0.0
    assert res.estimated_savings == 0.0

    with pytest.raises(ValidationError):
        FlexibleLoad(
            load_id="neg",
            name="Negative",
            energy_kwh=-1.0,
            max_power_kw=1.0,
            allowed_hours=(0,),
        )

    with pytest.raises(ValueError):
        optimize_tod_schedule(commercial_schedule, loads=[zero_load], base_rate_per_kwh=-5.0)

    with pytest.raises(ValueError):
        optimize_tod_schedule(
            commercial_schedule,
            loads=[zero_load],
            base_rate_per_kwh=8.0,
            max_hourly_kwh=-1.0,
        )


def test_infeasible_grid_cap_raises(commercial_schedule):
    load = FlexibleLoad(
        load_id="big",
        name="Heavy Load",
        energy_kwh=6.0,
        max_power_kw=3.0,
        allowed_hours=(10, 11),
    )
    with pytest.raises(ValueError, match="Infeasible schedule"):
        optimize_tod_schedule(
            commercial_schedule,
            loads=[load],
            base_rate_per_kwh=10.0,
            max_hourly_kwh=2.0,
        )
