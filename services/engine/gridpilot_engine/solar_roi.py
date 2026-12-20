"""Deterministic rooftop solar + optional battery ROI & sensitivity engine."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .provenance import ProvenanceLedger, ProvenanceTag, ProvenancedValue
from .schemas import TariffSchedule

DEFAULT_SUBSIDY_POLICY_PATH = Path("data/policies/solar_subsidy_sample.json")


class ResidentialSubsidyTier(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    tier1_max_kw: float = Field(..., alias="tier1MaxKw", gt=0.0)
    tier1_rate_per_kw: float = Field(..., alias="tier1RatePerKw", ge=0.0)
    tier2_max_kw: float = Field(..., alias="tier2MaxKw", gt=0.0)
    tier2_rate_per_kw: float = Field(..., alias="tier2RatePerKw", ge=0.0)
    max_cap_inr: float = Field(..., alias="maxCapInr", ge=0.0)


class GhsRwaSubsidyRule(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    rate_per_kw: float = Field(..., alias="ratePerKw", ge=0.0)
    max_total_kw: float = Field(..., alias="maxTotalKw", gt=0.0)
    max_kw_per_house: float = Field(..., alias="maxKwPerHouse", gt=0.0)


class SolarSubsidyPolicy(BaseModel):
    """Versioned subsidy policy pack loaded from JSON (never hardcoded)."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    policy_id: str = Field(..., alias="policyId")
    version: str
    is_placeholder_sample: bool = Field(default=True, alias="isPlaceholderSample")
    scheme_name: str = Field(..., alias="schemeName")
    effective_until: str = Field(..., alias="effectiveUntil")
    application_status: str = Field(..., alias="applicationStatus")
    source_url: str = Field(..., alias="sourceUrl")
    policy_risk_note: str = Field(..., alias="policyRiskNote")
    residential: ResidentialSubsidyTier
    ghs_rwa: GhsRwaSubsidyRule = Field(..., alias="ghsRwa")
    special_state_uplift_percent: float = Field(default=10.0, alias="specialStateUpliftPercent", ge=0.0)
    currency: str = "INR"


def load_subsidy_policy(path: str | Path = DEFAULT_SUBSIDY_POLICY_PATH) -> SolarSubsidyPolicy:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return SolarSubsidyPolicy.model_validate(raw)


def compute_subsidy_amount(
    policy: SolarSubsidyPolicy | None,
    system_size_kw: float,
    *,
    consumer_type: Literal["residential", "ghs_rwa", "commercial"] = "residential",
    households_count: int = 1,
    is_special_state: bool = False,
) -> float:
    """Compute eligible capital subsidy (INR) under the provided policy pack."""
    if policy is None or system_size_kw <= 0.0 or consumer_type == "commercial":
        return 0.0

    if consumer_type == "residential":
        r = policy.residential
        tier1_kw = min(system_size_kw, r.tier1_max_kw)
        tier2_kw = min(max(0.0, system_size_kw - r.tier1_max_kw), max(0.0, r.tier2_max_kw - r.tier1_max_kw))
        amount = min(tier1_kw * r.tier1_rate_per_kw + tier2_kw * r.tier2_rate_per_kw, r.max_cap_inr)
    else:
        g = policy.ghs_rwa
        eligible_kw = min(system_size_kw, g.max_total_kw, max(1, households_count) * g.max_kw_per_house)
        amount = eligible_kw * g.rate_per_kw

    if is_special_state:
        amount *= 1.0 + policy.special_state_uplift_percent / 100.0
    return round(max(0.0, amount), 2)


class EstimateRange(BaseModel):
    """Explicit [low, high] range for ESTIMATE-tagged assumptions."""

    model_config = ConfigDict(frozen=True)

    low: float
    base: float
    high: float
    unit: str
    tag: ProvenanceTag = ProvenanceTag.ESTIMATE


class BatteryConfig(BaseModel):
    """Optional behind-the-meter battery storage parameters."""

    model_config = ConfigDict(frozen=True)

    capacity_kwh: float = Field(..., ge=0.0)
    round_trip_efficiency: float = Field(default=0.90, gt=0.0, le=1.0)
    cycle_cost_per_kwh: float = Field(default=0.0, ge=0.0)
    capex_per_kwh: float = Field(default=25000.0, ge=0.0)
    daily_cycles: float = Field(default=1.0, ge=0.0, le=3.0)


class SolarRoiRequest(BaseModel):
    """Input assumptions for rooftop solar + optional battery ROI analysis."""

    model_config = ConfigDict(frozen=True)

    roof_area_sqm: float = Field(..., ge=0.0)
    system_size_kw: float | None = Field(default=None, ge=0.0)
    sqm_per_kw: float = Field(default=10.0, gt=0.0)
    unit_capex_per_kw: float = Field(default=55000.0, gt=0.0)
    annual_yield_kwh_per_kw: float = Field(default=1450.0, gt=0.0)
    annual_degradation_rate: float = Field(default=0.005, ge=0.0, le=0.05)
    tariff_rate_per_kwh: float = Field(default=7.5, ge=0.0)
    tariff_inflation_rate: float = Field(default=0.04, ge=0.0, le=0.25)
    self_consumption_ratio: float = Field(default=0.65, ge=0.0, le=1.0)
    export_feed_in_rate_per_kwh: float = Field(default=3.0, ge=0.0)
    annual_om_percent_of_capex: float = Field(default=0.01, ge=0.0, le=0.1)
    consumer_type: Literal["residential", "ghs_rwa", "commercial"] = "residential"
    households_count: int = Field(default=1, ge=1)
    is_special_state: bool = False
    battery: BatteryConfig | None = None


class ScenarioOutcome(BaseModel):
    """25-year solar economics outcome for a single sensitivity band & subsidy mode."""

    model_config = ConfigDict(frozen=True)

    band: Literal["conservative", "base", "optimistic"]
    subsidized: bool
    gross_capex: float = Field(..., ge=0.0)
    subsidy_amount: float = Field(..., ge=0.0)
    net_capex: float = Field(..., ge=0.0)
    annual_generation_kwh_25y: tuple[float, ...]
    simple_payback_years: float | None = Field(default=None, ge=0.0)
    net_savings_10y: float
    break_even_tariff_inflation: float | None = None
    yield_kwh_per_kw_used: float
    self_consumption_ratio_used: float


class SolarRoiResult(BaseModel):
    """Full dual-view (unsubsidized + subsidized) solar ROI sensitivity report."""

    model_config = ConfigDict(frozen=True)

    system_size_kw: float = Field(..., ge=0.0)
    auto_sized: bool
    policy_id: str | None
    policy_effective_until: str | None
    policy_application_status: str | None
    policy_source_url: str | None
    policy_risk_note: str | None
    tod_energy_multiplier_applied: float
    assumption_ranges: dict[str, EstimateRange]
    unsubsidized: dict[Literal["conservative", "base", "optimistic"], ScenarioOutcome]
    subsidized: dict[Literal["conservative", "base", "optimistic"], ScenarioOutcome]
    is_placeholder_sample: bool
    provenance: ProvenanceLedger


def _effective_solar_tod_multiplier(schedule: TariffSchedule | None) -> float:
    """Average ToD multiplier over typical daytime solar hours (10:00–16:00).

    Note: Applied strictly to energy charges only — never fixed charges or tax.
    """
    if schedule is None or not schedule.tod_windows:
        return 1.0
    mults = schedule.hourly_multipliers()
    daytime = mults[10:16]
    return sum(daytime) / len(daytime)


def _solve_break_even_inflation(
    net_capex: float,
    gen_curve: list[float],
    year1_blended_rate: float,
    annual_om: float,
    annual_battery_cycle_cost: float,
    horizon_years: int = 25,
) -> float | None:
    """Find tariff inflation rate in [-0.05, 0.30] where cumulative net cash flow hits 0."""
    if net_capex <= 0.0:
        return 0.0

    def cumulative(infl: float) -> float:
        total = -net_capex
        for yr in range(horizon_years):
            rev = gen_curve[yr] * year1_blended_rate * ((1.0 + infl) ** yr)
            total += rev - annual_om - annual_battery_cycle_cost
        return total

    lo, hi = -0.05, 0.30
    if cumulative(lo) >= 0.0:
        return round(lo, 4)
    if cumulative(hi) < 0.0:
        return None
    for _ in range(40):
        mid = (lo + hi) / 2.0
        if cumulative(mid) >= 0.0:
            hi = mid
        else:
            lo = mid
    return round(hi, 4)


def _evaluate_scenario(
    *,
    band: Literal["conservative", "base", "optimistic"],
    subsidized: bool,
    system_size_kw: float,
    gross_capex: float,
    subsidy_amount: float,
    yield_per_kw: float,
    degradation: float,
    self_cons: float,
    energy_rate: float,
    export_rate: float,
    tariff_inflation: float,
    annual_om: float,
    battery: BatteryConfig | None,
) -> ScenarioOutcome:
    applied_subsidy = subsidy_amount if subsidized else 0.0
    net_capex = max(0.0, gross_capex - applied_subsidy)

    gen_curve = [
        round(system_size_kw * yield_per_kw * ((1.0 - degradation) ** yr), 2)
        for yr in range(25)
    ]

    # Battery boosts effective self-consumption proportionally to usable daily throughput
    eff_self_cons = self_cons
    annual_battery_cycle_cost = 0.0
    if battery is not None and battery.capacity_kwh > 0.0 and gen_curve[0] > 0.0:
        daily_gen = gen_curve[0] / 365.0
        usable_daily = battery.capacity_kwh * battery.round_trip_efficiency * battery.daily_cycles
        shifted_fraction = min(1.0 - self_cons, usable_daily / daily_gen)
        eff_self_cons = min(1.0, self_cons + shifted_fraction)
        annual_battery_cycle_cost = battery.capacity_kwh * battery.daily_cycles * battery.cycle_cost_per_kwh * 365.0

    year1_blended_rate = eff_self_cons * energy_rate + (1.0 - eff_self_cons) * export_rate

    cumulative = -net_capex
    payback: float | None = 0.0 if net_capex == 0.0 else None
    net_savings_10y = 0.0

    for yr in range(25):
        annual_rev = gen_curve[yr] * year1_blended_rate * ((1.0 + tariff_inflation) ** yr)
        net_cf = annual_rev - annual_om - annual_battery_cycle_cost
        prev = cumulative
        cumulative += net_cf
        if payback is None and cumulative >= 0.0 and net_cf > 0.0:
            frac = abs(prev) / net_cf
            payback = round(yr + frac, 2)
        if yr == 9:
            net_savings_10y = round(cumulative, 2)

    be_infl = _solve_break_even_inflation(
        net_capex=net_capex,
        gen_curve=gen_curve,
        year1_blended_rate=year1_blended_rate,
        annual_om=annual_om,
        annual_battery_cycle_cost=annual_battery_cycle_cost,
    )

    return ScenarioOutcome(
        band=band,
        subsidized=subsidized,
        gross_capex=round(gross_capex, 2),
        subsidy_amount=round(applied_subsidy, 2),
        net_capex=round(net_capex, 2),
        annual_generation_kwh_25y=tuple(gen_curve),
        simple_payback_years=payback,
        net_savings_10y=net_savings_10y,
        break_even_tariff_inflation=be_infl,
        yield_kwh_per_kw_used=round(yield_per_kw, 2),
        self_consumption_ratio_used=round(eff_self_cons, 4),
    )


def evaluate_solar_roi(
    request: SolarRoiRequest,
    *,
    policy: SolarSubsidyPolicy | None = None,
    tod_schedule: TariffSchedule | None = None,
) -> SolarRoiResult:
    """Evaluate rooftop solar + optional battery ROI across 3 bands, with and without subsidy."""
    max_roof_kw = request.roof_area_sqm / request.sqm_per_kw
    if request.system_size_kw is None:
        size_kw = round(max_roof_kw, 3)
        auto_sized = True
    else:
        size_kw = round(min(request.system_size_kw, max_roof_kw) if request.roof_area_sqm > 0 else request.system_size_kw, 3)
        auto_sized = False

    solar_capex = size_kw * request.unit_capex_per_kw
    battery_capex = (
        request.battery.capacity_kwh * request.battery.capex_per_kwh
        if request.battery is not None
        else 0.0
    )
    gross_capex = solar_capex + battery_capex
    annual_om = solar_capex * request.annual_om_percent_of_capex

    subsidy_inr = compute_subsidy_amount(
        policy,
        size_kw,
        consumer_type=request.consumer_type,
        households_count=request.households_count,
        is_special_state=request.is_special_state,
    )

    # Apply ToD multiplier ONLY to energy charges (never fixed charges or tax)
    tod_mult = _effective_solar_tod_multiplier(tod_schedule)
    effective_energy_rate = request.tariff_rate_per_kwh * tod_mult

    # Sensitivity bands around yield and self-consumption
    yield_low = round(request.annual_yield_kwh_per_kw * 0.88, 2)
    yield_base = round(request.annual_yield_kwh_per_kw, 2)
    yield_high = round(request.annual_yield_kwh_per_kw * 1.10, 2)

    sc_low = round(max(0.0, request.self_consumption_ratio - 0.15), 4)
    sc_base = round(request.self_consumption_ratio, 4)
    sc_high = round(min(1.0, request.self_consumption_ratio + 0.15), 4)

    band_params: list[tuple[Literal["conservative", "base", "optimistic"], float, float]] = [
        ("conservative", yield_low, sc_low),
        ("base", yield_base, sc_base),
        ("optimistic", yield_high, sc_high),
    ]

    unsubsidized: dict[Literal["conservative", "base", "optimistic"], ScenarioOutcome] = {}
    subsidized: dict[Literal["conservative", "base", "optimistic"], ScenarioOutcome] = {}

    for band, y_kw, sc_val in band_params:
        unsubsidized[band] = _evaluate_scenario(
            band=band,
            subsidized=False,
            system_size_kw=size_kw,
            gross_capex=gross_capex,
            subsidy_amount=subsidy_inr,
            yield_per_kw=y_kw,
            degradation=request.annual_degradation_rate,
            self_cons=sc_val,
            energy_rate=effective_energy_rate,
            export_rate=request.export_feed_in_rate_per_kwh,
            tariff_inflation=request.tariff_inflation_rate,
            annual_om=annual_om,
            battery=request.battery,
        )
        subsidized[band] = _evaluate_scenario(
            band=band,
            subsidized=True,
            system_size_kw=size_kw,
            gross_capex=gross_capex,
            subsidy_amount=subsidy_inr,
            yield_per_kw=y_kw,
            degradation=request.annual_degradation_rate,
            self_cons=sc_val,
            energy_rate=effective_energy_rate,
            export_rate=request.export_feed_in_rate_per_kwh,
            tariff_inflation=request.tariff_inflation_rate,
            annual_om=annual_om,
            battery=request.battery,
        )

    assumption_ranges = {
        "annual_yield_kwh_per_kw": EstimateRange(
            low=yield_low, base=yield_base, high=yield_high, unit="kWh/kW/yr", tag=ProvenanceTag.ESTIMATE
        ),
        "self_consumption_ratio": EstimateRange(
            low=sc_low, base=sc_base, high=sc_high, unit="ratio", tag=ProvenanceTag.ESTIMATE
        ),
    }

    is_placeholder = (policy.is_placeholder_sample if policy else False) or (
        tod_schedule.is_placeholder_sample if tod_schedule else False
    )
    inputs_fp = {
        "request": request.model_dump(),
        "policy_id": policy.policy_id if policy else None,
        "tod_pack_id": tod_schedule.pack_id if tod_schedule else None,
    }
    ledger = (
        ProvenanceLedger()
        .with_entry(
            "system_size_kw",
            ProvenancedValue.wrap(
                size_kw,
                tag=ProvenanceTag.COMPUTED if auto_sized else ProvenanceTag.USER_INPUT,
                unit="kW",
                source="solar_roi",
                inputs=inputs_fp,
                is_placeholder_sample=is_placeholder,
            ),
        )
        .with_entry(
            "annual_yield_kwh_per_kw",
            ProvenancedValue.wrap(
                yield_base,
                tag=ProvenanceTag.ESTIMATE,
                unit="kWh/kW/yr",
                source="solar_roi_defaults",
                inputs=inputs_fp,
                is_placeholder_sample=is_placeholder,
                notes=f"Sensitivity range [{yield_low}, {yield_high}]",
            ),
        )
        .with_entry(
            "self_consumption_ratio",
            ProvenancedValue.wrap(
                sc_base,
                tag=ProvenanceTag.ESTIMATE,
                unit="ratio",
                source="solar_roi_defaults",
                inputs=inputs_fp,
                is_placeholder_sample=is_placeholder,
                notes=f"Sensitivity range [{sc_low}, {sc_high}]",
            ),
        )
        .with_entry(
            "unsubsidized_base_payback_years",
            ProvenancedValue.wrap(
                unsubsidized["base"].simple_payback_years,
                tag=ProvenanceTag.COMPUTED,
                unit="years",
                source="solar_roi",
                inputs=inputs_fp,
                is_placeholder_sample=is_placeholder,
            ),
        )
        .with_entry(
            "subsidized_base_payback_years",
            ProvenancedValue.wrap(
                subsidized["base"].simple_payback_years,
                tag=ProvenanceTag.COMPUTED,
                unit="years",
                source="solar_roi",
                inputs=inputs_fp,
                is_placeholder_sample=is_placeholder,
            ),
        )
    )

    return SolarRoiResult(
        system_size_kw=size_kw,
        auto_sized=auto_sized,
        policy_id=policy.policy_id if policy else None,
        policy_effective_until=policy.effective_until if policy else None,
        policy_application_status=policy.application_status if policy else None,
        policy_source_url=policy.source_url if policy else None,
        policy_risk_note=policy.policy_risk_note if policy else None,
        tod_energy_multiplier_applied=round(tod_mult, 4),
        assumption_ranges=assumption_ranges,
        unsubsidized=unsubsidized,
        subsidized=subsidized,
        is_placeholder_sample=is_placeholder,
        provenance=ledger,
    )
