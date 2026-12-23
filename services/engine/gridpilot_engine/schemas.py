"""Pydantic v2 schemas for versioned JSON tariff packs and loader utilities."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TariffSlab(BaseModel):
    """A single progressive consumption slab [lower_kwh, upper_kwh)."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    lower_kwh: float = Field(..., alias="lowerKwh", ge=0.0)
    upper_kwh: float | None = Field(default=None, alias="upperKwh", gt=0.0)
    rate_per_kwh: float = Field(..., alias="ratePerKwh", ge=0.0)

    @model_validator(mode="after")
    def _validate_bounds(self) -> "TariffSlab":
        if self.upper_kwh is not None and self.upper_kwh <= self.lower_kwh:
            raise ValueError(
                f"Slab upperKwh ({self.upper_kwh}) must be strictly greater than lowerKwh ({self.lower_kwh})"
            )
        return self


class TodWindow(BaseModel):
    """Time-of-Day multiplier window over integer hours 0..23."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    name: str = Field(..., min_length=1)
    hours: tuple[int, ...] = Field(..., min_length=1)
    multiplier: float = Field(..., gt=0.0)

    @model_validator(mode="after")
    def _validate_hours(self) -> "TodWindow":
        if len(set(self.hours)) != len(self.hours):
            raise ValueError(f"ToD window '{self.name}' contains duplicate hours")
        for hour in self.hours:
            if not (0 <= hour <= 23):
                raise ValueError(f"ToD window '{self.name}' contains invalid hour {hour}; expected 0..23")
        return self


class TariffSchedule(BaseModel):
    """Versioned, date-stamped utility tariff pack loaded from JSON."""

    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="forbid")

    pack_id: str = Field(..., alias="packId", min_length=1)
    version: str = Field(..., min_length=1)
    is_placeholder_sample: bool = Field(default=False, alias="isPlaceholderSample")
    region: str = Field(..., min_length=1)
    utility: str = Field(..., min_length=1)
    category: Literal["residential", "pg_hostel", "rwa_common", "commercial_sme"]
    currency: str = Field(default="INR", min_length=3, max_length=3)
    effective_from: date = Field(..., alias="effectiveFrom")
    effective_to: date | None = Field(default=None, alias="effectiveTo")
    source_url: str = Field(..., alias="sourceUrl", min_length=1)
    notes: str | None = None

    billing_period_days: int = Field(default=30, alias="billingPeriodDays", gt=0, le=366)
    fixed_charge_per_kw: float = Field(default=0.0, alias="fixedChargePerKw", ge=0.0)
    fuel_adjustment_rate_per_kwh: float = Field(default=0.0, alias="fuelAdjustmentRatePerKwh", ge=0.0)
    tax_rate_percent: float = Field(default=0.0, alias="taxRatePercent", ge=0.0, le=100.0)

    # Optional regulator-specific parameters (backward-compatible defaults)
    power_factor_threshold: float = Field(default=0.90, alias="powerFactorThreshold", gt=0.0, le=1.0)
    power_factor_penalty_paise_per_unit_per_step: float = Field(
        default=0.0, alias="powerFactorPenaltyPaisePerUnitPerStep", ge=0.0
    )
    power_factor_penalty_step: float = Field(default=0.01, alias="powerFactorPenaltyStep", gt=0.0, le=0.5)
    power_factor_penalty_cap_paise_per_unit: float | None = Field(
        default=None, alias="powerFactorPenaltyCapPaisePerUnit", ge=0.0
    )
    optional_demand_fixed_charge_per_kw: float | None = Field(
        default=None, alias="optionalDemandFixedChargePerKw", ge=0.0
    )
    fppca_per_kwh: float = Field(default=0.0, alias="fppcaPerKwh", ge=0.0)
    true_up_per_kwh: float = Field(default=0.0, alias="trueUpPerKwh", ge=0.0)
    tariff_notes: str | None = Field(default=None, alias="tariffNotes")
    subsidy_program_note: str | None = Field(default=None, alias="subsidyProgramNote")
    verification_meta: dict[str, str] | None = Field(default=None, alias="verificationMeta")

    slabs: tuple[TariffSlab, ...] = Field(..., min_length=1)
    tod_windows: tuple[TodWindow, ...] = Field(default=(), alias="todWindows")

    @model_validator(mode="after")
    def _validate_schedule_integrity(self) -> "TariffSchedule":
        if self.effective_to is not None and self.effective_to < self.effective_from:
            raise ValueError("effectiveTo must be on or after effectiveFrom")

        # Validate slabs are contiguous, non-overlapping, start at 0, and end open-ended
        ordered = sorted(self.slabs, key=lambda s: s.lower_kwh)
        if ordered[0].lower_kwh != 0.0:
            raise ValueError(f"First tariff slab must start at 0.0 kWh, got {ordered[0].lower_kwh}")

        for idx, slab in enumerate(ordered):
            is_last = idx == len(ordered) - 1
            if not is_last:
                if slab.upper_kwh is None:
                    raise ValueError("Only the final tariff slab may have an unbounded (null) upperKwh")
                next_slab = ordered[idx + 1]
                if slab.upper_kwh != next_slab.lower_kwh:
                    raise ValueError(
                        f"Slab discontinuity/overlap between upperKwh={slab.upper_kwh} "
                        f"and next lowerKwh={next_slab.lower_kwh}"
                    )
            else:
                if slab.upper_kwh is not None:
                    raise ValueError("Final tariff slab must be open-ended (upperKwh=null) to cover all usage")

        # Validate ToD windows if provided: cover all 24 hours exactly once
        if self.tod_windows:
            seen: dict[int, str] = {}
            for window in self.tod_windows:
                for hour in window.hours:
                    if hour in seen:
                        raise ValueError(
                            f"ToD hour {hour} overlaps between windows '{seen[hour]}' and '{window.name}'"
                        )
                    seen[hour] = window.name
            missing = set(range(24)) - set(seen.keys())
            if missing:
                raise ValueError(f"ToD windows must cover all 24 hours; missing hours: {sorted(missing)}")

        return self

    def ordered_slabs(self) -> tuple[TariffSlab, ...]:
        """Return slabs sorted by lower_kwh ascending."""
        return tuple(sorted(self.slabs, key=lambda s: s.lower_kwh))

    def hourly_multipliers(self) -> list[float]:
        """Return a 24-element list of ToD multipliers indexed by hour 0..23."""
        if not self.tod_windows:
            return [1.0] * 24
        multipliers = [1.0] * 24
        for window in self.tod_windows:
            for hour in window.hours:
                multipliers[hour] = window.multiplier
        return multipliers


def load_tariff_schedule(path: str | Path) -> TariffSchedule:
    """Load and validate a TariffSchedule JSON pack from disk."""
    file_path = Path(path)
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    return TariffSchedule.model_validate(raw)
