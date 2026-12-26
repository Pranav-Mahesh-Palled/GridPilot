"""Local-first FastAPI REST layer for GridPilot (Phase 3)."""

from __future__ import annotations

import os
from collections import defaultdict
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field

from .advisory import AdvisoryBrief, SupportedLocale, generate_advisory_brief
from .anomaly_detector import AnomalyDetectionResult, detect_anomalies
from .evidence_pack import EvidencePack, build_evidence_pack
from .report_export import render_html_report, render_markdown_report
from .meter_ingestion import MeterIngestionError, MeterIngestionResult, parse_meter_csv, parse_meter_csv_file
from .schemas import TariffSchedule, load_tariff_schedule
from .slab_calculator import BillCalculationResult, calculate_progressive_bill
from .solar_roi import SolarRoiRequest, SolarRoiResult, SolarSubsidyPolicy, evaluate_solar_roi, load_subsidy_policy
from .storage import GridPilotStore
from .tod_optimizer import FlexibleLoad, TodOptimizationResult, optimize_tod_schedule

MAX_CSV_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

def _resolve_data_dir() -> Path:
    """Resolve the GridPilot data/ directory across editable and site-packages installs."""
    override = os.getenv("GRIDPILOT_DATA_DIR", "").strip()
    if override:
        return Path(override).resolve()
    local_candidate = Path(__file__).resolve().parents[3] / "data"
    if local_candidate.exists():
        return local_candidate
    cwd_candidate = Path.cwd() / "data"
    if cwd_candidate.exists():
        return cwd_candidate
    return local_candidate


DATA_DIR = _resolve_data_dir()
REPO_ROOT = DATA_DIR.parent
TARIFFS_DIR = DATA_DIR / "tariffs"
SUBSIDY_POLICY_PATH = DATA_DIR / "policies" / "solar_subsidy_sample.json"
DEMO_METER_CSV_PATH = DATA_DIR / "fixtures" / "sample_meter_7d_15min.csv"


class BillComputeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack_id: str = Field(..., min_length=1)
    consumption_kwh: float = Field(..., ge=0.0)
    sanctioned_load_kw: float = Field(default=0.0, ge=0.0)
    fppca_per_kwh: float | None = Field(default=None, ge=0.0)
    true_up_per_kwh: float | None = Field(default=None, ge=0.0)


class OptimizeScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack_id: str = Field(..., min_length=1)
    loads: list[FlexibleLoad] = Field(..., min_length=1)
    base_rate_per_kwh: float = Field(..., ge=0.0)
    max_hourly_kwh: float | None = Field(default=None, ge=0.0)
    fixed_hourly_baseload_kwh: list[float] | None = None


class SolarSimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request: SolarRoiRequest
    include_subsidy_policy: bool = True
    tod_pack_id: str | None = None


class EvidencePackCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack_id: str | None = None
    bill: BillCalculationResult
    anomalies: AnomalyDetectionResult | None = None
    tod_optimization: TodOptimizationResult | None = None
    solar_roi: SolarRoiResult | None = None


class AdvisoryBriefRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pack_id: str = Field(..., min_length=1)
    language: SupportedLocale = "en"
    force_offline: bool = False


def _load_tariffs_map(tariffs_dir: Path = TARIFFS_DIR) -> dict[str, TariffSchedule]:
    tariffs: dict[str, TariffSchedule] = {}
    if not tariffs_dir.exists():
        return tariffs
    for file_path in sorted(tariffs_dir.glob("*.json")):
        sched = load_tariff_schedule(file_path)
        tariffs[sched.pack_id] = sched
    return tariffs


def _hourly_profile_summary(ingested: MeterIngestionResult) -> list[dict[str, Any]]:
    """Aggregate normalized meter readings into a 24-hour average profile for charting."""
    buckets: dict[int, list[float]] = defaultdict(list)
    pf_buckets: dict[int, list[float]] = defaultdict(list)
    for r in ingested.readings:
        h = r.interval_start.hour
        buckets[h].append(r.kwh)
        if r.power_factor is not None:
            pf_buckets[h].append(r.power_factor)
    summary: list[dict[str, Any]] = []
    for h in range(24):
        vals = buckets.get(h, [])
        avg_interval_kwh = (sum(vals) / len(vals)) if vals else 0.0
        intervals_per_hour = 60 / ingested.interval_minutes
        avg_hourly_kwh = avg_interval_kwh * intervals_per_hour
        pfs = pf_buckets.get(h, [])
        avg_pf = (sum(pfs) / len(pfs)) if pfs else None
        summary.append(
            {
                "hour": h,
                "label": f"{h:02d}:00",
                "avg_kwh_per_hour": round(avg_hourly_kwh, 4),
                "total_kwh": round(sum(vals), 4),
                "is_overnight_window": 1 <= h < 4,
                "avg_power_factor": None if avg_pf is None else round(avg_pf, 4),
            }
        )
    return summary


def _next_slab_info(schedule: TariffSchedule, bill: BillCalculationResult) -> dict[str, Any]:
    ordered = schedule.ordered_slabs()
    for slab in ordered:
        if slab.upper_kwh is not None and bill.billed_kwh < slab.upper_kwh:
            return {
                "current_slab_upper_kwh": slab.upper_kwh,
                "kwh_to_next_slab": round(slab.upper_kwh - bill.billed_kwh, 2),
                "current_marginal_rate": bill.marginal_rate_per_kwh,
            }
    return {
        "current_slab_upper_kwh": None,
        "kwh_to_next_slab": None,
        "current_marginal_rate": bill.marginal_rate_per_kwh,
    }


def _demo_loads() -> list[FlexibleLoad]:
    return [
        FlexibleLoad(
            load_id="ev-charger",
            name="EV Charger",
            energy_kwh=10.0,
            max_power_kw=3.5,
            allowed_hours=tuple(range(24)),
            baseline_hours=(18, 19, 20),
        ),
        FlexibleLoad(
            load_id="water-pump",
            name="Overhead Water Pump",
            energy_kwh=3.0,
            max_power_kw=1.5,
            allowed_hours=(6, 7, 8, 9, 10, 11, 12, 13, 18, 19),
            baseline_hours=(18, 19),
        ),
        FlexibleLoad(
            load_id="washing-machine",
            name="Washing Machine",
            energy_kwh=1.5,
            max_power_kw=1.0,
            allowed_hours=(6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 18, 19, 20),
            baseline_hours=(19, 20),
        ),
        FlexibleLoad(
            load_id="geyser",
            name="Water Geyser",
            energy_kwh=2.5,
            max_power_kw=2.0,
            allowed_hours=(4, 5, 6, 7, 8, 18, 19),
            baseline_hours=(18, 19),
        ),
    ]


def create_app(db_path: str | Path | None = None) -> FastAPI:
    data_dir = _resolve_data_dir()
    tariffs_dir = data_dir / "tariffs"
    subsidy_policy_path = data_dir / "policies" / "solar_subsidy_sample.json"
    demo_meter_csv_path = data_dir / "fixtures" / "sample_meter_7d_15min.csv"

    resolved_db = Path(db_path) if db_path is not None else Path(
        os.environ.get("GRIDPILOT_DB_PATH", str(data_dir / "gridpilot.db"))
    )

    app = FastAPI(
        title="GridPilot Local Engine API",
        version="0.3.0",
        description="Local-first deterministic energy billing, anomaly, ToD & solar ROI engine.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    store = GridPilotStore(resolved_db)
    tariffs = _load_tariffs_map(tariffs_dir)
    for sched in tariffs.values():
        store.save_tariff_pack(
            sched.pack_id,
            sched.version,
            sched.model_dump(mode="json", by_alias=True),
            is_placeholder_sample=sched.is_placeholder_sample,
        )
    subsidy_policy: SolarSubsidyPolicy | None = (
        load_subsidy_policy(subsidy_policy_path) if subsidy_policy_path.exists() else None
    )

    app.state.store = store
    app.state.tariffs = tariffs
    app.state.subsidy_policy = subsidy_policy
    app.state.demo_meter_csv_path = demo_meter_csv_path

    def _get_store(req: Request) -> GridPilotStore:
        return req.app.state.store

    def _get_tariff(req: Request, pack_id: str) -> TariffSchedule:
        sched = req.app.state.tariffs.get(pack_id)
        if sched is None:
            raise HTTPException(status_code=404, detail=f"Tariff pack '{pack_id}' not found")
        return sched

    @app.get("/api/v1/health")
    def health(request: Request) -> dict[str, Any]:
        st = _get_store(request)
        return {
            "status": "ok",
            "engine_version": "0.3.0",
            "db_path": st.db_path,
            "db_journal_mode": st.journal_mode(),
            "foreign_keys_enabled": st.foreign_keys_enabled(),
            "tariff_count": len(request.app.state.tariffs),
            "subsidy_policy_loaded": request.app.state.subsidy_policy is not None,
        }

    @app.get("/api/v1/tariffs")
    def list_tariffs(request: Request) -> dict[str, Any]:
        items = [s.model_dump(mode="json", by_alias=True) for s in request.app.state.tariffs.values()]
        return {
            "count": len(items),
            "any_placeholder_sample": any(s.is_placeholder_sample for s in request.app.state.tariffs.values()),
            "tariffs": items,
        }

    @app.get("/api/v1/policies/subsidy")
    def get_subsidy_policy(request: Request) -> dict[str, Any]:
        pol: SolarSubsidyPolicy | None = request.app.state.subsidy_policy
        if pol is None:
            raise HTTPException(status_code=404, detail="Subsidy policy pack not loaded")
        return pol.model_dump(mode="json", by_alias=True)

    @app.post("/api/v1/bill/compute")
    def compute_bill(body: BillComputeRequest, request: Request) -> dict[str, Any]:
        sched = _get_tariff(request, body.pack_id)
        result = calculate_progressive_bill(
            sched,
            consumption_kwh=body.consumption_kwh,
            sanctioned_load_kw=body.sanctioned_load_kw,
            fppca_per_kwh=body.fppca_per_kwh,
            true_up_per_kwh=body.true_up_per_kwh,
        )
        run_id = f"bill-{uuid4().hex[:12]}"
        _get_store(request).save_analysis_run(
            run_id,
            "bill_compute",
            result.model_dump(mode="json"),
            is_placeholder_sample=result.is_placeholder_sample,
            pack_id=sched.pack_id,
            pack_version=sched.version,
        )
        return {
            "run_id": run_id,
            "isPlaceholderSample": result.is_placeholder_sample,
            "source_url": sched.source_url,
            "next_slab": _next_slab_info(sched, result),
            "bill": result.model_dump(mode="json"),
        }

    @app.post("/api/v1/meter/analyze")
    async def analyze_meter(
        request: Request,
        file: UploadFile = File(...),
        timestamp_convention: Literal["interval_end", "interval_start"] = Form("interval_end"),
        pack_id: str | None = Form(None),
        tariff_id: str | None = Form(None),
        pf_threshold: float | None = Form(None),
    ) -> dict[str, Any]:
        raw_bytes = await file.read(MAX_CSV_UPLOAD_BYTES + 1)
        if len(raw_bytes) > MAX_CSV_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"CSV upload exceeds maximum allowed size of {MAX_CSV_UPLOAD_BYTES // (1024 * 1024)} MB",
            )
        if not raw_bytes:
            raise HTTPException(status_code=400, detail="Uploaded CSV file is empty")

        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise HTTPException(status_code=400, detail=f"CSV must be valid UTF-8: {exc}") from exc

        try:
            ingested = parse_meter_csv(text, timestamp_convention=timestamp_convention)
        except MeterIngestionError as exc:
            raise HTTPException(
                status_code=400,
                detail={
                    "message": str(exc),
                    "errors": [e.model_dump(mode="json") for e in exc.errors],
                },
            ) from exc

        active_pack_id = tariff_id or pack_id
        sched: TariffSchedule | None = _get_tariff(request, active_pack_id) if active_pack_id else None
        if pf_threshold is not None and not (0.0 < pf_threshold <= 1.0):
            raise HTTPException(status_code=400, detail="pf_threshold must be in (0, 1]")

        anomalies = detect_anomalies(ingested.readings, schedule=sched, pf_threshold=pf_threshold)
        st = _get_store(request)
        upload_id = f"upl-{uuid4().hex[:12]}"
        st.save_meter_upload(
            upload_id,
            ingested.interval_minutes,
            ingested.timestamp_convention,
            [r.to_storage_dict() for r in ingested.readings],
            dropped_pii_columns=list(ingested.dropped_pii_columns),
            metadata={"filename": Path(file.filename or "upload.csv").name, "total_kwh": ingested.total_kwh},
            is_placeholder_sample=sched.is_placeholder_sample if sched else False,
        )
        run_id = f"anom-{uuid4().hex[:12]}"
        st.save_analysis_run(
            run_id,
            "meter_analyze",
            anomalies.model_dump(mode="json"),
            is_placeholder_sample=anomalies.is_placeholder_sample,
            upload_id=upload_id,
            pack_id=sched.pack_id if sched else None,
            pack_version=sched.version if sched else None,
        )
        return {
            "upload_id": upload_id,
            "run_id": run_id,
            "interval_minutes": ingested.interval_minutes,
            "timestamp_convention": ingested.timestamp_convention,
            "row_count": len(ingested.readings),
            "total_kwh": ingested.total_kwh,
            "dropped_pii_columns": list(ingested.dropped_pii_columns),
            "isPlaceholderSample": anomalies.is_placeholder_sample,
            "hourly_profile": _hourly_profile_summary(ingested),
            "anomalies": anomalies.model_dump(mode="json"),
        }

    @app.post("/api/v1/optimize/schedule")
    def optimize_schedule_endpoint(body: OptimizeScheduleRequest, request: Request) -> dict[str, Any]:
        sched = _get_tariff(request, body.pack_id)
        try:
            result = optimize_tod_schedule(
                sched,
                loads=body.loads,
                base_rate_per_kwh=body.base_rate_per_kwh,
                max_hourly_kwh=body.max_hourly_kwh,
                fixed_hourly_baseload_kwh=body.fixed_hourly_baseload_kwh,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        run_id = f"tod-{uuid4().hex[:12]}"
        _get_store(request).save_analysis_run(
            run_id,
            "tod_optimize",
            result.model_dump(mode="json"),
            is_placeholder_sample=result.is_placeholder_sample,
            pack_id=sched.pack_id,
            pack_version=sched.version,
        )
        return {
            "run_id": run_id,
            "isPlaceholderSample": result.is_placeholder_sample,
            "optimization": result.model_dump(mode="json"),
        }

    @app.post("/api/v1/solar/simulate")
    def simulate_solar(body: SolarSimulateRequest, request: Request) -> dict[str, Any]:
        pol: SolarSubsidyPolicy | None = (
            request.app.state.subsidy_policy if body.include_subsidy_policy else None
        )
        tod_sched = _get_tariff(request, body.tod_pack_id) if body.tod_pack_id else None
        result = evaluate_solar_roi(body.request, policy=pol, tod_schedule=tod_sched)
        run_id = f"solar-{uuid4().hex[:12]}"
        _get_store(request).save_analysis_run(
            run_id,
            "solar_simulate",
            result.model_dump(mode="json"),
            is_placeholder_sample=result.is_placeholder_sample,
            pack_id=tod_sched.pack_id if tod_sched else None,
            pack_version=tod_sched.version if tod_sched else None,
        )
        return {
            "run_id": run_id,
            "isPlaceholderSample": result.is_placeholder_sample,
            "policy_warning": (
                {
                    "effectiveUntil": pol.effective_until,
                    "applicationStatus": pol.application_status,
                    "riskNote": pol.policy_risk_note,
                    "sourceUrl": pol.source_url,
                }
                if pol
                else None
            ),
            "solar_roi": result.model_dump(mode="json"),
        }

    @app.post("/api/v1/evidence-packs")
    def create_evidence_pack(body: EvidencePackCreateRequest, request: Request) -> dict[str, Any]:
        pack_id = body.pack_id or f"ev-{uuid4().hex[:12]}"
        pack = build_evidence_pack(
            pack_id,
            bill=body.bill,
            anomalies=body.anomalies,
            tod_optimization=body.tod_optimization,
            solar_roi=body.solar_roi,
        )
        _get_store(request).save_evidence_pack(
            pack.pack_id,
            pack.pack_hash,
            pack.model_dump(mode="json"),
            is_placeholder_sample=pack.placeholder_warning,
        )
        return {
            "pack_id": pack.pack_id,
            "pack_hash": pack.pack_hash,
            "placeholder_warning": pack.placeholder_warning,
            "allowed_number_count": len(pack.allowed_numbers),
            "evidence_pack": pack.model_dump(mode="json"),
        }

    @app.get("/api/v1/evidence-packs")
    def list_evidence_packs(request: Request) -> dict[str, Any]:
        items = _get_store(request).list_evidence_packs()
        return {"count": len(items), "evidence_packs": items}

    @app.get("/api/v1/evidence-packs/{pack_id}")
    def get_evidence_pack(pack_id: str, request: Request) -> dict[str, Any]:
        record = _get_store(request).get_evidence_pack(pack_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"EvidencePack '{pack_id}' not found")
        return record

    @app.post("/api/v1/advisory/brief")
    def create_advisory_brief(body: AdvisoryBriefRequest, request: Request) -> dict[str, Any]:
        st = _get_store(request)
        record = st.get_evidence_pack(body.pack_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"EvidencePack '{body.pack_id}' not found")
        pack = EvidencePack.model_validate(record["payload"])
        brief = generate_advisory_brief(
            pack,
            language=body.language,
            force_offline=body.force_offline,
        )
        st.save_advisory_brief(
            brief.brief_id,
            brief.pack_id,
            brief.language,
            brief.provenance_mode,
            firewall_passed=brief.firewall_status.passed,
            firewall_fallback_used=brief.firewall_fallback_used,
            attempts_used=brief.attempts_used,
            payload=brief.model_dump(mode="json"),
        )
        return brief.model_dump(mode="json")

    @app.get("/api/v1/advisory/briefs/{pack_id}")
    def list_advisory_briefs(pack_id: str, request: Request) -> dict[str, Any]:
        st = _get_store(request)
        items = st.list_advisory_briefs(pack_id)
        return {"pack_id": pack_id, "count": len(items), "briefs": items}

    @app.get("/api/v1/evidence-packs/{pack_id}/export")
    def export_evidence_pack(
        pack_id: str,
        request: Request,
        format: Literal["html", "md"] = Query("html"),
        lang: SupportedLocale = Query("en"),
    ):
        st = _get_store(request)
        record = st.get_evidence_pack(pack_id)
        if record is None:
            raise HTTPException(status_code=404, detail=f"EvidencePack '{pack_id}' not found")
        pack = EvidencePack.model_validate(record["payload"])

        brief_records = st.list_advisory_briefs(pack_id, language=lang)
        if not brief_records:
            brief_records = st.list_advisory_briefs(pack_id)
        latest_brief: AdvisoryBrief | None = (
            AdvisoryBrief.model_validate(brief_records[0]["payload"]) if brief_records else None
        )

        if format == "md":
            md = render_markdown_report(pack, brief=latest_brief, lang=lang)
            return PlainTextResponse(
                content=md,
                media_type="text/markdown; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="gridpilot-{pack_id}-{lang}.md"'},
            )
        html_doc = render_html_report(pack, brief=latest_brief, lang=lang)
        return HTMLResponse(content=html_doc, media_type="text/html; charset=utf-8")

    @app.post("/api/v1/demo/load")
    def load_demo(request: Request) -> dict[str, Any]:
        """One-click zero-network seed running the 7-day fixture across all Phase 2 engines."""
        res_sched = request.app.state.tariffs.get("sample-residential-placeholder-v1")
        comm_sched = request.app.state.tariffs.get("sample-commercial-tod-placeholder-v1")
        if res_sched is None or comm_sched is None:
            raise HTTPException(status_code=500, detail="Placeholder sample tariff packs missing from data/tariffs/")
        demo_csv: Path = request.app.state.demo_meter_csv_path
        if not demo_csv.exists():
            raise HTTPException(status_code=500, detail="Demo CSV fixture missing from data/fixtures/")

        ingested = parse_meter_csv_file(demo_csv, timestamp_convention="interval_end")
        monthly_projected_kwh = round((ingested.total_kwh / 7.0) * 30.0, 2)

        bill = calculate_progressive_bill(res_sched, consumption_kwh=monthly_projected_kwh, sanctioned_load_kw=3.0)
        anomalies = detect_anomalies(ingested.readings, schedule=res_sched, pf_threshold=0.90)
        loads = _demo_loads()
        tod = optimize_tod_schedule(
            comm_sched,
            loads=loads,
            base_rate_per_kwh=bill.marginal_rate_per_kwh,
            max_hourly_kwh=6.0,
        )
        solar_req = SolarRoiRequest(
            roof_area_sqm=45.0,
            system_size_kw=3.0,
            unit_capex_per_kw=55000.0,
            annual_yield_kwh_per_kw=1450.0,
            tariff_rate_per_kwh=bill.effective_rate_per_kwh or 7.0,
            tariff_inflation_rate=0.04,
            self_consumption_ratio=0.65,
            consumer_type="residential",
        )
        pol: SolarSubsidyPolicy | None = request.app.state.subsidy_policy
        solar = evaluate_solar_roi(solar_req, policy=pol, tod_schedule=comm_sched)

        pack_id = f"demo-{uuid4().hex[:8]}"
        pack = build_evidence_pack(
            pack_id,
            bill=bill,
            anomalies=anomalies,
            tod_optimization=tod,
            solar_roi=solar,
        )

        st = _get_store(request)
        upload_id = f"demo-upl-{uuid4().hex[:8]}"
        st.save_meter_upload(
            upload_id,
            ingested.interval_minutes,
            ingested.timestamp_convention,
            [r.to_storage_dict() for r in ingested.readings],
            dropped_pii_columns=list(ingested.dropped_pii_columns),
            metadata={"filename": demo_csv.name, "demo": True},
            is_placeholder_sample=True,
        )
        run_id = f"demo-run-{uuid4().hex[:8]}"
        st.save_analysis_run(
            run_id,
            "demo_full_seed",
            {"pack_id": pack.pack_id, "pack_hash": pack.pack_hash},
            is_placeholder_sample=True,
            upload_id=upload_id,
            pack_id=res_sched.pack_id,
            pack_version=res_sched.version,
        )
        st.save_evidence_pack(
            pack.pack_id,
            pack.pack_hash,
            pack.model_dump(mode="json"),
            is_placeholder_sample=pack.placeholder_warning,
            run_id=run_id,
        )

        return {
            "demo": True,
            "isPlaceholderSample": True,
            "upload_id": upload_id,
            "run_id": run_id,
            "pack_id": pack.pack_id,
            "pack_hash": pack.pack_hash,
            "dropped_pii_columns": list(ingested.dropped_pii_columns),
            "interval_minutes": ingested.interval_minutes,
            "timestamp_convention": ingested.timestamp_convention,
            "row_count": len(ingested.readings),
            "sample_total_kwh_7d": ingested.total_kwh,
            "projected_monthly_kwh": monthly_projected_kwh,
            "hourly_profile": _hourly_profile_summary(ingested),
            "next_slab": _next_slab_info(res_sched, bill),
            "tariff_pack_id": res_sched.pack_id,
            "tod_pack_id": comm_sched.pack_id,
            "demo_loads": [ld.model_dump(mode="json") for ld in loads],
            "policy_warning": (
                {
                    "effectiveUntil": pol.effective_until,
                    "applicationStatus": pol.application_status,
                    "riskNote": pol.policy_risk_note,
                    "sourceUrl": pol.source_url,
                }
                if pol
                else None
            ),
            "bill": bill.model_dump(mode="json"),
            "anomalies": anomalies.model_dump(mode="json"),
            "tod_optimization": tod.model_dump(mode="json"),
            "solar_roi": solar.model_dump(mode="json"),
            "evidence_pack_summary": {
                "pack_id": pack.pack_id,
                "pack_hash": pack.pack_hash,
                "placeholder_warning": pack.placeholder_warning,
                "allowed_number_count": len(pack.allowed_numbers),
            },
        }

    return app


app = create_app()
