"""API contract tests for GridPilot FastAPI REST layer."""

from pathlib import Path

from fastapi.testclient import TestClient

from gridpilot_engine.api import MAX_CSV_UPLOAD_BYTES, create_app

FIXTURE_CSV = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "sample_meter_7d_15min.csv"


def _make_client(tmp_path: Path) -> TestClient:
    app = create_app(db_path=tmp_path / "test_api.db")
    return TestClient(app)


def test_health_tariffs_and_subsidy_policy(tmp_path):
    client = _make_client(tmp_path)

    r_health = client.get("/api/v1/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "ok"
    assert body["db_journal_mode"] == "wal"
    assert body["foreign_keys_enabled"] is True
    assert body["tariff_count"] >= 4

    r_tariffs = client.get("/api/v1/tariffs")
    assert r_tariffs.status_code == 200
    tariffs = r_tariffs.json()["tariffs"]
    placeholder_tariffs = [t for t in tariffs if t["isPlaceholderSample"] is True]
    verified_tariffs = [t for t in tariffs if t["isPlaceholderSample"] is False]
    assert len(placeholder_tariffs) == 2
    assert len(verified_tariffs) == 2
    assert {t["packId"] for t in verified_tariffs} == {
        "kerc-hescom-lt1-fy2627",
        "kerc-hescom-lt3a-fy2627",
    }

    # Verify meter analyze accepts tariff_id and applies pack PF threshold
    with FIXTURE_CSV.open("rb") as fh:
        r_meter = client.post(
            "/api/v1/meter/analyze",
            files={"file": ("sample.csv", fh, "text/csv")},
            data={"tariff_id": "kerc-hescom-lt3a-fy2627", "timestamp_convention": "interval_end"},
        )
    assert r_meter.status_code == 200
    assert r_meter.json()["isPlaceholderSample"] is False

    # Verify demo load still uses placeholder packs
    r_demo = client.post("/api/v1/demo/load")
    assert r_demo.status_code == 200
    assert r_demo.json()["isPlaceholderSample"] is True


def test_data_dir_env_override_loads_tariffs_and_policy(tmp_path, monkeypatch):
    repo_data = Path(__file__).resolve().parent.parent / "data"
    monkeypatch.setenv("GRIDPILOT_DATA_DIR", str(repo_data))
    client = _make_client(tmp_path)
    health = client.get("/api/v1/health").json()
    assert health["tariff_count"] == 4
    assert health["subsidy_policy_loaded"] is True

    r_pol = client.get("/api/v1/policies/subsidy")
    assert r_pol.status_code == 200
    assert r_pol.json()["effectiveUntil"] == "2027-03-31"
    assert r_pol.json()["applicationStatus"] == "reopening_scheduled_per_mnre_om"


def test_bill_optimize_solar_and_evidence_pack_flow(tmp_path):
    client = _make_client(tmp_path)

    # Bill compute
    r_bill = client.post(
        "/api/v1/bill/compute",
        json={
            "pack_id": "sample-residential-placeholder-v1",
            "consumption_kwh": 350.0,
            "sanctioned_load_kw": 2.0,
        },
    )
    assert r_bill.status_code == 200
    bill_data = r_bill.json()
    assert bill_data["isPlaceholderSample"] is True
    assert bill_data["bill"]["total_bill"] == 2178.75

    # ToD optimize
    r_tod = client.post(
        "/api/v1/optimize/schedule",
        json={
            "pack_id": "sample-commercial-tod-placeholder-v1",
            "base_rate_per_kwh": 10.0,
            "max_hourly_kwh": 5.0,
            "loads": [
                {
                    "load_id": "ev",
                    "name": "EV Charger",
                    "energy_kwh": 10.0,
                    "max_power_kw": 5.0,
                    "allowed_hours": list(range(24)),
                    "baseline_hours": [18, 19],
                }
            ],
        },
    )
    assert r_tod.status_code == 200
    assert r_tod.json()["optimization"]["estimated_savings"] > 0.0

    # Solar simulate
    r_solar = client.post(
        "/api/v1/solar/simulate",
        json={
            "request": {
                "roof_area_sqm": 40.0,
                "system_size_kw": 3.0,
                "unit_capex_per_kw": 55000.0,
                "annual_yield_kwh_per_kw": 1450.0,
                "tariff_rate_per_kwh": 8.0,
            },
            "include_subsidy_policy": True,
            "tod_pack_id": "sample-commercial-tod-placeholder-v1",
        },
    )
    assert r_solar.status_code == 200
    sdata = r_solar.json()
    assert sdata["policy_warning"]["effectiveUntil"] == "2027-03-31"
    assert sdata["solar_roi"]["subsidized"]["base"]["simple_payback_years"] < sdata["solar_roi"]["unsubsidized"]["base"]["simple_payback_years"]

    # Create & retrieve EvidencePack
    r_ep = client.post(
        "/api/v1/evidence-packs",
        json={
            "bill": bill_data["bill"],
            "tod_optimization": r_tod.json()["optimization"],
            "solar_roi": sdata["solar_roi"],
        },
    )
    assert r_ep.status_code == 200
    pack_id = r_ep.json()["pack_id"]
    assert r_ep.json()["placeholder_warning"] is True

    r_list = client.get("/api/v1/evidence-packs")
    assert r_list.status_code == 200
    assert any(p["pack_id"] == pack_id for p in r_list.json()["evidence_packs"])

    r_get = client.get(f"/api/v1/evidence-packs/{pack_id}")
    assert r_get.status_code == 200
    assert r_get.json()["pack_hash"] == r_ep.json()["pack_hash"]


def test_meter_analyze_strips_pii_and_rejects_bad_or_oversized_csv(tmp_path):
    client = _make_client(tmp_path)

    # Valid upload strips PII
    csv_bytes = FIXTURE_CSV.read_bytes()
    r_ok = client.post(
        "/api/v1/meter/analyze",
        files={"file": ("sample.csv", csv_bytes, "text/csv")},
        data={
            "timestamp_convention": "interval_end",
            "pack_id": "sample-residential-placeholder-v1",
        },
    )
    assert r_ok.status_code == 200
    ok_body = r_ok.json()
    assert set(ok_body["dropped_pii_columns"]) == {"consumer_name", "meter_serial", "account_id"}
    assert len(ok_body["hourly_profile"]) == 24
    assert ok_body["isPlaceholderSample"] is True

    # Invalid CSV returns 400
    r_bad = client.post(
        "/api/v1/meter/analyze",
        files={"file": ("bad.csv", b"timestamp,kwh\n2026-12-01 00:15,-1.0\n", "text/csv")},
    )
    assert r_bad.status_code == 400
    assert any(e["code"] == "negative_consumption" for e in r_bad.json()["detail"]["errors"])

    # Oversized CSV (>10 MB) returns 413
    oversized = b"a" * (MAX_CSV_UPLOAD_BYTES + 10)
    r_big = client.post(
        "/api/v1/meter/analyze",
        files={"file": ("big.csv", oversized, "text/csv")},
    )
    assert r_big.status_code == 413


def test_demo_load_seeds_full_payload(tmp_path):
    client = _make_client(tmp_path)
    r_demo = client.post("/api/v1/demo/load")
    assert r_demo.status_code == 200
    body = r_demo.json()
    assert body["demo"] is True
    assert body["isPlaceholderSample"] is True
    assert len(body["pack_hash"]) == 64
    assert set(body["dropped_pii_columns"]) == {"consumer_name", "meter_serial", "account_id"}
    assert len(body["hourly_profile"]) == 24
    assert len(body["anomalies"]["findings"]) >= 2
    assert body["tod_optimization"]["estimated_savings"] > 0.0
    assert len(body["solar_roi"]["subsidized"]["base"]["annual_generation_kwh_25y"]) == 25

    # Demo EvidencePack should now be persisted and retrievable
    r_get = client.get(f"/api/v1/evidence-packs/{body['pack_id']}")
    assert r_get.status_code == 200


def test_advisory_brief_persistence_and_exports(tmp_path):
    client = _make_client(tmp_path)
    demo = client.post("/api/v1/demo/load").json()
    pack_id = demo["pack_id"]

    # Generate brief in Hindi (offline template without GEMINI_API_KEY)
    r_brief = client.post(
        "/api/v1/advisory/brief",
        json={"pack_id": pack_id, "language": "hi", "force_offline": True},
    )
    assert r_brief.status_code == 200
    brief = r_brief.json()
    assert brief["language"] == "hi"
    assert brief["provenance_mode"] == "OFFLINE_TEMPLATE"
    assert brief["firewall_status"]["passed"] is True
    assert brief["firewall_fallback_used"] is True

    # List persisted briefs
    r_list = client.get(f"/api/v1/advisory/briefs/{pack_id}")
    assert r_list.status_code == 200
    assert r_list.json()["count"] == 1

    # Export Markdown report
    r_md = client.get(f"/api/v1/evidence-packs/{pack_id}/export?format=md&lang=hi")
    assert r_md.status_code == 200
    assert "text/markdown" in r_md.headers["content-type"]
    assert demo["pack_hash"] in r_md.text
    assert "[COMPUTED]" in r_md.text
    assert brief["headline"] in r_md.text

    # Export printable HTML report (offline-safe, zero external CDNs)
    r_html = client.get(f"/api/v1/evidence-packs/{pack_id}/export?format=html&lang=hi")
    assert r_html.status_code == 200
    assert "text/html" in r_html.headers["content-type"]
    assert "@media print" in r_html.text
    assert "https://cdn" not in r_html.text.lower()
    assert "fonts.googleapis.com" not in r_html.text.lower()
    assert "COMPUTED" in r_html.text
    assert "ESTIMATE" in r_html.text
