"""Unit tests for canonical EvidencePack and numeric firewall verifier."""

from pathlib import Path

from gridpilot_engine import (
    FlexibleLoad,
    SolarRoiRequest,
    build_evidence_pack,
    calculate_progressive_bill,
    detect_anomalies,
    evaluate_solar_roi,
    load_subsidy_policy,
    load_tariff_schedule,
    optimize_tod_schedule,
    parse_meter_csv_file,
    verify_advisory_numbers,
)

ROOT = Path(__file__).resolve().parent.parent
RES_TARIFF = ROOT / "data" / "tariffs" / "sample_residential_placeholder.json"
COMM_TARIFF = ROOT / "data" / "tariffs" / "sample_commercial_tod_placeholder.json"
POLICY = ROOT / "data" / "policies" / "solar_subsidy_sample.json"
FIXTURE = ROOT / "data" / "fixtures" / "sample_meter_7d_15min.csv"


def _build_full_pack():
    res_sched = load_tariff_schedule(RES_TARIFF)
    comm_sched = load_tariff_schedule(COMM_TARIFF)
    policy = load_subsidy_policy(POLICY)
    ingested = parse_meter_csv_file(FIXTURE)

    bill = calculate_progressive_bill(res_sched, consumption_kwh=350.0, sanctioned_load_kw=2.0)
    anomalies = detect_anomalies(ingested.readings, schedule=res_sched)
    tod = optimize_tod_schedule(
        comm_sched,
        loads=[
            FlexibleLoad(
                load_id="ev",
                name="EV Charger",
                energy_kwh=10.0,
                max_power_kw=5.0,
                allowed_hours=tuple(range(24)),
                baseline_hours=(18, 19),
            )
        ],
        base_rate_per_kwh=10.0,
    )
    solar = evaluate_solar_roi(SolarRoiRequest(roof_area_sqm=40.0, system_size_kw=3.0), policy=policy)
    return build_evidence_pack("ev-pack-001", bill=bill, anomalies=anomalies, tod_optimization=tod, solar_roi=solar)


def test_evidence_pack_hash_and_placeholder_warning():
    pack1 = _build_full_pack()
    pack2 = _build_full_pack()
    assert pack1.pack_hash == pack2.pack_hash
    assert len(pack1.pack_hash) == 64
    assert pack1.placeholder_warning is True
    assert "bill.total_bill" in pack1.provenance.entries
    assert "solar.unsubsidized_base_payback_years" in pack1.provenance.entries


def test_verify_advisory_numbers_passes_grounded_and_ignores_dates_bullets():
    pack = _build_full_pack()
    text = (
        "Summary (2026-12-20):\n"
        "1. Your billed consumption is 350 kWh with a total bill of Rs. 2,178.75.\n"
        "2. Check overnight loads between 01:00 and 04:00.\n"
        "3. Rooftop solar policy reference runs through 2027-03-31.\n"
    )
    check = verify_advisory_numbers(text, pack)
    assert check.grounded is True
    assert check.ungrounded_numbers == ()


def test_verify_advisory_numbers_flags_invented_claim():
    pack = _build_full_pack()
    text = "You can save Rs. 99,887.50 per month by upgrading immediately."
    check = verify_advisory_numbers(text, pack)
    assert check.grounded is False
    assert 99887.5 in check.ungrounded_numbers


def test_verify_advisory_numbers_currency_year_and_indian_grouping():
    pack = _build_full_pack()
    # "₹2050" must NOT be ignored as a calendar year
    bad_currency_year = verify_advisory_numbers("Your monthly saving is ₹2050 in 2026.", pack)
    assert bad_currency_year.passed is False
    assert "2050" in bad_currency_year.ungrounded_tokens
    assert bad_currency_year.checked_count == 1  # 2026 ignored as bare year

    # "2050 kWh" must also NOT be ignored as a calendar year
    bad_unit_year = verify_advisory_numbers("Shift 2050 kWh next month in 2026.", pack)
    assert bad_unit_year.passed is False
    assert "2050" in bad_unit_year.ungrounded_tokens

    # Indian comma grouping: ungrounded 1,25,000 must parse as 125000.0
    bad_indian = verify_advisory_numbers("Estimated capex is Rs. 1,25,000 total.", pack)
    assert bad_indian.passed is False
    assert "1,25,000" in bad_indian.ungrounded_tokens

    # Grounded Indian comma grouping: gross_capex 165000 -> 1,65,000 matches solar ROI
    good_indian = verify_advisory_numbers("System gross capex is ₹1,65,000 (2026 estimate).", pack)
    assert good_indian.passed is True
    assert 165000.0 in good_indian.normalized_matches
