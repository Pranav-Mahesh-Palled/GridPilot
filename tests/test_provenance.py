"""Unit tests for the GridPilot provenance envelope."""

import pytest
from pydantic import ValidationError

from gridpilot_engine import (
    ProvenanceLedger,
    ProvenanceTag,
    ProvenancedValue,
    compute_input_hash,
)


def test_input_hash_is_deterministic_across_key_order():
    h1 = compute_input_hash({"b": 2, "a": 1})
    h2 = compute_input_hash({"a": 1, "b": 2})
    assert h1 == h2
    assert len(h1) == 64


def test_provenanced_value_wrap_and_placeholder_flag():
    wrapped = ProvenancedValue.wrap(
        125.5,
        tag=ProvenanceTag.COMPUTED,
        unit="INR",
        source="tariff:sample@1.0.0",
        inputs={"kwh": 50},
        formula="kwh * rate",
        is_placeholder_sample=True,
    )
    assert wrapped.value == 125.5
    assert wrapped.provenance.tag is ProvenanceTag.COMPUTED
    assert wrapped.provenance.unit == "INR"
    assert wrapped.provenance.is_placeholder_sample is True
    assert len(wrapped.provenance.input_hash) == 64


def test_provenance_rejects_invalid_tag_and_missing_unit():
    with pytest.raises(ValidationError):
        ProvenancedValue.wrap(
            10.0,
            tag="HALLUCINATED",  # type: ignore[arg-type]
            unit="INR",
            source="test",
            inputs={},
        )
    with pytest.raises(ValidationError):
        ProvenancedValue.wrap(
            10.0,
            tag=ProvenanceTag.ESTIMATE,
            unit="",
            source="test",
            inputs={},
        )


def test_provenance_ledger_is_immutable():
    base = ProvenanceLedger()
    entry = ProvenancedValue.wrap(
        42.0,
        tag=ProvenanceTag.USER_INPUT,
        unit="kWh",
        source="manual_bill",
        inputs={"val": 42.0},
    )
    updated = base.with_entry("kwh", entry)
    assert "kwh" not in base.entries
    assert updated.entries["kwh"].value == 42.0
