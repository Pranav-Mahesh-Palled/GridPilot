"""Provenance envelope for GridPilot deterministic outputs.

Every numeric metric produced by GridPilot carries an explicit provenance tag:
- VERIFIED: Directly sourced from a versioned tariff schedule or authoritative dataset.
- COMPUTED: Produced deterministically by unit-tested engine math.
- ESTIMATE: Derived from modeled assumptions or heuristic projections.
- USER_INPUT: Provided directly by the end user.
"""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

T = TypeVar("T")


class ProvenanceTag(StrEnum):
    VERIFIED = "VERIFIED"
    COMPUTED = "COMPUTED"
    ESTIMATE = "ESTIMATE"
    USER_INPUT = "USER_INPUT"


def compute_input_hash(payload: Any) -> str:
    """Return a deterministic SHA-256 hex digest for JSON-serializable inputs."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class ProvenanceMeta(BaseModel):
    """Metadata describing how a value was obtained or calculated."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    tag: ProvenanceTag
    unit: str = Field(..., min_length=1, description="Measurement unit (e.g. INR, kWh, kW, %). ")
    source: str = Field(..., min_length=1, description="Authoritative source, formula name, or user field.")
    formula: str | None = Field(default=None, description="Optional deterministic formula expression.")
    input_hash: str = Field(..., min_length=64, max_length=64, description="SHA-256 digest of inputs.")
    is_placeholder_sample: bool = Field(
        default=False,
        description="True if derived from a placeholder/sample tariff pack rather than a real utility rate.",
    )
    notes: str | None = None

    @field_validator("input_hash")
    @classmethod
    def _validate_hex_sha256(cls, value: str) -> str:
        lower = value.lower()
        if any(ch not in "0123456789abcdef" for ch in lower):
            raise ValueError("input_hash must be a valid 64-character lowercase hex SHA-256 digest")
        return lower


class ProvenancedValue(BaseModel, Generic[T]):
    """A typed value wrapped in its provenance metadata envelope."""

    model_config = ConfigDict(frozen=True)

    value: T
    provenance: ProvenanceMeta

    @classmethod
    def wrap(
        cls,
        value: T,
        *,
        tag: ProvenanceTag,
        unit: str,
        source: str,
        inputs: Any,
        formula: str | None = None,
        is_placeholder_sample: bool = False,
        notes: str | None = None,
    ) -> "ProvenancedValue[T]":
        return cls(
            value=value,
            provenance=ProvenanceMeta(
                tag=tag,
                unit=unit,
                source=source,
                formula=formula,
                input_hash=compute_input_hash(inputs),
                is_placeholder_sample=is_placeholder_sample,
                notes=notes,
            ),
        )


class ProvenanceLedger(BaseModel):
    """Named collection of provenance-wrapped metrics for auditability."""

    model_config = ConfigDict(frozen=True)

    engine_version: str = Field(default="0.1.0")
    entries: dict[str, ProvenancedValue[Any]] = Field(default_factory=dict)

    def with_entry(self, key: str, entry: ProvenancedValue[Any]) -> "ProvenanceLedger":
        updated = dict(self.entries)
        updated[key] = entry
        return ProvenanceLedger(engine_version=self.engine_version, entries=updated)
