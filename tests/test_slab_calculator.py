"""Unit tests verifying slab monotonicity, zero-negative bounds, and energy conservation."""

from pathlib import Path

import pytest

from gridpilot_engine import ProvenanceTag, calculate_progressive_bill, load_tariff_schedule

TARIFF_DIR = Path(__file__).resolve().parent.parent / "data" / "tariffs"


@pytest.fixture
def residential_schedule():
    return load_tariff_schedule(TARIFF_DIR / "sample_residential_placeholder.json")


def test_slab_energy_conservation_and_exact_math(residential_schedule):
    # 350 kWh: 100 @ 3 + 200 @ 5 + 50 @ 8 = 300 + 1000 + 400 = 1700 energy
    # fixed: 2 kW * 100 = 200; fuel: 350 * 0.5 = 175; subtotal = 2075; tax 5% = 103.75; total = 2178.75
    res = calculate_progressive_bill(residential_schedule, consumption_kwh=350.0, sanctioned_load_kw=2.0)

    allocated_sum = sum(item.allocated_kwh for item in res.slab_breakdown)
    assert allocated_sum == pytest.approx(res.billed_kwh, abs=1e-6)
    assert res.energy_charge == pytest.approx(1700.0, abs=1e-6)
    assert res.fixed_charge == pytest.approx(200.0, abs=1e-6)
    assert res.fuel_adjustment_charge == pytest.approx(175.0, abs=1e-6)
    assert res.subtotal_before_tax == pytest.approx(2075.0, abs=1e-6)
    assert res.tax_amount == pytest.approx(103.75, abs=1e-6)
    assert res.total_bill == pytest.approx(2178.75, abs=1e-6)
    assert res.marginal_rate_per_kwh == pytest.approx(8.0, abs=1e-6)
    assert res.is_placeholder_sample is True
    assert res.provenance.entries["total_bill"].provenance.tag is ProvenanceTag.COMPUTED
    assert res.provenance.entries["total_bill"].provenance.is_placeholder_sample is True


def test_slab_monotonicity_and_boundary_continuity(residential_schedule):
    samples = [0.0, 50.0, 99.99, 100.0, 100.01, 200.0, 299.99, 300.0, 300.01, 500.0, 1000.0]
    results = [calculate_progressive_bill(residential_schedule, kwh, sanctioned_load_kw=1.0) for kwh in samples]

    for prev, curr in zip(results, results[1:]):
        assert curr.energy_charge >= prev.energy_charge
        assert curr.total_bill >= prev.total_bill
        assert curr.marginal_rate_per_kwh >= prev.marginal_rate_per_kwh
        assert sum(s.allocated_kwh for s in curr.slab_breakdown) == pytest.approx(curr.billed_kwh, abs=1e-6)

    # Check continuity around the 100 kWh and 300 kWh boundaries (no sudden step jump)
    b100_lo = calculate_progressive_bill(residential_schedule, 99.99, sanctioned_load_kw=1.0)
    b100_hi = calculate_progressive_bill(residential_schedule, 100.01, sanctioned_load_kw=1.0)
    assert (b100_hi.energy_charge - b100_lo.energy_charge) == pytest.approx(0.01 * 3.0 + 0.01 * 5.0, abs=1e-4)

    b300_lo = calculate_progressive_bill(residential_schedule, 299.99, sanctioned_load_kw=1.0)
    b300_hi = calculate_progressive_bill(residential_schedule, 300.01, sanctioned_load_kw=1.0)
    assert (b300_hi.energy_charge - b300_lo.energy_charge) == pytest.approx(0.01 * 5.0 + 0.01 * 8.0, abs=1e-4)


def test_zero_and_negative_bounds(residential_schedule):
    zero = calculate_progressive_bill(residential_schedule, consumption_kwh=0.0, sanctioned_load_kw=0.0)
    assert zero.energy_charge == 0.0
    assert zero.fixed_charge == 0.0
    assert zero.fuel_adjustment_charge == 0.0
    assert zero.tax_amount == 0.0
    assert zero.total_bill == 0.0
    assert zero.effective_rate_per_kwh == 0.0

    with pytest.raises(ValueError):
        calculate_progressive_bill(residential_schedule, consumption_kwh=-0.01, sanctioned_load_kw=1.0)

    with pytest.raises(ValueError):
        calculate_progressive_bill(residential_schedule, consumption_kwh=10.0, sanctioned_load_kw=-1.0)


def test_kerc_hescom_lt1_and_lt3a_exact_math_and_surcharge_overrides():
    lt1 = load_tariff_schedule(TARIFF_DIR / "kerc_hescom_lt1_domestic_fy2627.json")
    # 200 kWh, 2 kW: energy=1160, fixed=300, subtotal=1460, tax 9%=131.40, total=1591.40
    res_lt1 = calculate_progressive_bill(lt1, consumption_kwh=200.0, sanctioned_load_kw=2.0)
    assert res_lt1.is_placeholder_sample is False
    assert res_lt1.energy_charge == pytest.approx(1160.0)
    assert res_lt1.fixed_charge == pytest.approx(300.0)
    assert res_lt1.tax_amount == pytest.approx(131.40)
    assert res_lt1.total_bill == pytest.approx(1591.40)
    assert res_lt1.fppca_charge == pytest.approx(0.0)
    assert res_lt1.true_up_charge == pytest.approx(0.0)
    assert res_lt1.power_factor_threshold == pytest.approx(0.85)
    assert res_lt1.provenance.entries["tariff_schedule_rate"].provenance.tag is ProvenanceTag.VERIFIED

    # Override FPPCA & true-up: strictly per consumed kWh (not scaled by ToD)
    lt3a = load_tariff_schedule(TARIFF_DIR / "kerc_hescom_lt3a_commercial_fy2627.json")
    res_lt3a = calculate_progressive_bill(
        lt3a,
        consumption_kwh=100.0,
        sanctioned_load_kw=3.0,
        fppca_per_kwh=0.25,
        true_up_per_kwh=0.10,
    )
    assert res_lt3a.energy_charge == pytest.approx(680.0)
    assert res_lt3a.fixed_charge == pytest.approx(645.0)
    assert res_lt3a.fppca_charge == pytest.approx(25.0)
    assert res_lt3a.true_up_charge == pytest.approx(10.0)
    assert res_lt3a.tax_amount == pytest.approx(0.0)
    assert res_lt3a.total_bill == pytest.approx(1360.0)
    assert res_lt3a.provenance.entries["fppca_rate"].provenance.tag is ProvenanceTag.USER_INPUT
    assert res_lt3a.provenance.entries["true_up_rate"].provenance.tag is ProvenanceTag.USER_INPUT
