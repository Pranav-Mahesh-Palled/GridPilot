"""Unit tests for local-first SQLite GridPilotStore."""

import pytest

from gridpilot_engine import GridPilotStore


def test_store_wal_and_foreign_keys_on_file(tmp_path):
    db_file = tmp_path / "gridpilot_test.db"
    with GridPilotStore(db_file) as store:
        assert store.journal_mode() == "wal"
        assert store.foreign_keys_enabled() is True


def test_round_trip_all_tables_in_memory():
    with GridPilotStore(":memory:") as store:
        assert store.foreign_keys_enabled() is True

        h_tariff = store.save_tariff_pack(
            "sample-res",
            "1.0.0",
            {"packId": "sample-res", "slabs": []},
            is_placeholder_sample=True,
        )
        got_tariff = store.get_tariff_pack("sample-res", "1.0.0")
        assert got_tariff is not None
        assert got_tariff["input_hash"] == h_tariff
        assert got_tariff["is_placeholder_sample"] is True

        readings = [
            {
                "interval_start": "2026-12-01T00:00",
                "interval_end": "2026-12-01T00:15",
                "kwh": 0.25,
                "kvah": 0.27,
                "power_factor": 0.93,
                "export_kwh": 0.0,
            }
        ]
        store.save_meter_upload(
            "upl-1",
            15,
            "interval_end",
            readings,
            dropped_pii_columns=["consumer_name", "meter_serial"],
            metadata={"source": "csv"},
            is_placeholder_sample=True,
        )
        got_upload = store.get_meter_upload("upl-1")
        assert got_upload is not None
        assert got_upload["row_count"] == 1
        assert got_upload["dropped_pii_columns"] == ["consumer_name", "meter_serial"]
        assert got_upload["readings"][0]["kwh"] == 0.25

        store.save_analysis_run(
            "run-1",
            "full_audit",
            {"total_bill": 500.0},
            is_placeholder_sample=True,
            upload_id="upl-1",
            pack_id="sample-res",
            pack_version="1.0.0",
        )
        got_run = store.get_analysis_run("run-1")
        assert got_run is not None
        assert got_run["payload"]["total_bill"] == 500.0

        store.save_evidence_pack(
            "ev-1",
            "a" * 64,
            {"allowed_numbers": [500.0]},
            is_placeholder_sample=True,
            run_id="run-1",
        )
        got_ev = store.get_evidence_pack("ev-1")
        assert got_ev is not None
        assert got_ev["pack_hash"] == "a" * 64


def test_store_rejects_pii_fields():
    with GridPilotStore(":memory:") as store:
        with pytest.raises(ValueError, match="PII"):
            store.save_analysis_run(
                "run-pii",
                "bad",
                {"consumer_name": "Alice", "total_bill": 100.0},
                is_placeholder_sample=False,
            )
        with pytest.raises(ValueError, match="PII"):
            store.save_tariff_pack(
                "bad-pack",
                "1.0.0",
                {"nested": {"meter_serial": "SN-123"}},
                is_placeholder_sample=False,
            )
