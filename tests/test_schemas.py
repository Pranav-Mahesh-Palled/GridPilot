"""Unit tests for TariffSchedule Pydantic validation and placeholder packs."""

from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError

from gridpilot_engine import TariffSchedule, TariffSlab, TodWindow, load_tariff_schedule

TARIFF_DIR = Path(__file__).resolve().parent.parent / "data" / "tariffs"


def _base_schedule_kwargs() -> dict:
    return {
        "packId": "unit-test-pack",
        "version": "1.0.0",
        "isPlaceholderSample": True,
        "region": "TEST",
        "utility": "Test Utility",
        "category": "residential",
        "currency": "INR",
        "effectiveFrom": date(2026, 1, 1),
        "sourceUrl": "https://example.invalid/tariff",
        "slabs": [
            TariffSlab(lowerKwh=0.0, upperKwh=100.0, ratePerKwh=3.0),
            TariffSlab(lowerKwh=100.0, upperKwh=None, ratePerKwh=6.0),
        ],
        "todWindows": [],
    }


def test_all_sample_tariff_packs_load_and_are_flagged_placeholder():
    pack_files = sorted(TARIFF_DIR.glob("sample_*_placeholder.json"))
    assert len(pack_files) == 2
    for path in pack_files:
        schedule = load_tariff_schedule(path)
        assert schedule.is_placeholder_sample is True, f"{path.name} must be flagged isPlaceholderSample: true"
        assert schedule.power_factor_threshold == pytest.approx(0.90)
        assert len(schedule.hourly_multipliers()) == 24
        assert all(m > 0 for m in schedule.hourly_multipliers())


def test_kerc_hescom_verified_packs_load_cleanly():
    lt1 = load_tariff_schedule(TARIFF_DIR / "kerc_hescom_lt1_domestic_fy2627.json")
    assert lt1.pack_id == "kerc-hescom-lt1-fy2627"
    assert lt1.is_placeholder_sample is False
    assert lt1.source_url.startswith("https://")
    assert lt1.effective_from == date(2026, 4, 1)
    assert lt1.effective_to == date(2027, 3, 31)
    assert lt1.fixed_charge_per_kw == pytest.approx(150.0)
    assert lt1.tax_rate_percent == pytest.approx(9.0)
    assert lt1.power_factor_threshold == pytest.approx(0.85)
    assert len(lt1.slabs) == 1
    assert lt1.slabs[0].lower_kwh == 0.0
    assert lt1.slabs[0].upper_kwh is None
    assert lt1.slabs[0].rate_per_kwh == pytest.approx(5.80)
    assert lt1.fppca_per_kwh == pytest.approx(0.0)
    assert lt1.true_up_per_kwh == pytest.approx(0.0)
    assert lt1.subsidy_program_note and "Gruha Jyothi" in lt1.subsidy_program_note

    lt3a = load_tariff_schedule(TARIFF_DIR / "kerc_hescom_lt3a_commercial_fy2627.json")
    assert lt3a.pack_id == "kerc-hescom-lt3a-fy2627"
    assert lt3a.is_placeholder_sample is False
    assert lt3a.source_url.startswith("https://")
    assert lt3a.effective_from == date(2026, 4, 1)
    assert lt3a.effective_to == date(2027, 3, 31)
    assert lt3a.fixed_charge_per_kw == pytest.approx(215.0)
    assert lt3a.optional_demand_fixed_charge_per_kw == pytest.approx(235.0)
    assert lt3a.power_factor_threshold == pytest.approx(0.85)
    assert lt3a.power_factor_penalty_paise_per_unit_per_step == pytest.approx(2.0)
    assert lt3a.power_factor_penalty_step == pytest.approx(0.01)
    assert lt3a.power_factor_penalty_cap_paise_per_unit == pytest.approx(30.0)
    assert len(lt3a.slabs) == 1
    assert lt3a.slabs[0].lower_kwh == 0.0
    assert lt3a.slabs[0].upper_kwh is None
    assert lt3a.slabs[0].rate_per_kwh == pytest.approx(6.80)


def test_rejects_negative_rates_and_charges():
    kwargs = _base_schedule_kwargs()
    kwargs["fixedChargePerKw"] = -1.0
    with pytest.raises(ValidationError):
        TariffSchedule(**kwargs)

    kwargs = _base_schedule_kwargs()
    kwargs["fuelAdjustmentRatePerKwh"] = -0.5
    with pytest.raises(ValidationError):
        TariffSchedule(**kwargs)

    with pytest.raises(ValidationError):
        TariffSlab(lowerKwh=0.0, upperKwh=100.0, ratePerKwh=-2.0)

    with pytest.raises(ValidationError):
        TariffSlab(lowerKwh=-10.0, upperKwh=100.0, ratePerKwh=2.0)


def test_rejects_slab_gap_and_overlap_and_bounded_last_slab():
    # Gap between 100 and 150
    kwargs = _base_schedule_kwargs()
    kwargs["slabs"] = [
        TariffSlab(lowerKwh=0.0, upperKwh=100.0, ratePerKwh=3.0),
        TariffSlab(lowerKwh=150.0, upperKwh=None, ratePerKwh=6.0),
    ]
    with pytest.raises(ValidationError):
        TariffSchedule(**kwargs)

    # Overlap between 100 and 80
    kwargs = _base_schedule_kwargs()
    kwargs["slabs"] = [
        TariffSlab(lowerKwh=0.0, upperKwh=100.0, ratePerKwh=3.0),
        TariffSlab(lowerKwh=80.0, upperKwh=None, ratePerKwh=6.0),
    ]
    with pytest.raises(ValidationError):
        TariffSchedule(**kwargs)

    # Final slab not open-ended
    kwargs = _base_schedule_kwargs()
    kwargs["slabs"] = [
        TariffSlab(lowerKwh=0.0, upperKwh=100.0, ratePerKwh=3.0),
        TariffSlab(lowerKwh=100.0, upperKwh=300.0, ratePerKwh=6.0),
    ]
    with pytest.raises(ValidationError):
        TariffSchedule(**kwargs)


def test_rejects_incomplete_or_overlapping_tod_windows():
    kwargs = _base_schedule_kwargs()
    kwargs["todWindows"] = [TodWindow(name="partial", hours=(0, 1, 2), multiplier=0.9)]
    with pytest.raises(ValidationError):
        TariffSchedule(**kwargs)

    kwargs = _base_schedule_kwargs()
    kwargs["todWindows"] = [
        TodWindow(name="w1", hours=tuple(range(13)), multiplier=0.9),
        TodWindow(name="w2", hours=tuple(range(12, 24)), multiplier=1.1),
    ]
    with pytest.raises(ValidationError):
        TariffSchedule(**kwargs)
