"""Deterministic load & tariff anomaly detection engine."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from statistics import median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .meter_ingestion import MeterReading
from .provenance import ProvenanceLedger, ProvenanceTag, ProvenancedValue
from .schemas import TariffSchedule

ROUND_DIGITS = 4
Severity = Literal["high", "medium", "low"]
_SEVERITY_ORDER: dict[str, int] = {"high": 3, "medium": 2, "low": 1}


class RupeeImpactRange(BaseModel):
    """Estimated monthly rupee impact band tagged ESTIMATE."""

    model_config = ConfigDict(frozen=True)

    low: float = Field(..., ge=0.0)
    high: float = Field(..., ge=0.0)
    currency: str = "INR"
    tag: ProvenanceTag = ProvenanceTag.ESTIMATE


class AnomalyFinding(BaseModel):
    """A ranked, deterministic anomaly finding with evidence window and impact range."""

    model_config = ConfigDict(frozen=True)

    finding_id: str
    anomaly_type: Literal[
        "overnight_baseload_drift",
        "peak_window_concentration",
        "low_power_factor",
        "weekday_weekend_step_change",
    ]
    severity: Severity
    title: str
    evidence_window: str
    baseline_value: float
    observed_value: float
    unit: str
    estimated_monthly_rupee_impact: RupeeImpactRange
    formula_id: str
    explanation: str


class AnomalyDetectionResult(BaseModel):
    """Full anomaly detection output with provenance ledger."""

    model_config = ConfigDict(frozen=True)

    findings: tuple[AnomalyFinding, ...]
    reading_count: int = Field(..., ge=0)
    days_covered: int = Field(..., ge=0)
    total_kwh: float = Field(..., ge=0.0)
    is_placeholder_sample: bool
    provenance: ProvenanceLedger


def _impact_band(mid_inr: float, spread: float = 0.2, currency: str = "INR") -> RupeeImpactRange:
    mid = max(0.0, mid_inr)
    low = round(max(0.0, mid * (1.0 - spread)), 2)
    high = round(max(low, mid * (1.0 + spread)), 2)
    return RupeeImpactRange(low=low, high=high, currency=currency, tag=ProvenanceTag.ESTIMATE)


def _marginal_energy_rate(schedule: TariffSchedule | None, fallback_rate: float) -> float:
    if schedule is None:
        return fallback_rate
    ordered = schedule.ordered_slabs()
    # Use upper-mid slab rate for conservative monthly impact estimate when total monthly kWh isn't fixed
    return ordered[-1].rate_per_kwh if len(ordered) == 1 else ordered[min(1, len(ordered) - 1)].rate_per_kwh


def _peak_hours(schedule: TariffSchedule | None) -> tuple[int, ...]:
    if schedule is None or not schedule.tod_windows:
        return (18, 19, 20, 21)
    peak = sorted(h for w in schedule.tod_windows if w.multiplier > 1.0 for h in w.hours)
    return tuple(peak) if peak else (18, 19, 20, 21)


def _peak_multiplier(schedule: TariffSchedule | None) -> float:
    if schedule is None or not schedule.tod_windows:
        return 1.25
    mults = [w.multiplier for w in schedule.tod_windows if w.multiplier > 1.0]
    return max(mults) if mults else 1.0


def detect_anomalies(
    readings: list[MeterReading] | tuple[MeterReading, ...],
    *,
    schedule: TariffSchedule | None = None,
    base_rate_per_kwh: float = 6.0,
    pf_threshold: float | None = None,
    pf_penalty_paise_per_unit_per_step: float | None = None,
    pf_penalty_step: float | None = None,
    pf_penalty_cap_paise_per_unit: float | None = None,
    overnight_drift_ratio: float = 1.5,
    peak_share_threshold: float = 0.30,
    step_change_ratio: float = 0.25,
) -> AnomalyDetectionResult:
    """Run deterministic anomaly checks on validated smart-meter readings."""
    if base_rate_per_kwh < 0.0:
        raise ValueError("base_rate_per_kwh must be non-negative")

    eff_pf_threshold = (
        pf_threshold
        if pf_threshold is not None
        else (schedule.power_factor_threshold if schedule is not None else 0.90)
    )
    if not (0.0 < eff_pf_threshold <= 1.0):
        raise ValueError("pf_threshold must be in (0, 1]")

    eff_penalty_paise = (
        pf_penalty_paise_per_unit_per_step
        if pf_penalty_paise_per_unit_per_step is not None
        else (schedule.power_factor_penalty_paise_per_unit_per_step if schedule is not None else 0.0)
    )
    eff_penalty_step = (
        pf_penalty_step
        if pf_penalty_step is not None
        else (schedule.power_factor_penalty_step if schedule is not None else 0.01)
    )
    eff_penalty_cap = (
        pf_penalty_cap_paise_per_unit
        if pf_penalty_cap_paise_per_unit is not None
        else (schedule.power_factor_penalty_cap_paise_per_unit if schedule is not None else None)
    )
    pf_threshold = eff_pf_threshold

    currency = schedule.currency if schedule is not None else "INR"
    is_placeholder = schedule.is_placeholder_sample if schedule is not None else False
    eff_rate = _marginal_energy_rate(schedule, base_rate_per_kwh)
    total_kwh = sum(r.kwh for r in readings)

    unique_days = sorted({r.interval_start.date() for r in readings})
    days_covered = len(unique_days)
    findings: list[AnomalyFinding] = []

    if not readings:
        ledger = ProvenanceLedger()
        return AnomalyDetectionResult(
            findings=(),
            reading_count=0,
            days_covered=0,
            total_kwh=0.0,
            is_placeholder_sample=is_placeholder,
            provenance=ledger,
        )

    # (a) Overnight baseload drift (01:00–04:00 sustained consumption vs rolling median baseline)
    overnight_by_day: dict[date, list[float]] = defaultdict(list)
    for r in readings:
        if 1 <= r.interval_start.hour < 4:
            overnight_by_day[r.interval_start.date()].append(r.kwh)

    if len(overnight_by_day) >= 3:
        daily_overnight_avg = [
            (d, sum(vals) / len(vals)) for d, vals in sorted(overnight_by_day.items())
        ]
        # Compute rolling median baseline using all days prior to the last 2 (or full median if >=3 days)
        baseline_samples = [v for _, v in daily_overnight_avg[:-2]] if len(daily_overnight_avg) >= 4 else [v for _, v in daily_overnight_avg]
        baseline_val = median(baseline_samples)
        if baseline_val > 0.0:
            drifted_days = [(d, v) for d, v in daily_overnight_avg if v >= baseline_val * overnight_drift_ratio]
            if drifted_days:
                obs_val = max(v for _, v in drifted_days)
                excess_per_interval = max(0.0, obs_val - baseline_val)
                # Estimate monthly excess assuming 3 overnight hours * (60 / interval_minutes) intervals/hour * 30 days
                interval_minutes = max(
                    1,
                    int((readings[0].interval_end - readings[0].interval_start).total_seconds() // 60),
                )
                intervals_per_night = 3 * (60 / interval_minutes)
                monthly_excess_kwh = excess_per_interval * intervals_per_night * 30.0
                ratio = obs_val / baseline_val
                sev: Severity = "high" if ratio >= 2.5 else "medium"
                win = f"{drifted_days[0][0].isoformat()}..{drifted_days[-1][0].isoformat()} 01:00-04:00"
                findings.append(
                    AnomalyFinding(
                        finding_id="anom-overnight-drift",
                        anomaly_type="overnight_baseload_drift",
                        severity=sev,
                        title="Sustained overnight baseload drift (01:00–04:00)",
                        evidence_window=win,
                        baseline_value=round(baseline_val, ROUND_DIGITS),
                        observed_value=round(obs_val, ROUND_DIGITS),
                        unit="kWh/interval",
                        estimated_monthly_rupee_impact=_impact_band(monthly_excess_kwh * eff_rate, currency=currency),
                        formula_id="overnight_rolling_median_v1",
                        explanation=(
                            f"Overnight average ({obs_val:.4f} kWh/interval) reached {ratio:.2f}x the "
                            f"rolling median baseline ({baseline_val:.4f} kWh/interval) across {len(drifted_days)} night(s)."
                        ),
                    )
                )

    # (b) Peak-window concentration (% of kWh inside peak TodWindow bands)
    peak_hrs = set(_peak_hours(schedule))
    peak_kwh = sum(r.kwh for r in readings if r.interval_start.hour in peak_hrs)
    if total_kwh > 0.0:
        peak_share = peak_kwh / total_kwh
        if peak_share >= peak_share_threshold:
            mult = _peak_multiplier(schedule)
            # Monthly surcharge delta if shifting peak share down to threshold
            excess_share = max(0.0, peak_share - peak_share_threshold)
            monthly_total_kwh = (total_kwh / max(1, days_covered)) * 30.0
            monthly_peak_excess_kwh = monthly_total_kwh * excess_share
            surcharge_delta = max(0.0, mult - 1.0) * eff_rate * monthly_peak_excess_kwh
            if surcharge_delta == 0.0:
                surcharge_delta = 0.15 * eff_rate * monthly_peak_excess_kwh
            sev = "high" if peak_share >= 0.45 else "medium"
            hrs_sorted = sorted(peak_hrs)
            win = f"hours {hrs_sorted[0]:02d}:00-{hrs_sorted[-1] + 1:02d}:00"
            findings.append(
                AnomalyFinding(
                    finding_id="anom-peak-concentration",
                    anomaly_type="peak_window_concentration",
                    severity=sev,
                    title="High peak-window consumption concentration",
                    evidence_window=win,
                    baseline_value=round(peak_share_threshold * 100.0, 2),
                    observed_value=round(peak_share * 100.0, 2),
                    unit="%",
                    estimated_monthly_rupee_impact=_impact_band(surcharge_delta, currency=currency),
                    formula_id="peak_tod_concentration_v1",
                    explanation=(
                        f"{peak_share * 100.0:.1f}% of total energy fell inside peak ToD hours "
                        f"(threshold {peak_share_threshold * 100.0:.1f}%)."
                    ),
                )
            )

    # (c) Low power factor (when power_factor or kvah is present)
    pf_samples: list[float] = []
    pf_low_times: list[str] = []
    for r in readings:
        pf: float | None = r.power_factor
        if pf is None and r.kvah is not None and r.kvah > 0.0:
            pf = min(1.0, max(0.0, r.kwh / r.kvah))
        if pf is not None:
            pf_samples.append(pf)
            if pf < pf_threshold:
                pf_low_times.append(r.interval_start.isoformat(timespec="minutes"))

    if pf_samples:
        low_count = len(pf_low_times)
        if low_count > 0:
            avg_low_pf = sum(p for p in pf_samples if p < pf_threshold) / low_count
            monthly_total_kwh = (total_kwh / max(1, days_covered)) * 30.0
            low_fraction = low_count / len(pf_samples)
            if eff_penalty_paise > 0.0:
                pf_drop = max(0.0, pf_threshold - avg_low_pf)
                steps = pf_drop / max(eff_penalty_step, 1e-6)
                paise_per_unit = steps * eff_penalty_paise
                if eff_penalty_cap is not None:
                    paise_per_unit = min(paise_per_unit, eff_penalty_cap)
                impact = monthly_total_kwh * low_fraction * (paise_per_unit / 100.0)
                formula_id = "power_factor_step_penalty_v1"
                expl = (
                    f"{low_count} of {len(pf_samples)} intervals had PF below {pf_threshold:.2f} "
                    f"(mean low PF {avg_low_pf:.3f}; estimated penalty {paise_per_unit:.1f} paise/kWh"
                    f"{f', capped at {eff_penalty_cap:.0f} paise/kWh' if eff_penalty_cap is not None else ''})."
                )
            else:
                # Illustrative kVAh penalty proxy: fractional apparent-power overhead
                overhead_factor = max(0.0, (pf_threshold / max(avg_low_pf, 0.1)) - 1.0)
                impact = monthly_total_kwh * low_fraction * overhead_factor * eff_rate
                formula_id = "power_factor_threshold_v1"
                expl = (
                    f"{low_count} of {len(pf_samples)} intervals had PF below {pf_threshold:.2f} "
                    f"(mean low PF {avg_low_pf:.3f})."
                )
            sev = "high" if avg_low_pf < 0.85 else "medium"
            findings.append(
                AnomalyFinding(
                    finding_id="anom-low-pf",
                    anomaly_type="low_power_factor",
                    severity=sev,
                    title="Low power factor intervals detected",
                    evidence_window=f"{pf_low_times[0]}..{pf_low_times[-1]} ({low_count} intervals)",
                    baseline_value=round(pf_threshold, ROUND_DIGITS),
                    observed_value=round(avg_low_pf, ROUND_DIGITS),
                    unit="PF",
                    estimated_monthly_rupee_impact=_impact_band(impact, spread=0.25, currency=currency),
                    formula_id=formula_id,
                    explanation=expl,
                )
            )

    # (d) Weekday-vs-weekend step change
    day_totals: dict[date, float] = defaultdict(float)
    for r in readings:
        day_totals[r.interval_start.date()] += r.kwh
    weekday_totals = [v for d, v in day_totals.items() if d.weekday() < 5]
    weekend_totals = [v for d, v in day_totals.items() if d.weekday() >= 5]

    if weekday_totals and weekend_totals:
        wd_avg = sum(weekday_totals) / len(weekday_totals)
        we_avg = sum(weekend_totals) / len(weekend_totals)
        if wd_avg > 0.0:
            rel_diff = abs(we_avg - wd_avg) / wd_avg
            if rel_diff >= step_change_ratio:
                monthly_delta_kwh = abs(we_avg - wd_avg) * (8.0 if we_avg > wd_avg else 22.0)
                sev = "medium" if rel_diff >= 0.4 else "low"
                findings.append(
                    AnomalyFinding(
                        finding_id="anom-weekday-weekend-shift",
                        anomaly_type="weekday_weekend_step_change",
                        severity=sev,
                        title="Weekday vs. weekend consumption step change",
                        evidence_window=f"{unique_days[0].isoformat()}..{unique_days[-1].isoformat()}",
                        baseline_value=round(wd_avg, 3),
                        observed_value=round(we_avg, 3),
                        unit="kWh/day",
                        estimated_monthly_rupee_impact=_impact_band(monthly_delta_kwh * eff_rate, spread=0.25, currency=currency),
                        formula_id="weekday_weekend_step_v1",
                        explanation=(
                            f"Weekend average ({we_avg:.2f} kWh/day) differed from weekday average "
                            f"({wd_avg:.2f} kWh/day) by {rel_diff * 100.0:.1f}%."
                        ),
                    )
                )

    # Sort highest severity first, then highest midpoint rupee impact
    findings.sort(
        key=lambda f: (
            _SEVERITY_ORDER[f.severity],
            (f.estimated_monthly_rupee_impact.low + f.estimated_monthly_rupee_impact.high) / 2.0,
        ),
        reverse=True,
    )

    inputs_fp = {
        "reading_count": len(readings),
        "days_covered": days_covered,
        "total_kwh": round(total_kwh, 6),
        "pf_threshold": pf_threshold,
        "pack_id": schedule.pack_id if schedule else None,
    }
    ledger = (
        ProvenanceLedger()
        .with_entry(
            "finding_count",
            ProvenancedValue.wrap(
                len(findings),
                tag=ProvenanceTag.COMPUTED,
                unit="count",
                source="anomaly_detector",
                formula="count(detected_findings)",
                inputs=inputs_fp,
                is_placeholder_sample=is_placeholder,
            ),
        )
        .with_entry(
            "total_kwh_analyzed",
            ProvenancedValue.wrap(
                round(total_kwh, 6),
                tag=ProvenanceTag.COMPUTED,
                unit="kWh",
                source="anomaly_detector",
                formula="sum(reading.kwh)",
                inputs=inputs_fp,
                is_placeholder_sample=is_placeholder,
            ),
        )
    )
    for f in findings:
        mid = round((f.estimated_monthly_rupee_impact.low + f.estimated_monthly_rupee_impact.high) / 2.0, 2)
        ledger = ledger.with_entry(
            f"{f.finding_id}_impact_mid",
            ProvenancedValue.wrap(
                mid,
                tag=ProvenanceTag.ESTIMATE,
                unit=currency,
                source=f.formula_id,
                inputs=inputs_fp,
                is_placeholder_sample=is_placeholder,
                notes=f"Estimated range [{f.estimated_monthly_rupee_impact.low}, {f.estimated_monthly_rupee_impact.high}]",
            ),
        )

    return AnomalyDetectionResult(
        findings=tuple(findings),
        reading_count=len(readings),
        days_covered=days_covered,
        total_kwh=round(total_kwh, 6),
        is_placeholder_sample=is_placeholder,
        provenance=ledger,
    )
