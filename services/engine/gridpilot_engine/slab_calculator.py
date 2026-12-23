"""Deterministic progressive slab electricity billing calculator."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from .provenance import ProvenanceLedger, ProvenanceTag, ProvenancedValue
from .schemas import TariffSchedule

ROUND_DIGITS = 6


class SlabLineItem(BaseModel):
    """Per-slab consumption and cost breakdown."""

    model_config = ConfigDict(frozen=True)

    lower_kwh: float = Field(..., ge=0.0)
    upper_kwh: float | None = Field(default=None, gt=0.0)
    rate_per_kwh: float = Field(..., ge=0.0)
    allocated_kwh: float = Field(..., ge=0.0)
    charge: float = Field(..., ge=0.0)


class BillCalculationResult(BaseModel):
    """Complete deterministic bill breakdown with provenance envelopes."""

    model_config = ConfigDict(frozen=True)

    pack_id: str
    pack_version: str
    is_placeholder_sample: bool
    currency: str
    billed_kwh: float = Field(..., ge=0.0)
    sanctioned_load_kw: float = Field(..., ge=0.0)

    slab_breakdown: tuple[SlabLineItem, ...]
    energy_charge: float = Field(..., ge=0.0)
    fixed_charge: float = Field(..., ge=0.0)
    fuel_adjustment_charge: float = Field(..., ge=0.0)
    fppca_charge: float = Field(default=0.0, ge=0.0)
    true_up_charge: float = Field(default=0.0, ge=0.0)
    power_factor_threshold: float = Field(default=0.90, gt=0.0, le=1.0)
    tariff_notes: str | None = None
    subsidy_program_note: str | None = None
    subtotal_before_tax: float = Field(..., ge=0.0)
    tax_amount: float = Field(..., ge=0.0)
    total_bill: float = Field(..., ge=0.0)
    effective_rate_per_kwh: float = Field(..., ge=0.0)
    marginal_rate_per_kwh: float = Field(..., ge=0.0)

    provenance: ProvenanceLedger


def _marginal_rate(schedule: TariffSchedule, kwh: float) -> float:
    """Return the slab rate applicable to the marginal kWh consumed."""
    ordered = schedule.ordered_slabs()
    if kwh == 0.0:
        return ordered[0].rate_per_kwh
    for slab in ordered:
        if slab.upper_kwh is None or kwh <= slab.upper_kwh:
            return slab.rate_per_kwh
    return ordered[-1].rate_per_kwh


def calculate_progressive_bill(
    schedule: TariffSchedule,
    consumption_kwh: float,
    sanctioned_load_kw: float = 0.0,
    *,
    fppca_per_kwh: float | None = None,
    true_up_per_kwh: float | None = None,
) -> BillCalculationResult:
    """Compute a progressive tiered electricity bill with strict provenance tracking.

    Raises ValueError if consumption_kwh, sanctioned_load_kw, or surcharges are negative.
    """
    if consumption_kwh < 0.0:
        raise ValueError(f"consumption_kwh must be non-negative, got {consumption_kwh}")
    if sanctioned_load_kw < 0.0:
        raise ValueError(f"sanctioned_load_kw must be non-negative, got {sanctioned_load_kw}")

    fppca_rate = schedule.fppca_per_kwh if fppca_per_kwh is None else float(fppca_per_kwh)
    true_up_rate = schedule.true_up_per_kwh if true_up_per_kwh is None else float(true_up_per_kwh)
    if fppca_rate < 0.0:
        raise ValueError(f"fppca_per_kwh must be non-negative, got {fppca_rate}")
    if true_up_rate < 0.0:
        raise ValueError(f"true_up_per_kwh must be non-negative, got {true_up_rate}")

    ordered = schedule.ordered_slabs()
    remaining = float(consumption_kwh)
    line_items: list[SlabLineItem] = []
    energy_charge_raw = 0.0

    for slab in ordered:
        if remaining <= 0.0:
            allocated = 0.0
        elif slab.upper_kwh is None:
            allocated = remaining
        else:
            slab_width = slab.upper_kwh - slab.lower_kwh
            allocated = min(remaining, slab_width)

        charge = allocated * slab.rate_per_kwh
        remaining -= allocated
        energy_charge_raw += charge

        line_items.append(
            SlabLineItem(
                lower_kwh=slab.lower_kwh,
                upper_kwh=slab.upper_kwh,
                rate_per_kwh=slab.rate_per_kwh,
                allocated_kwh=round(allocated, ROUND_DIGITS),
                charge=round(charge, ROUND_DIGITS),
            )
        )

    fixed_charge_raw = sanctioned_load_kw * schedule.fixed_charge_per_kw
    fuel_charge_raw = consumption_kwh * schedule.fuel_adjustment_rate_per_kwh
    fppca_charge_raw = consumption_kwh * fppca_rate
    true_up_charge_raw = consumption_kwh * true_up_rate
    subtotal_raw = (
        energy_charge_raw
        + fixed_charge_raw
        + fuel_charge_raw
        + fppca_charge_raw
        + true_up_charge_raw
    )
    tax_raw = subtotal_raw * (schedule.tax_rate_percent / 100.0)
    total_raw = subtotal_raw + tax_raw

    effective_rate = (total_raw / consumption_kwh) if consumption_kwh > 0.0 else 0.0
    marginal_rate = _marginal_rate(schedule, consumption_kwh)

    inputs_fingerprint = {
        "pack_id": schedule.pack_id,
        "pack_version": schedule.version,
        "consumption_kwh": consumption_kwh,
        "sanctioned_load_kw": sanctioned_load_kw,
        "fppca_per_kwh": fppca_rate,
        "true_up_per_kwh": true_up_rate,
    }
    placeholder = schedule.is_placeholder_sample
    src = f"tariff:{schedule.pack_id}@{schedule.version}"
    rate_tag = ProvenanceTag.ESTIMATE if placeholder else ProvenanceTag.VERIFIED
    fppca_tag = ProvenanceTag.USER_INPUT if fppca_per_kwh is not None else rate_tag
    true_up_tag = ProvenanceTag.USER_INPUT if true_up_per_kwh is not None else rate_tag

    ledger = (
        ProvenanceLedger()
        .with_entry(
            "billed_kwh",
            ProvenancedValue.wrap(
                round(consumption_kwh, ROUND_DIGITS),
                tag=ProvenanceTag.USER_INPUT,
                unit="kWh",
                source="user_consumption_input",
                inputs={"consumption_kwh": consumption_kwh},
                is_placeholder_sample=False,
            ),
        )
        .with_entry(
            "tariff_schedule_rate",
            ProvenancedValue.wrap(
                round(marginal_rate, ROUND_DIGITS),
                tag=rate_tag,
                unit=f"{schedule.currency}/kWh",
                source=schedule.source_url,
                inputs={"pack_id": schedule.pack_id, "pack_version": schedule.version},
                is_placeholder_sample=placeholder,
            ),
        )
        .with_entry(
            "energy_charge",
            ProvenancedValue.wrap(
                round(energy_charge_raw, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit=schedule.currency,
                source=src,
                formula="sum(allocated_kwh_i * rate_per_kwh_i)",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
        .with_entry(
            "fixed_charge",
            ProvenancedValue.wrap(
                round(fixed_charge_raw, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit=schedule.currency,
                source=src,
                formula="sanctioned_load_kw * fixed_charge_per_kw",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
        .with_entry(
            "fuel_adjustment_charge",
            ProvenancedValue.wrap(
                round(fuel_charge_raw, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit=schedule.currency,
                source=src,
                formula="consumption_kwh * fuel_adjustment_rate_per_kwh",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
        .with_entry(
            "fppca_rate",
            ProvenancedValue.wrap(
                round(fppca_rate, ROUND_DIGITS),
                tag=fppca_tag,
                unit=f"{schedule.currency}/kWh",
                source="user_override" if fppca_per_kwh is not None else schedule.source_url,
                inputs={"fppca_per_kwh": fppca_rate},
                is_placeholder_sample=placeholder if fppca_per_kwh is None else False,
            ),
        )
        .with_entry(
            "true_up_rate",
            ProvenancedValue.wrap(
                round(true_up_rate, ROUND_DIGITS),
                tag=true_up_tag,
                unit=f"{schedule.currency}/kWh",
                source="user_override" if true_up_per_kwh is not None else schedule.source_url,
                inputs={"true_up_per_kwh": true_up_rate},
                is_placeholder_sample=placeholder if true_up_per_kwh is None else False,
            ),
        )
        .with_entry(
            "tax_amount",
            ProvenancedValue.wrap(
                round(tax_raw, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit=schedule.currency,
                source=src,
                formula="subtotal_before_tax * (tax_rate_percent / 100)",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
        .with_entry(
            "total_bill",
            ProvenancedValue.wrap(
                round(total_raw, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit=schedule.currency,
                source=src,
                formula="subtotal_before_tax + tax_amount",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
    )

    return BillCalculationResult(
        pack_id=schedule.pack_id,
        pack_version=schedule.version,
        is_placeholder_sample=placeholder,
        currency=schedule.currency,
        billed_kwh=round(consumption_kwh, ROUND_DIGITS),
        sanctioned_load_kw=round(sanctioned_load_kw, ROUND_DIGITS),
        slab_breakdown=tuple(line_items),
        energy_charge=round(energy_charge_raw, ROUND_DIGITS),
        fixed_charge=round(fixed_charge_raw, ROUND_DIGITS),
        fuel_adjustment_charge=round(fuel_charge_raw, ROUND_DIGITS),
        fppca_charge=round(fppca_charge_raw, ROUND_DIGITS),
        true_up_charge=round(true_up_charge_raw, ROUND_DIGITS),
        power_factor_threshold=schedule.power_factor_threshold,
        tariff_notes=schedule.tariff_notes,
        subsidy_program_note=schedule.subsidy_program_note,
        subtotal_before_tax=round(subtotal_raw, ROUND_DIGITS),
        tax_amount=round(tax_raw, ROUND_DIGITS),
        total_bill=round(total_raw, ROUND_DIGITS),
        effective_rate_per_kwh=round(effective_rate, ROUND_DIGITS),
        marginal_rate_per_kwh=round(marginal_rate, ROUND_DIGITS),
        provenance=ledger,
    )
