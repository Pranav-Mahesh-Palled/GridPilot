"""Deterministic constraint-based Time-of-Day (ToD) load optimizer."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .provenance import ProvenanceLedger, ProvenanceTag, ProvenancedValue
from .schemas import TariffSchedule

EPS = 1e-9
ROUND_DIGITS = 6


class FlexibleLoad(BaseModel):
    """A flexible daily appliance load eligible for ToD shifting."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    load_id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    energy_kwh: float = Field(..., ge=0.0)
    max_power_kw: float = Field(..., gt=0.0, description="Maximum kWh drawable in a single hour.")
    allowed_hours: tuple[int, ...] = Field(..., min_length=1)
    baseline_hours: tuple[int, ...] | None = Field(
        default=None,
        description="Optional baseline operating hours; if omitted, distributed evenly across allowed_hours.",
    )

    @model_validator(mode="after")
    def _validate_load(self) -> "FlexibleLoad":
        if len(set(self.allowed_hours)) != len(self.allowed_hours):
            raise ValueError(f"Load '{self.load_id}' contains duplicate allowed_hours")
        for h in self.allowed_hours:
            if not (0 <= h <= 23):
                raise ValueError(f"Load '{self.load_id}' has invalid allowed hour {h}; expected 0..23")

        max_capacity = len(self.allowed_hours) * self.max_power_kw
        if self.energy_kwh > max_capacity + EPS:
            raise ValueError(
                f"Load '{self.load_id}' requires {self.energy_kwh} kWh but allowed_hours capacity "
                f"is only {max_capacity} kWh"
            )

        if self.baseline_hours is not None:
            if not self.baseline_hours:
                raise ValueError(f"Load '{self.load_id}' baseline_hours cannot be empty if provided")
            if len(set(self.baseline_hours)) != len(self.baseline_hours):
                raise ValueError(f"Load '{self.load_id}' contains duplicate baseline_hours")
            for h in self.baseline_hours:
                if not (0 <= h <= 23):
                    raise ValueError(f"Load '{self.load_id}' has invalid baseline hour {h}; expected 0..23")
            baseline_cap = len(self.baseline_hours) * self.max_power_kw
            if self.energy_kwh > baseline_cap + EPS:
                raise ValueError(
                    f"Load '{self.load_id}' requires {self.energy_kwh} kWh but baseline_hours capacity "
                    f"is only {baseline_cap} kWh"
                )
        return self


class LoadScheduleAllocation(BaseModel):
    """Hourly allocation for a single load before and after optimization."""

    model_config = ConfigDict(frozen=True)

    load_id: str
    name: str
    energy_kwh: float = Field(..., ge=0.0)
    baseline_hourly_kwh: tuple[float, ...]
    optimized_hourly_kwh: tuple[float, ...]
    baseline_weighted_multiplier: float = Field(..., ge=0.0)
    optimized_weighted_multiplier: float = Field(..., ge=0.0)


class TodOptimizationResult(BaseModel):
    """Deterministic ToD load-shifting result with strict energy conservation."""

    model_config = ConfigDict(frozen=True)

    pack_id: str
    pack_version: str
    is_placeholder_sample: bool
    currency: str
    base_rate_per_kwh: float = Field(..., ge=0.0)

    total_energy_kwh: float = Field(..., ge=0.0)
    baseline_hourly_kwh: tuple[float, ...]
    optimized_hourly_kwh: tuple[float, ...]
    hourly_multipliers: tuple[float, ...]

    baseline_cost: float = Field(..., ge=0.0)
    optimized_cost: float = Field(..., ge=0.0)
    estimated_savings: float = Field(..., ge=0.0)
    allocations: tuple[LoadScheduleAllocation, ...]
    provenance: ProvenanceLedger


def _even_distribution(hours: tuple[int, ...], energy_kwh: float, max_power_kw: float) -> list[float]:
    """Deterministically distribute energy_kwh across hours respecting max_power_kw."""
    profile = [0.0] * 24
    if energy_kwh <= 0.0:
        return profile

    remaining = energy_kwh
    active = list(sorted(hours))
    while remaining > EPS and active:
        share = remaining / len(active)
        progressed = False
        next_active: list[int] = []
        for h in active:
            room = max_power_kw - profile[h]
            add = min(share, room, remaining)
            if add > 0.0:
                profile[h] += add
                remaining -= add
                progressed = True
            if max_power_kw - profile[h] > EPS:
                next_active.append(h)
        active = next_active
        if not progressed:
            break
    if remaining > EPS:
        raise ValueError(f"Unable to allocate full baseline energy; remaining={remaining}")
    return profile


def optimize_tod_schedule(
    schedule: TariffSchedule,
    loads: list[FlexibleLoad],
    base_rate_per_kwh: float,
    max_hourly_kwh: float | None = None,
    fixed_hourly_baseload_kwh: list[float] | None = None,
) -> TodOptimizationResult:
    """Shift flexible loads into lowest-cost allowed ToD hours while conserving energy.

    Guarantees:
    - Exact energy conservation per load and across total_energy_kwh.
    - Respects each load's allowed_hours and max_power_kw.
    - Respects optional global max_hourly_kwh cap (including fixed baseload).
    - Never increases cost above the baseline (returns baseline allocation if cheaper/equal).
    """
    if base_rate_per_kwh < 0.0:
        raise ValueError(f"base_rate_per_kwh must be non-negative, got {base_rate_per_kwh}")
    if max_hourly_kwh is not None and max_hourly_kwh < 0.0:
        raise ValueError(f"max_hourly_kwh must be non-negative, got {max_hourly_kwh}")

    if fixed_hourly_baseload_kwh is None:
        baseload = [0.0] * 24
    else:
        if len(fixed_hourly_baseload_kwh) != 24:
            raise ValueError("fixed_hourly_baseload_kwh must contain exactly 24 hourly values")
        if any(v < 0.0 for v in fixed_hourly_baseload_kwh):
            raise ValueError("fixed_hourly_baseload_kwh values must be non-negative")
        baseload = [float(v) for v in fixed_hourly_baseload_kwh]

    if max_hourly_kwh is not None:
        for h, v in enumerate(baseload):
            if v > max_hourly_kwh + EPS:
                raise ValueError(
                    f"Fixed baseload at hour {h} ({v} kWh) exceeds max_hourly_kwh ({max_hourly_kwh} kWh)"
                )

    multipliers = schedule.hourly_multipliers()
    total_flex_kwh = sum(load.energy_kwh for load in loads)
    total_baseload_kwh = sum(baseload)
    total_energy_kwh = total_flex_kwh + total_baseload_kwh

    baseline_total = list(baseload)
    optimized_total = list(baseload)
    allocations: list[LoadScheduleAllocation] = []

    # Sort loads deterministically: least flexible (fewest allowed hours) first, then largest energy
    ordered_loads = sorted(loads, key=lambda ld: (len(ld.allowed_hours), -ld.energy_kwh, ld.load_id))

    for load in ordered_loads:
        baseline_src_hours = load.baseline_hours if load.baseline_hours is not None else load.allowed_hours
        base_profile = _even_distribution(baseline_src_hours, load.energy_kwh, load.max_power_kw)

        # Greedy minimum-multiplier placement inside allowed_hours respecting grid cap
        opt_profile = [0.0] * 24
        remaining = load.energy_kwh
        candidate_hours = sorted(load.allowed_hours, key=lambda h: (multipliers[h], h))

        for h in candidate_hours:
            if remaining <= EPS:
                break
            global_room = float("inf") if max_hourly_kwh is None else max(0.0, max_hourly_kwh - optimized_total[h])
            add = min(remaining, load.max_power_kw, global_room)
            if add > 0.0:
                opt_profile[h] += add
                optimized_total[h] += add
                remaining -= add

        if remaining > EPS:
            raise ValueError(
                f"Infeasible schedule for load '{load.load_id}': "
                f"{round(remaining, ROUND_DIGITS)} kWh could not be placed under max_hourly_kwh={max_hourly_kwh}"
            )

        base_cost_load = sum(base_profile[h] * multipliers[h] * base_rate_per_kwh for h in range(24))
        opt_cost_load = sum(opt_profile[h] * multipliers[h] * base_rate_per_kwh for h in range(24))

        # Safety guarantee: never produce a load schedule worse than its baseline
        if opt_cost_load > base_cost_load + EPS:
            for h in range(24):
                optimized_total[h] -= opt_profile[h]
                opt_profile[h] = base_profile[h]
                optimized_total[h] += opt_profile[h]

        for h in range(24):
            baseline_total[h] += base_profile[h]

        base_wmult = (
            sum(base_profile[h] * multipliers[h] for h in range(24)) / load.energy_kwh
            if load.energy_kwh > 0.0
            else 0.0
        )
        opt_wmult = (
            sum(opt_profile[h] * multipliers[h] for h in range(24)) / load.energy_kwh
            if load.energy_kwh > 0.0
            else 0.0
        )

        allocations.append(
            LoadScheduleAllocation(
                load_id=load.load_id,
                name=load.name,
                energy_kwh=round(load.energy_kwh, ROUND_DIGITS),
                baseline_hourly_kwh=tuple(round(x, ROUND_DIGITS) for x in base_profile),
                optimized_hourly_kwh=tuple(round(x, ROUND_DIGITS) for x in opt_profile),
                baseline_weighted_multiplier=round(base_wmult, ROUND_DIGITS),
                optimized_weighted_multiplier=round(opt_wmult, ROUND_DIGITS),
            )
        )

    baseline_cost_raw = sum(baseline_total[h] * multipliers[h] * base_rate_per_kwh for h in range(24))
    optimized_cost_raw = sum(optimized_total[h] * multipliers[h] * base_rate_per_kwh for h in range(24))
    savings_raw = max(0.0, baseline_cost_raw - optimized_cost_raw)

    inputs_fingerprint = {
        "pack_id": schedule.pack_id,
        "pack_version": schedule.version,
        "base_rate_per_kwh": base_rate_per_kwh,
        "max_hourly_kwh": max_hourly_kwh,
        "loads": [ld.model_dump() for ld in loads],
        "fixed_hourly_baseload_kwh": baseload,
    }
    src = f"tod_optimizer:{schedule.pack_id}@{schedule.version}"
    placeholder = schedule.is_placeholder_sample

    ledger = (
        ProvenanceLedger()
        .with_entry(
            "total_energy_kwh",
            ProvenancedValue.wrap(
                round(total_energy_kwh, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit="kWh",
                source=src,
                formula="sum(load.energy_kwh) + sum(fixed_hourly_baseload_kwh)",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
        .with_entry(
            "baseline_cost",
            ProvenancedValue.wrap(
                round(baseline_cost_raw, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit=schedule.currency,
                source=src,
                formula="sum(baseline_hourly_kwh[h] * tod_multiplier[h] * base_rate_per_kwh)",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
        .with_entry(
            "optimized_cost",
            ProvenancedValue.wrap(
                round(optimized_cost_raw, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit=schedule.currency,
                source=src,
                formula="sum(optimized_hourly_kwh[h] * tod_multiplier[h] * base_rate_per_kwh)",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
        .with_entry(
            "estimated_savings",
            ProvenancedValue.wrap(
                round(savings_raw, ROUND_DIGITS),
                tag=ProvenanceTag.COMPUTED,
                unit=schedule.currency,
                source=src,
                formula="max(0, baseline_cost - optimized_cost)",
                inputs=inputs_fingerprint,
                is_placeholder_sample=placeholder,
            ),
        )
    )

    return TodOptimizationResult(
        pack_id=schedule.pack_id,
        pack_version=schedule.version,
        is_placeholder_sample=placeholder,
        currency=schedule.currency,
        base_rate_per_kwh=round(base_rate_per_kwh, ROUND_DIGITS),
        total_energy_kwh=round(total_energy_kwh, ROUND_DIGITS),
        baseline_hourly_kwh=tuple(round(x, ROUND_DIGITS) for x in baseline_total),
        optimized_hourly_kwh=tuple(round(x, ROUND_DIGITS) for x in optimized_total),
        hourly_multipliers=tuple(round(m, ROUND_DIGITS) for m in multipliers),
        baseline_cost=round(baseline_cost_raw, ROUND_DIGITS),
        optimized_cost=round(optimized_cost_raw, ROUND_DIGITS),
        estimated_savings=round(savings_raw, ROUND_DIGITS),
        allocations=tuple(allocations),
        provenance=ledger,
    )
