"""Canonical EvidencePack builder and multilingual numeric firewall verifier."""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .anomaly_detector import AnomalyDetectionResult
from .provenance import ProvenanceLedger, compute_input_hash
from .slab_calculator import BillCalculationResult
from .solar_roi import SolarRoiResult
from .tod_optimizer import TodOptimizationResult

# Strips harmless dates, clock times, and numbered list bullets before tokenization
_ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
_LIST_BULLET_RE = re.compile(r"(?m)^\s*\d+[.)]\s+")

# Matches standard numbers, Western comma groups (1,250,000), and Indian comma groups (1,25,000)
_NUMBER_RE = re.compile(r"(?<![A-Za-z0-9_])(\d+(?:,\d+)*(?:\.\d+)?)(?![A-Za-z0-9_])")

# Currency markers across EN / HI / MR / KN
_CURRENCY_PREFIX_RE = re.compile(
    r"(?:₹|Rs\.?|INR|रुपये|रुपए|ರೂ\.?|ರೂಪಾಯಿ)\s*$",
    re.IGNORECASE,
)
_CURRENCY_SUFFIX_RE = re.compile(
    r"^\s*(?:₹|Rs\.?|INR|रुपये|रुपए|ರೂ\.?|ರೂಪಾಯಿ|kWh|kW|kVAh|%)",
    re.IGNORECASE,
)


class VerificationResult(BaseModel):
    """Structured result from verify_advisory_numbers numeric firewall."""

    model_config = ConfigDict(frozen=True)

    passed: bool
    checked_count: int = Field(..., ge=0)
    ungrounded_tokens: tuple[str, ...]
    normalized_matches: tuple[float, ...]
    rel_tol: float

    @property
    def grounded(self) -> bool:
        return self.passed

    @property
    def ungrounded_numbers(self) -> tuple[float, ...]:
        out: list[float] = []
        for tok in self.ungrounded_tokens:
            try:
                out.append(float(tok.replace(",", "")))
            except ValueError:
                continue
        return tuple(out)


class EvidencePack(BaseModel):
    """Immutable, provenance-wrapped bundle consumed by advisory generators."""

    model_config = ConfigDict(frozen=True)

    pack_id: str
    schema_version: str = "1.0.0"
    bill: BillCalculationResult
    anomalies: AnomalyDetectionResult | None = None
    tod_optimization: TodOptimizationResult | None = None
    solar_roi: SolarRoiResult | None = None

    provenance: ProvenanceLedger
    placeholder_warning: bool
    allowed_numbers: tuple[float, ...]
    pack_hash: str = Field(..., min_length=64, max_length=64)


def normalize_unicode_digits(text: str) -> str:
    """Convert any Unicode decimal digit (e.g. Devanagari ०-९, Kannada ೦-೯) to ASCII 0-9."""
    chars: list[str] = []
    for ch in text:
        if "0" <= ch <= "9":
            chars.append(ch)
        else:
            try:
                digit = unicodedata.digit(ch)
            except ValueError:
                chars.append(ch)
            else:
                chars.append(str(digit))
    return "".join(chars)


def _register_number(target: set[float], value: Any) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        val = float(value)
        if not math.isfinite(val):
            return
        abs_val = abs(val)
        target.add(round(abs_val, 6))
        target.add(round(abs_val, 2))
        target.add(round(abs_val, 1))
        target.add(float(round(abs_val)))


def _collect_numbers_from_ledger(target: set[float], ledger: ProvenanceLedger) -> None:
    for entry in ledger.entries.values():
        _register_number(target, entry.value)


def _collect_allowed_numbers(
    bill: BillCalculationResult,
    anomalies: AnomalyDetectionResult | None,
    tod_optimization: TodOptimizationResult | None,
    solar_roi: SolarRoiResult | None,
) -> tuple[float, ...]:
    nums: set[float] = set()

    for val in (
        bill.billed_kwh,
        bill.sanctioned_load_kw,
        bill.energy_charge,
        bill.fixed_charge,
        bill.fuel_adjustment_charge,
        bill.fppca_charge,
        bill.true_up_charge,
        bill.power_factor_threshold,
        bill.subtotal_before_tax,
        bill.tax_amount,
        bill.total_bill,
        bill.effective_rate_per_kwh,
        bill.marginal_rate_per_kwh,
    ):
        _register_number(nums, val)
    for item in bill.slab_breakdown:
        for val in (item.lower_kwh, item.upper_kwh, item.rate_per_kwh, item.allocated_kwh, item.charge):
            _register_number(nums, val)
    _collect_numbers_from_ledger(nums, bill.provenance)

    if anomalies is not None:
        for val in (anomalies.reading_count, anomalies.days_covered, anomalies.total_kwh):
            _register_number(nums, val)
        for f in anomalies.findings:
            for val in (
                f.baseline_value,
                f.observed_value,
                f.estimated_monthly_rupee_impact.low,
                f.estimated_monthly_rupee_impact.high,
            ):
                _register_number(nums, val)
        _collect_numbers_from_ledger(nums, anomalies.provenance)

    if tod_optimization is not None:
        for val in (
            tod_optimization.base_rate_per_kwh,
            tod_optimization.total_energy_kwh,
            tod_optimization.baseline_cost,
            tod_optimization.optimized_cost,
            tod_optimization.estimated_savings,
        ):
            _register_number(nums, val)
        for alloc in tod_optimization.allocations:
            for val in (
                alloc.energy_kwh,
                alloc.baseline_weighted_multiplier,
                alloc.optimized_weighted_multiplier,
            ):
                _register_number(nums, val)
        _collect_numbers_from_ledger(nums, tod_optimization.provenance)

    if solar_roi is not None:
        _register_number(nums, solar_roi.system_size_kw)
        _register_number(nums, solar_roi.tod_energy_multiplier_applied)
        for r in solar_roi.assumption_ranges.values():
            _register_number(nums, r.low)
            _register_number(nums, r.base)
            _register_number(nums, r.high)
        for scenario_map in (solar_roi.unsubsidized, solar_roi.subsidized):
            for sc in scenario_map.values():
                for val in (
                    sc.gross_capex,
                    sc.subsidy_amount,
                    sc.net_capex,
                    sc.simple_payback_years,
                    sc.net_savings_10y,
                    sc.break_even_tariff_inflation,
                    sc.yield_kwh_per_kw_used,
                    sc.self_consumption_ratio_used,
                ):
                    _register_number(nums, val)
                if sc.annual_generation_kwh_25y:
                    _register_number(nums, sc.annual_generation_kwh_25y[0])
                    _register_number(nums, sc.annual_generation_kwh_25y[-1])
        _collect_numbers_from_ledger(nums, solar_roi.provenance)

    return tuple(sorted(nums))


def build_evidence_pack(
    pack_id: str,
    *,
    bill: BillCalculationResult,
    anomalies: AnomalyDetectionResult | None = None,
    tod_optimization: TodOptimizationResult | None = None,
    solar_roi: SolarRoiResult | None = None,
) -> EvidencePack:
    """Assemble an immutable EvidencePack with unified provenance and numeric firewall."""
    ledger = ProvenanceLedger()
    for k, v in bill.provenance.entries.items():
        ledger = ledger.with_entry(f"bill.{k}", v)
    if anomalies is not None:
        for k, v in anomalies.provenance.entries.items():
            ledger = ledger.with_entry(f"anomalies.{k}", v)
    if tod_optimization is not None:
        for k, v in tod_optimization.provenance.entries.items():
            ledger = ledger.with_entry(f"tod.{k}", v)
    if solar_roi is not None:
        for k, v in solar_roi.provenance.entries.items():
            ledger = ledger.with_entry(f"solar.{k}", v)

    placeholder_warning = bool(
        bill.is_placeholder_sample
        or (anomalies.is_placeholder_sample if anomalies else False)
        or (tod_optimization.is_placeholder_sample if tod_optimization else False)
        or (solar_roi.is_placeholder_sample if solar_roi else False)
    )

    allowed_numbers = _collect_allowed_numbers(bill, anomalies, tod_optimization, solar_roi)

    hash_payload = {
        "pack_id": pack_id,
        "bill": bill.model_dump(mode="json"),
        "anomalies": anomalies.model_dump(mode="json") if anomalies else None,
        "tod_optimization": tod_optimization.model_dump(mode="json") if tod_optimization else None,
        "solar_roi": solar_roi.model_dump(mode="json") if solar_roi else None,
        "placeholder_warning": placeholder_warning,
    }
    pack_hash = compute_input_hash(hash_payload)

    return EvidencePack(
        pack_id=pack_id,
        bill=bill,
        anomalies=anomalies,
        tod_optimization=tod_optimization,
        solar_roi=solar_roi,
        provenance=ledger,
        placeholder_warning=placeholder_warning,
        allowed_numbers=allowed_numbers,
        pack_hash=pack_hash,
    )


def _is_year_token(val: float, raw_token: str, cleaned: str, start: int, end: int) -> bool:
    if "." in raw_token or "," in raw_token or not val.is_integer() or not (1990 <= int(val) <= 2099):
        return False
    prefix = cleaned[max(0, start - 16) : start]
    suffix = cleaned[end : min(len(cleaned), end + 16)]
    if _CURRENCY_PREFIX_RE.search(prefix) or _CURRENCY_SUFFIX_RE.search(suffix):
        return False
    return True


def verify_advisory_numbers(
    text: str,
    pack: EvidencePack,
    *,
    rel_tol: float = 0.005,
) -> VerificationResult:
    """Verify every numeric claim in multilingual advisory text against pack.allowed_numbers.

    - Normalizes Unicode decimal digits (Devanagari ०-९, Kannada ೦-೯, etc.) to ASCII 0-9.
    - Normalizes both Western (125,000) and Indian (1,25,000) comma grouping.
    - Ignores ISO dates, clock times (HH:MM), numbered list markers (`1. `, `2) `), and
      bare calendar years (1990–2099) ONLY when not adjacent to EN/HI/MR/KN currency markers
      or energy/rate units.
    """
    normalized = normalize_unicode_digits(text)
    cleaned = _ISO_DATE_RE.sub(" ", normalized)
    cleaned = _TIME_RE.sub(" ", cleaned)
    cleaned = _LIST_BULLET_RE.sub("", cleaned)

    checked_count = 0
    ungrounded_tokens: list[str] = []
    normalized_matches: list[float] = []

    allowed = pack.allowed_numbers
    for match in _NUMBER_RE.finditer(cleaned):
        raw = match.group(1)
        val = float(raw.replace(",", ""))
        if _is_year_token(val, raw, cleaned, match.start(), match.end()):
            continue
        checked_count += 1
        matched = any(
            math.isclose(val, ref, rel_tol=rel_tol, abs_tol=0.01)
            for ref in allowed
        )
        if matched:
            normalized_matches.append(val)
        else:
            ungrounded_tokens.append(raw)

    return VerificationResult(
        passed=len(ungrounded_tokens) == 0,
        checked_count=checked_count,
        ungrounded_tokens=tuple(ungrounded_tokens),
        normalized_matches=tuple(normalized_matches),
        rel_tol=rel_tol,
    )
