"""Adversarial tests for multilingual numeric firewall & grounded advisory service."""

import json
from pathlib import Path

import pytest

from gridpilot_engine import (
    SUPPORTED_LOCALES,
    SolarRoiRequest,
    build_evidence_pack,
    calculate_progressive_bill,
    evaluate_solar_roi,
    generate_advisory_brief,
    load_subsidy_policy,
    load_tariff_schedule,
    normalize_unicode_digits,
    verify_advisory_numbers,
)

ROOT = Path(__file__).resolve().parent.parent
RES_TARIFF = ROOT / "data" / "tariffs" / "sample_residential_placeholder.json"
POLICY = ROOT / "data" / "policies" / "solar_subsidy_sample.json"


def _sample_pack():
    sched = load_tariff_schedule(RES_TARIFF)
    policy = load_subsidy_policy(POLICY)
    bill = calculate_progressive_bill(sched, consumption_kwh=350.0, sanctioned_load_kw=2.0)
    solar = evaluate_solar_roi(SolarRoiRequest(roof_area_sqm=40.0, system_size_kw=3.0), policy=policy)
    return build_evidence_pack("fw-test-pack", bill=bill, solar_roi=solar)


def test_unicode_digit_normalization():
    assert normalize_unicode_digits("₹२०५०") == "₹2050"
    assert normalize_unicode_digits("₹೨೦೫೦") == "₹2050"
    assert normalize_unicode_digits("१,२५,००० रुपये") == "1,25,000 रुपये"


def test_blocks_ungrounded_devanagari_kannada_and_indian_grouping():
    pack = _sample_pack()

    # Devanagari currency year-range token
    r_hi = verify_advisory_numbers("आपकी बचत ₹२०५० होगी।", pack)
    assert r_hi.passed is False
    assert "2050" in r_hi.ungrounded_tokens

    # Devanagari trailing currency word
    r_hi_suffix = verify_advisory_numbers("अनुमानित बचत २०५० रुपये प्रति माह।", pack)
    assert r_hi_suffix.passed is False
    assert "2050" in r_hi_suffix.ungrounded_tokens

    # Kannada currency year-range token
    r_kn = verify_advisory_numbers("ನಿಮ್ಮ ಉಳಿತಾಯ ₹೨೦೫೦ ಆಗುತ್ತದೆ.", pack)
    assert r_kn.passed is False
    assert "2050" in r_kn.ungrounded_tokens

    # Kannada trailing currency word
    r_kn_suffix = verify_advisory_numbers("ಅಂದಾಜು ೨೦೫೦ ರೂಪಾಯಿ ಉಳಿತಾಯ.", pack)
    assert r_kn_suffix.passed is False
    assert "2050" in r_kn_suffix.ungrounded_tokens

    # Ungrounded Indian comma-grouped value
    r_indian = verify_advisory_numbers("Estimated cost is 1,25,000 INR.", pack)
    assert r_indian.passed is False
    assert "1,25,000" in r_indian.ungrounded_tokens


def test_blocks_slight_numeric_drift_beyond_tolerance():
    pack = _sample_pack()
    # total_bill is 2178.75; 1.5% higher = 2211.43 -> must be BLOCKED at rel_tol=0.005
    drifted = round(pack.bill.total_bill * 1.015, 2)
    res = verify_advisory_numbers(f"Your total bill is ₹{drifted}.", pack, rel_tol=0.005)
    assert res.passed is False
    assert res.checked_count == 1
    assert len(res.ungrounded_tokens) == 1

    # Within 0.4% (<= 0.5%) -> must be ALLOWED
    close = round(pack.bill.total_bill * 1.004, 2)
    res_ok = verify_advisory_numbers(f"Your total bill is approximately ₹{close}.", pack, rel_tol=0.005)
    assert res_ok.passed is True
    assert res_ok.checked_count == 1


def test_allows_prose_dates_years_times_bullets_and_multilingual_grounded_values():
    pack = _sample_pack()
    text = (
        "Summary for 2026 (valid until 2027-03-31):\n"
        "1. Billed energy is 350 kWh; total bill is ₹2178.75.\n"
        "2) चेक करें 01:00–04:00 के बीच खपत: ₹२१७८.७५ और ३५० kWh।\n"
        "3. ಒಟ್ಟು ಬಿಲ್ ₹೨೧೭೮.೭೫ (೩೫೦ kWh).\n"
    )
    res = verify_advisory_numbers(text, pack)
    assert res.passed is True
    assert res.ungrounded_tokens == ()
    assert res.checked_count == 6
    assert 2178.75 in res.normalized_matches
    assert 350.0 in res.normalized_matches


@pytest.mark.parametrize("lang", SUPPORTED_LOCALES)
def test_offline_templates_pass_firewall_in_all_locales(lang):
    pack = _sample_pack()
    brief = generate_advisory_brief(pack, language=lang, force_offline=True)
    assert brief.language == lang
    assert brief.provenance_mode == "OFFLINE_TEMPLATE"
    assert brief.firewall_fallback_used is True
    assert brief.firewall_status.passed is True
    assert brief.firewall_status.ungrounded_tokens == ()
    assert brief.attempts_used == 1
    assert len(brief.warnings) >= 1


def test_llm_retry_succeeds_on_second_attempt_then_fallback_on_persistent_hallucination():
    pack = _sample_pack()
    calls = []

    def flaky_llm(prompt: str) -> str:
        calls.append(prompt)
        if len(calls) == 1:
            return json.dumps(
                {
                    "headline": "Bad draft",
                    "summary": "Save ₹99999 today.",
                    "prioritized_actions": [],
                }
            )
        return json.dumps(
            {
                "headline": "Grounded draft",
                "summary": "Your bill is ₹2178.75 for 350 kWh.",
                "prioritized_actions": [
                    {
                        "title": "Monitor slabs",
                        "detail": "Marginal rate is ₹8 per kWh.",
                        "estimated_impact_label": "₹2178.75",
                        "effort": "low",
                    }
                ],
            }
        )

    brief = generate_advisory_brief(pack, language="en", llm_caller=flaky_llm)
    assert brief.provenance_mode == "GEMINI_GROUNDED"
    assert brief.firewall_fallback_used is False
    assert brief.attempts_used == 2
    assert brief.firewall_status.passed is True
    assert "99999" in calls[1]  # Feedback loop sent ungrounded token back

    def always_bad_llm(_prompt: str) -> str:
        return json.dumps(
            {
                "headline": "Bad",
                "summary": "You saved ₹88888!",
                "prioritized_actions": [],
            }
        )

    fallback = generate_advisory_brief(pack, language="hi", llm_caller=always_bad_llm)
    assert fallback.provenance_mode == "OFFLINE_TEMPLATE"
    assert fallback.firewall_fallback_used is True
    assert fallback.attempts_used == 3
    assert fallback.firewall_status.passed is True


@pytest.mark.parametrize("lang", SUPPORTED_LOCALES)
def test_kerc_hescom_pack_offline_advisory_passes_firewall(lang):
    from pathlib import Path
    from gridpilot_engine import calculate_progressive_bill, load_tariff_schedule
    from gridpilot_engine.evidence_pack import build_evidence_pack

    tariff_path = Path(__file__).resolve().parent.parent / "data" / "tariffs" / "kerc_hescom_lt1_domestic_fy2627.json"
    sched = load_tariff_schedule(tariff_path)
    bill = calculate_progressive_bill(sched, consumption_kwh=250.0, sanctioned_load_kw=2.0)
    kerc_pack = build_evidence_pack("kerc-lt1-test", bill=bill)

    brief = generate_advisory_brief(kerc_pack, language=lang, force_offline=True)
    assert brief.provenance_mode == "OFFLINE_TEMPLATE"
    assert brief.firewall_status.passed is True
    assert brief.firewall_status.ungrounded_tokens == ()
