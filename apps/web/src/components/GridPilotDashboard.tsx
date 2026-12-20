"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  Clock,
  Database,
  FileDown,
  FileText,
  Languages,
  Play,
  Printer,
  ShieldAlert,
  ShieldCheck,
  Sun,
  Upload,
  Zap,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  analyzeMeterCsv,
  fetchEvidencePack,
  fetchHealth,
  generateAdvisoryBrief,
  getReportExportUrl,
  listAdvisoryBriefs,
  listEvidencePacks,
  loadDemoSeed,
  optimizeSchedule,
  simulateSolar,
} from "@/lib/api";
import type {
  AdvisoryBrief,
  AnomalyResult,
  BillResult,
  EvidencePackSummary,
  FlexibleLoad,
  HourlyProfilePoint,
  NextSlabInfo,
  PolicyWarning,
  SolarRoiResult,
  SupportedLocale,
  TodOptimizationResult,
} from "@/lib/types";
import { ProvenanceBadge } from "./ProvenanceBadge";
import { WarningBanner } from "./WarningBanner";

function fmtInr(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return `₹${v.toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;
}

export function GridPilotDashboard() {
  const [apiStatus, setApiStatus] = useState<"checking" | "online" | "offline">("checking");
  const [loadingDemo, setLoadingDemo] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [isPlaceholder, setIsPlaceholder] = useState(true);
  const [policyWarning, setPolicyWarning] = useState<PolicyWarning | null>({
    effectiveUntil: "2027-03-31",
    applicationStatus: "paused_subject_to_portal_slots",
    riskNote: "Subsidy portal slots may be paused; always evaluate unsubsidized payback.",
    sourceUrl: "https://pmsuryaghar.gov.in/",
  });

  const [packId, setPackId] = useState<string | null>(null);
  const [packHash, setPackHash] = useState<string | null>(null);
  const [savedPacks, setSavedPacks] = useState<EvidencePackSummary[]>([]);
  const [droppedPii, setDroppedPii] = useState<string[]>([]);

  const [bill, setBill] = useState<BillResult | null>(null);
  const [nextSlab, setNextSlab] = useState<NextSlabInfo | null>(null);
  const [hourlyProfile, setHourlyProfile] = useState<HourlyProfilePoint[]>([]);
  const [anomalies, setAnomalies] = useState<AnomalyResult | null>(null);
  const [timestampConv, setTimestampConv] = useState<"interval_end" | "interval_start">("interval_end");
  const [uploadingCsv, setUploadingCsv] = useState(false);

  const [loads, setLoads] = useState<FlexibleLoad[]>([]);
  const [todPackId, setTodPackId] = useState("sample-commercial-tod-placeholder-v1");
  const [todResult, setTodResult] = useState<TodOptimizationResult | null>(null);
  const [optimizing, setOptimizing] = useState(false);

  const [solarResult, setSolarResult] = useState<SolarRoiResult | null>(null);
  const [simulatingSolar, setSimulatingSolar] = useState(false);
  const [solarInputs, setSolarInputs] = useState({
    roof_area_sqm: 45,
    system_size_kw: 3,
    unit_capex_per_kw: 55000,
    tariff_inflation_rate: 0.04,
    self_consumption_ratio: 0.65,
    battery_kwh: 0,
  });

  const [advisoryLang, setAdvisoryLang] = useState<SupportedLocale>("en");
  const [advisoryBrief, setAdvisoryBrief] = useState<AdvisoryBrief | null>(null);
  const [generatingBrief, setGeneratingBrief] = useState(false);

  const LOCALE_PILLS: Array<{ code: SupportedLocale; label: string }> = [
    { code: "en", label: "English" },
    { code: "hi", label: "हिन्दी" },
    { code: "kn", label: "ಕನ್ನಡ" },
    { code: "mr", label: "मराठी" },
  ];

  const handleGenerateBrief = async (lang: SupportedLocale = advisoryLang) => {
    if (!packId) return;
    setErrorMsg(null);
    setGeneratingBrief(true);
    try {
      const brief = await generateAdvisoryBrief({
        pack_id: packId,
        language: lang,
      });
      setAdvisoryBrief(brief);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to generate advisory brief.");
    } finally {
      setGeneratingBrief(false);
    }
  };

  const refreshPacks = useCallback(async () => {
    try {
      const list = await listEvidencePacks();
      setSavedPacks(list.evidence_packs);
    } catch {
      // ignore background list failures
    }
  }, []);

  useEffect(() => {
    fetchHealth()
      .then(() => {
        setApiStatus("online");
        return refreshPacks();
      })
      .catch(() => setApiStatus("offline"));
  }, [refreshPacks]);

  const handleLoadDemo = async () => {
    setErrorMsg(null);
    setLoadingDemo(true);
    try {
      const data = await loadDemoSeed();
      setApiStatus("online");
      setIsPlaceholder(data.isPlaceholderSample);
      setPolicyWarning(data.policy_warning);
      setPackId(data.pack_id);
      setPackHash(data.pack_hash);
      setDroppedPii(data.dropped_pii_columns);
      setBill(data.bill);
      setNextSlab(data.next_slab);
      setHourlyProfile(data.hourly_profile);
      setAnomalies(data.anomalies);
      setLoads(data.demo_loads);
      setTodPackId(data.tod_pack_id);
      setTodResult(data.tod_optimization);
      setSolarResult(data.solar_roi);
      setAdvisoryBrief(null);
      await refreshPacks();
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load demo data.");
    } finally {
      setLoadingDemo(false);
    }
  };

  const handleSelectSavedPack = async (selectedId: string) => {
    if (!selectedId) return;
    setErrorMsg(null);
    try {
      const rec = await fetchEvidencePack(selectedId);
      setPackId(rec.pack_id);
      setPackHash(rec.pack_hash);
      setIsPlaceholder(rec.is_placeholder_sample);
      setBill(rec.payload.bill);
      setAnomalies(rec.payload.anomalies);
      setTodResult(rec.payload.tod_optimization);
      setSolarResult(rec.payload.solar_roi);
      const briefs = await listAdvisoryBriefs(rec.pack_id);
      setAdvisoryBrief(briefs.briefs[0]?.payload ?? null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load saved pack.");
    }
  };

  const handleCsvUpload = async (file: File | undefined | null) => {
    if (!file) return;
    setErrorMsg(null);
    setUploadingCsv(true);
    try {
      const res = await analyzeMeterCsv(
        file,
        timestampConv,
        bill?.pack_id ?? "sample-residential-placeholder-v1"
      );
      setDroppedPii(res.dropped_pii_columns);
      setHourlyProfile(res.hourly_profile);
      setAnomalies(res.anomalies);
      setIsPlaceholder(res.isPlaceholderSample);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "CSV upload failed.");
    } finally {
      setUploadingCsv(false);
    }
  };

  const handleRunOptimize = async () => {
    if (!loads.length) return;
    setErrorMsg(null);
    setOptimizing(true);
    try {
      const res = await optimizeSchedule({
        pack_id: todPackId,
        loads,
        base_rate_per_kwh: bill?.marginal_rate_per_kwh ?? 8.0,
        max_hourly_kwh: 6.0,
      });
      setTodResult(res.optimization);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Optimization failed.");
    } finally {
      setOptimizing(false);
    }
  };

  const handleRunSolar = async (next = solarInputs) => {
    setErrorMsg(null);
    setSimulatingSolar(true);
    try {
      const res = await simulateSolar({
        roof_area_sqm: next.roof_area_sqm,
        system_size_kw: next.system_size_kw,
        unit_capex_per_kw: next.unit_capex_per_kw,
        tariff_rate_per_kwh: bill?.effective_rate_per_kwh || 7.5,
        tariff_inflation_rate: next.tariff_inflation_rate,
        self_consumption_ratio: next.self_consumption_ratio,
        battery_kwh: next.battery_kwh,
        tod_pack_id: todPackId,
      });
      setSolarResult(res.solar_roi);
      if (res.policy_warning) setPolicyWarning(res.policy_warning);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Solar simulation failed.");
    } finally {
      setSimulatingSolar(false);
    }
  };

  const slabChartData = useMemo(() => {
    if (!bill) return [];
    return bill.slab_breakdown.map((s) => ({
      name: s.upper_kwh ? `${s.lower_kwh}–${s.upper_kwh} kWh` : `${s.lower_kwh}+ kWh`,
      charge: Number(s.charge.toFixed(2)),
      kwh: Number(s.allocated_kwh.toFixed(1)),
      rate: s.rate_per_kwh,
    }));
  }, [bill]);

  const todChartData = useMemo(() => {
    if (!todResult) return [];
    return Array.from({ length: 24 }, (_, h) => ({
      hour: `${String(h).padStart(2, "0")}:00`,
      baseline: Number((todResult.baseline_hourly_kwh[h] ?? 0).toFixed(2)),
      optimized: Number((todResult.optimized_hourly_kwh[h] ?? 0).toFixed(2)),
      multiplier: todResult.hourly_multipliers[h] ?? 1,
    }));
  }, [todResult]);

  const solarChartData = useMemo(() => {
    if (!solarResult) return [];
    const rate = bill?.effective_rate_per_kwh || 7.5;
    const infl = solarInputs.tariff_inflation_rate;
    const sc = solarInputs.self_consumption_ratio;
    const blended = sc * rate * solarResult.tod_energy_multiplier_applied + (1 - sc) * 3.0;

    let cumUnsubCons = -solarResult.unsubsidized.conservative.net_capex;
    let cumUnsubBase = -solarResult.unsubsidized.base.net_capex;
    let cumUnsubOpt = -solarResult.unsubsidized.optimistic.net_capex;
    let cumSubBase = -solarResult.subsidized.base.net_capex;

    return Array.from({ length: 25 }, (_, yr) => {
      const f = (1 + infl) ** yr;
      cumUnsubCons += solarResult.unsubsidized.conservative.annual_generation_kwh_25y[yr] * blended * f;
      cumUnsubBase += solarResult.unsubsidized.base.annual_generation_kwh_25y[yr] * blended * f;
      cumUnsubOpt += solarResult.unsubsidized.optimistic.annual_generation_kwh_25y[yr] * blended * f;
      cumSubBase += solarResult.subsidized.base.annual_generation_kwh_25y[yr] * blended * f;
      return {
        year: `Y${yr + 1}`,
        unsubCons: Math.round(cumUnsubCons),
        unsubBase: Math.round(cumUnsubBase),
        unsubOpt: Math.round(cumUnsubOpt),
        subBase: Math.round(cumSubBase),
      };
    });
  }, [solarResult, bill, solarInputs]);

  const updateLoadField = (idx: number, field: "energy_kwh" | "max_power_kw", value: number) => {
    setLoads((prev) =>
      prev.map((ld, i) => (i === idx ? { ...ld, [field]: Math.max(0, value) } : ld))
    );
  };

  return (
    <div className="min-h-screen bg-grid-bg">
      <WarningBanner
        isPlaceholderSample={isPlaceholder}
        policyWarning={policyWarning}
      />

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
        {/* Header & EvidencePack Bar */}
        <header className="flex flex-col gap-4 rounded-xl border border-grid-border bg-grid-surface p-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-1">
            <div className="flex items-center gap-2.5">
              <Zap className="h-6 w-6 text-grid-accent" />
              <h1 className="text-xl font-bold tracking-tight text-white">
                GridPilot
              </h1>
              <span
                className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                  apiStatus === "online"
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                    : apiStatus === "offline"
                    ? "border-rose-500/40 bg-rose-500/15 text-rose-300"
                    : "border-slate-600 bg-slate-800 text-slate-300"
                }`}
              >
                Engine {apiStatus}
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Deterministic billing, anomaly inspection, ToD load shifting &amp;
              solar ROI — local SQLite, zero hardcoded utility rates.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {savedPacks.length > 0 && (
              <select
                aria-label="Saved EvidencePack scenarios"
                value={packId ?? ""}
                onChange={(e) => handleSelectSavedPack(e.target.value)}
                className="rounded-lg border border-grid-border bg-grid-bg px-3 py-2 text-xs text-slate-200 focus:border-grid-accent focus:outline-none"
              >
                <option value="" disabled>
                  Saved EvidencePacks ({savedPacks.length})
                </option>
                {savedPacks.map((p) => (
                  <option key={p.pack_id} value={p.pack_id}>
                    {p.pack_id} — {p.pack_hash.slice(0, 8)}
                  </option>
                ))}
              </select>
            )}

            <button
              onClick={handleLoadDemo}
              disabled={loadingDemo}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-cyan-400 disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5" />
              {loadingDemo ? "Running Engine…" : "Load 7-Day Demo"}
            </button>
          </div>
        </header>

        {errorMsg && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-950/60 px-4 py-3 text-xs text-rose-200">
            {errorMsg}
          </div>
        )}

        {/* Active EvidencePack Audit Bar */}
        {packHash && (
          <section className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-grid-border bg-slate-900/70 px-4 py-2.5 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <span className="inline-flex items-center gap-1.5 text-slate-300">
                <Database className="h-3.5 w-3.5 text-grid-accent" />
                Pack: <code className="font-mono text-cyan-300">{packId}</code>
              </span>
              <span className="font-mono text-slate-400">
                SHA-256: {packHash.slice(0, 16)}…
              </span>
              <ProvenanceBadge tag="COMPUTED" source="evidence_pack_sha256" />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {droppedPii.length > 0 && (
                <span className="inline-flex items-center gap-1.5 rounded border border-emerald-500/40 bg-emerald-500/10 px-2 py-0.5 text-[11px] text-emerald-300">
                  <ShieldCheck className="h-3 w-3" />
                  PII Stripped: {droppedPii.join(", ")}
                </span>
              )}
            </div>
          </section>
        )}

        {/* Empty State */}
        {!bill && (
          <section className="rounded-xl border border-dashed border-grid-border bg-grid-surface/60 p-10 text-center">
            <Zap className="mx-auto mb-3 h-8 w-8 text-grid-accent" />
            <h2 className="text-base font-semibold text-white">
              Ready to Analyze Energy Data
            </h2>
            <p className="mx-auto mt-1 max-w-md text-xs text-slate-400">
              Click <strong>Load 7-Day Demo</strong> to seed the local SQLite
              database with the synthetic 15-min IS 15959 fixture, placeholder
              tariff packs, deferrable loads, and solar ROI projections.
            </p>
            <button
              onClick={handleLoadDemo}
              disabled={loadingDemo}
              className="mt-5 inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-5 py-2.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-60"
            >
              <Play className="h-4 w-4" />
              {loadingDemo ? "Loading…" : "Load 7-Day Demo"}
            </button>
          </section>
        )}

        {bill && (
          <>
            {/* KPI Summary Row */}
            <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-grid-border bg-grid-surface p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs text-slate-400">Projected Monthly Bill</span>
                  <ProvenanceBadge tag="COMPUTED" source={`tariff:${bill.pack_id}`} />
                </div>
                <p className="mt-2 text-2xl font-bold tabular-nums text-white">
                  {fmtInr(bill.total_bill, 2)}
                </p>
                <p className="mt-1 text-[11px] tabular-nums text-slate-400">
                  {bill.billed_kwh.toFixed(1)} kWh billed · {bill.sanctioned_load_kw} kW load
                </p>
              </div>

              <div className="rounded-xl border border-grid-border bg-grid-surface p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs text-slate-400">Marginal / Effective Rate</span>
                  <ProvenanceBadge tag="COMPUTED" source="slab_calculator" />
                </div>
                <p className="mt-2 text-2xl font-bold tabular-nums text-cyan-300">
                  ₹{bill.marginal_rate_per_kwh.toFixed(2)}
                  <span className="ml-1.5 text-sm font-normal text-slate-400">
                    / ₹{bill.effective_rate_per_kwh.toFixed(2)}
                  </span>
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  {nextSlab?.kwh_to_next_slab != null
                    ? `${nextSlab.kwh_to_next_slab} kWh to next slab cliff`
                    : "In top open-ended slab tier"}
                </p>
              </div>

              <div className="rounded-xl border border-grid-border bg-grid-surface p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs text-slate-400">Daily ToD Shift Savings</span>
                  <ProvenanceBadge tag="COMPUTED" source="tod_optimizer" />
                </div>
                <p className="mt-2 text-2xl font-bold tabular-nums text-emerald-300">
                  {fmtInr(todResult?.estimated_savings ?? 0, 2)}
                </p>
                <p className="mt-1 text-[11px] tabular-nums text-slate-400">
                  ~{fmtInr((todResult?.estimated_savings ?? 0) * 30)} / mo ·{" "}
                  {fmtInr((todResult?.estimated_savings ?? 0) * 365)} / yr
                </p>
              </div>

              <div className="rounded-xl border border-grid-border bg-grid-surface p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs text-slate-400">Solar Payback (Base)</span>
                  <ProvenanceBadge tag="ESTIMATE" source="solar_roi_sensitivity" />
                </div>
                <p className="mt-2 text-2xl font-bold tabular-nums text-amber-300">
                  {solarResult?.subsidized.base.simple_payback_years ?? "—"} yr
                  <span className="ml-1.5 text-sm font-normal text-slate-400">
                    / {solarResult?.unsubsidized.base.simple_payback_years ?? "—"} yr
                  </span>
                </p>
                <p className="mt-1 text-[11px] text-slate-400">
                  Subsidized vs. unsubsidized ({solarResult?.system_size_kw ?? 0} kW)
                </p>
              </div>
            </section>

            {/* Section 1: Bill Slab Waterfall */}
            <section className="rounded-xl border border-grid-border bg-grid-surface p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <BarChart3 className="h-4 w-4 text-grid-accent" />
                  <h2 className="text-sm font-semibold text-white">
                    Bill Slab Waterfall
                  </h2>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <ProvenanceBadge
                    tag={bill.is_placeholder_sample ? "ESTIMATE" : "VERIFIED"}
                    source={`tariff:${bill.pack_id}@${bill.pack_version}`}
                  />
                  <ProvenanceBadge tag="COMPUTED" source="calculate_progressive_bill" />
                </div>
              </div>

              <div className="grid gap-5 lg:grid-cols-3">
                <div className="h-64 lg:col-span-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={slabChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E2D47" />
                      <XAxis dataKey="name" stroke="#94A3B8" fontSize={11} />
                      <YAxis stroke="#94A3B8" fontSize={11} tickFormatter={(v) => `₹${v}`} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0B1120",
                          borderColor: "#1E2D47",
                          fontSize: 12,
                        }}
                        formatter={(value: number) => [`₹${value.toFixed(2)}`, "Slab Charge"]}
                      />
                      <Bar dataKey="charge" radius={[4, 4, 0, 0]}>
                        {slabChartData.map((_, i) => (
                          <Cell
                            key={i}
                            fill={i === 0 ? "#10B981" : i === 1 ? "#22D3EE" : "#F59E0B"}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>

                <div className="space-y-2 rounded-lg border border-grid-border bg-grid-bg/60 p-4 text-xs">
                  <div className="flex justify-between">
                    <span className="text-slate-400">Energy Charge</span>
                    <span className="font-mono tabular-nums">{fmtInr(bill.energy_charge, 2)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Fixed Charge</span>
                    <span className="font-mono tabular-nums">{fmtInr(bill.fixed_charge, 2)}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Fuel Adjustment</span>
                    <span className="font-mono tabular-nums">
                      {fmtInr(bill.fuel_adjustment_charge, 2)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Tax</span>
                    <span className="font-mono tabular-nums">{fmtInr(bill.tax_amount, 2)}</span>
                  </div>
                  <div className="mt-2 flex justify-between border-t border-grid-border pt-2 font-semibold text-white">
                    <span>Total Bill</span>
                    <span className="font-mono tabular-nums">{fmtInr(bill.total_bill, 2)}</span>
                  </div>
                  <div className="pt-2">
                    <ProvenanceBadge tag="COMPUTED" source="energy+fixed+fuel+tax" />
                  </div>
                </div>
              </div>
            </section>

            {/* Section 2: Smart-Meter CSV & Anomaly Inspector */}
            <section className="rounded-xl border border-grid-border bg-grid-surface p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-grid-accent" />
                  <h2 className="text-sm font-semibold text-white">
                    Smart-Meter CSV &amp; Anomaly Inspector
                  </h2>
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <label className="inline-flex items-center gap-1.5 text-slate-400">
                    Timestamp:
                    <select
                      value={timestampConv}
                      onChange={(e) =>
                        setTimestampConv(
                          e.target.value as "interval_end" | "interval_start"
                        )
                      }
                      className="rounded border border-grid-border bg-grid-bg px-2 py-1 text-slate-200"
                    >
                      <option value="interval_end">interval_end (IS 15959)</option>
                      <option value="interval_start">interval_start</option>
                    </select>
                  </label>
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded border border-cyan-500/40 bg-cyan-500/10 px-2.5 py-1 font-medium text-cyan-300 hover:bg-cyan-500/20">
                    <Upload className="h-3.5 w-3.5" />
                    {uploadingCsv ? "Parsing…" : "Upload CSV"}
                    <input
                      type="file"
                      accept=".csv,text/csv"
                      className="hidden"
                      onChange={(e) => handleCsvUpload(e.target.files?.[0])}
                    />
                  </label>
                </div>
              </div>

              <div className="grid gap-5 lg:grid-cols-5">
                <div className="h-64 lg:col-span-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={hourlyProfile}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E2D47" />
                      <XAxis dataKey="label" stroke="#94A3B8" fontSize={10} interval={1} />
                      <YAxis stroke="#94A3B8" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0B1120",
                          borderColor: "#1E2D47",
                          fontSize: 12,
                        }}
                        formatter={(v: number) => [`${v.toFixed(2)} kWh/hr`, "Avg Load"]}
                      />
                      <Bar dataKey="avg_kwh_per_hour" radius={[2, 2, 0, 0]}>
                        {hourlyProfile.map((pt, i) => (
                          <Cell
                            key={i}
                            fill={pt.is_overnight_window ? "#F43F5E" : "#22D3EE"}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                  <div className="mt-1 flex items-center justify-between text-[10px] text-slate-400">
                    <span>Red bars = overnight baseload window (01:00–04:00)</span>
                    <ProvenanceBadge tag="COMPUTED" source="meter_hourly_profile" />
                  </div>
                </div>

                <div className="space-y-2.5 lg:col-span-2">
                  {(anomalies?.findings ?? []).map((f) => (
                    <div
                      key={f.finding_id}
                      className="rounded-lg border border-grid-border bg-grid-bg/60 p-3 text-xs"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-semibold text-white">{f.title}</span>
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                            f.severity === "high"
                              ? "bg-rose-500/20 text-rose-300"
                              : f.severity === "medium"
                              ? "bg-amber-500/20 text-amber-300"
                              : "bg-slate-700 text-slate-300"
                          }`}
                        >
                          {f.severity}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-400">{f.explanation}</p>
                      <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-[11px] tabular-nums text-amber-300">
                          Impact: {fmtInr(f.estimated_monthly_rupee_impact.low)}–
                          {fmtInr(f.estimated_monthly_rupee_impact.high)}/mo
                        </span>
                        <ProvenanceBadge tag="ESTIMATE" source={f.formula_id} />
                      </div>
                    </div>
                  ))}
                  {anomalies && anomalies.findings.length === 0 && (
                    <p className="text-xs text-slate-400">No anomalies detected.</p>
                  )}
                </div>
              </div>
            </section>

            {/* Section 3: ToD Load-Shift Scheduler */}
            <section className="rounded-xl border border-grid-border bg-grid-surface p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Clock className="h-4 w-4 text-grid-accent" />
                  <h2 className="text-sm font-semibold text-white">
                    ToD Load-Shift Scheduler
                  </h2>
                </div>
                <div className="flex items-center gap-2">
                  <ProvenanceBadge tag="COMPUTED" source={`tod_optimizer:${todPackId}`} />
                  <button
                    onClick={handleRunOptimize}
                    disabled={optimizing}
                    className="rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-60"
                  >
                    {optimizing ? "Optimizing…" : "Re-Optimize"}
                  </button>
                </div>
              </div>

              <div className="grid gap-5 lg:grid-cols-5">
                <div className="overflow-x-auto lg:col-span-2">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-grid-border text-slate-400">
                        <th className="py-2 pr-2 font-medium">Appliance</th>
                        <th className="py-2 px-2 font-medium">kWh</th>
                        <th className="py-2 pl-2 font-medium">Max kW</th>
                      </tr>
                    </thead>
                    <tbody>
                      {loads.map((ld, idx) => (
                        <tr key={ld.load_id} className="border-b border-grid-border/50">
                          <td className="py-2 pr-2 text-slate-200">{ld.name}</td>
                          <td className="py-2 px-2">
                            <input
                              type="number"
                              step="0.5"
                              min="0"
                              value={ld.energy_kwh}
                              onChange={(e) =>
                                updateLoadField(idx, "energy_kwh", Number(e.target.value))
                              }
                              className="w-16 rounded border border-grid-border bg-grid-bg px-1.5 py-1 font-mono text-xs text-white"
                            />
                          </td>
                          <td className="py-2 pl-2">
                            <input
                              type="number"
                              step="0.5"
                              min="0.5"
                              value={ld.max_power_kw}
                              onChange={(e) =>
                                updateLoadField(idx, "max_power_kw", Number(e.target.value))
                              }
                              className="w-16 rounded border border-grid-border bg-grid-bg px-1.5 py-1 font-mono text-xs text-white"
                            />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="mt-2">
                    <ProvenanceBadge tag="USER_INPUT" source="flexible_loads_table" />
                  </div>
                </div>

                <div className="h-64 lg:col-span-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={todChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E2D47" />
                      <XAxis dataKey="hour" stroke="#94A3B8" fontSize={10} interval={1} />
                      <YAxis stroke="#94A3B8" fontSize={11} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0B1120",
                          borderColor: "#1E2D47",
                          fontSize: 12,
                        }}
                      />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Bar dataKey="baseline" name="Current (kWh)" fill="#F43F5E" radius={[2, 2, 0, 0]} />
                      <Bar dataKey="optimized" name="Optimized (kWh)" fill="#10B981" radius={[2, 2, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </section>

            {/* Section 4: Solar + Battery ROI Simulator */}
            <section className="rounded-xl border border-grid-border bg-grid-surface p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Sun className="h-4 w-4 text-amber-400" />
                  <h2 className="text-sm font-semibold text-white">
                    Solar + Battery ROI Simulator (25-Year Sensitivity)
                  </h2>
                </div>
                <div className="flex items-center gap-2">
                  <ProvenanceBadge tag="ESTIMATE" source="solar_roi_sensitivity" />
                  <button
                    onClick={() => handleRunSolar(solarInputs)}
                    disabled={simulatingSolar}
                    className="rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-60"
                  >
                    {simulatingSolar ? "Simulating…" : "Update Simulation"}
                  </button>
                </div>
              </div>

              <div className="grid gap-5 lg:grid-cols-5">
                <div className="space-y-3 text-xs lg:col-span-2">
                  {[
                    { key: "roof_area_sqm", label: "Roof Area (m²)", min: 10, max: 200, step: 5 },
                    { key: "system_size_kw", label: "System Size (kW)", min: 1, max: 15, step: 0.5 },
                    { key: "unit_capex_per_kw", label: "Capex (₹/kW)", min: 35000, max: 85000, step: 1000 },
                    { key: "tariff_inflation_rate", label: "Tariff Inflation", min: 0, max: 0.12, step: 0.005 },
                    { key: "self_consumption_ratio", label: "Self-Consumption", min: 0.2, max: 1, step: 0.05 },
                    { key: "battery_kwh", label: "Battery Storage (kWh)", min: 0, max: 15, step: 1 },
                  ].map((ctrl) => {
                    const val = solarInputs[ctrl.key as keyof typeof solarInputs];
                    return (
                      <div key={ctrl.key}>
                        <div className="mb-1 flex justify-between">
                          <span className="text-slate-300">{ctrl.label}</span>
                          <span className="font-mono tabular-nums text-cyan-300">
                            {ctrl.key === "tariff_inflation_rate" || ctrl.key === "self_consumption_ratio"
                              ? `${(val * 100).toFixed(1)}%`
                              : ctrl.key === "unit_capex_per_kw"
                              ? fmtInr(val)
                              : val}
                          </span>
                        </div>
                        <input
                          type="range"
                          min={ctrl.min}
                          max={ctrl.max}
                          step={ctrl.step}
                          value={val}
                          onChange={(e) =>
                            setSolarInputs((prev) => ({
                              ...prev,
                              [ctrl.key]: Number(e.target.value),
                            }))
                          }
                          className="w-full accent-cyan-400"
                        />
                      </div>
                    );
                  })}
                  <ProvenanceBadge tag="USER_INPUT" source="solar_simulator_sliders" />
                </div>

                <div className="h-72 lg:col-span-3">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={solarChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E2D47" />
                      <XAxis dataKey="year" stroke="#94A3B8" fontSize={10} interval={3} />
                      <YAxis
                        stroke="#94A3B8"
                        fontSize={11}
                        tickFormatter={(v) => `₹${Math.round(v / 1000)}k`}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "#0B1120",
                          borderColor: "#1E2D47",
                          fontSize: 12,
                        }}
                        formatter={(v: number) => [fmtInr(v), ""]}
                      />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      <Line type="monotone" dataKey="subBase" name="Subsidized (Base)" stroke="#10B981" strokeWidth={2.5} dot={false} />
                      <Line type="monotone" dataKey="unsubOpt" name="Unsubsidized (Optimistic)" stroke="#22D3EE" strokeDasharray="4 2" dot={false} />
                      <Line type="monotone" dataKey="unsubBase" name="Unsubsidized (Base)" stroke="#F59E0B" strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="unsubCons" name="Unsubsidized (Conservative)" stroke="#F43F5E" strokeDasharray="4 2" dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </section>

            {/* Section 5: Advisory Brief & Exportable Report */}
            <section className="rounded-xl border border-grid-border bg-grid-surface p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Languages className="h-4 w-4 text-grid-accent" />
                  <h2 className="text-sm font-semibold text-white">
                    Advisory Brief &amp; Exportable Report
                  </h2>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {LOCALE_PILLS.map((loc) => (
                    <button
                      key={loc.code}
                      onClick={() => setAdvisoryLang(loc.code)}
                      className={`rounded-full border px-2.5 py-1 text-xs font-medium transition ${
                        advisoryLang === loc.code
                          ? "border-cyan-400 bg-cyan-500/20 text-cyan-200"
                          : "border-grid-border bg-grid-bg text-slate-300 hover:border-slate-500"
                      }`}
                    >
                      {loc.label}
                    </button>
                  ))}
                  <button
                    onClick={() => handleGenerateBrief(advisoryLang)}
                    disabled={!packId || generatingBrief}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-60"
                  >
                    <FileText className="h-3.5 w-3.5" />
                    {generatingBrief ? "Generating…" : "Generate Brief"}
                  </button>
                </div>
              </div>

              {/* Export Links */}
              {packId && (
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-grid-border bg-grid-bg/60 px-3 py-2 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-slate-400">
                      Offline-safe report export ({advisoryLang.toUpperCase()}):
                    </span>
                    <ProvenanceBadge
                      tag={advisoryBrief?.provenance_mode === "GEMINI_GROUNDED" ? "VERIFIED" : "COMPUTED"}
                      source={advisoryBrief?.provenance_mode ?? "OFFLINE_TEMPLATE"}
                    />
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <a
                      href={getReportExportUrl(packId, "md", advisoryLang)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded border border-grid-border bg-grid-surface px-2.5 py-1 text-xs text-slate-200 hover:border-cyan-400 hover:text-cyan-200"
                    >
                      <FileDown className="h-3.5 w-3.5" />
                      Download Markdown
                    </a>
                    <a
                      href={getReportExportUrl(packId, "html", advisoryLang)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-xs text-emerald-200 hover:bg-emerald-500/20"
                    >
                      <Printer className="h-3.5 w-3.5" />
                      Open Printable Report
                    </a>
                  </div>
                </div>
              )}

              {!advisoryBrief ? (
                <p className="text-xs text-slate-400">
                  Select a language and click <strong>Generate Brief</strong> to
                  produce a firewall-verified action memo. Without{" "}
                  <code className="rounded bg-slate-800 px-1 font-mono text-[11px]">
                    GEMINI_API_KEY
                  </code>
                  , GridPilot runs its deterministic offline template.
                </p>
              ) : (
                <div className="space-y-4">
                  {/* Firewall Verification Badge */}
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span
                      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-[11px] font-semibold ${
                        advisoryBrief.firewall_status.passed
                          ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                          : "border-rose-500/40 bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      {advisoryBrief.firewall_status.passed ? (
                        <ShieldCheck className="h-3.5 w-3.5" />
                      ) : (
                        <ShieldAlert className="h-3.5 w-3.5" />
                      )}
                      Firewall {advisoryBrief.firewall_status.passed ? "PASS" : "BLOCKED"}
                    </span>
                    <span className="rounded border border-grid-border bg-grid-bg px-2 py-0.5 font-mono text-[11px] text-slate-300">
                      {advisoryBrief.firewall_status.checked_count} tokens checked
                    </span>
                    <span className="rounded border border-grid-border bg-grid-bg px-2 py-0.5 font-mono text-[11px] text-slate-300">
                      {advisoryBrief.attempts_used} attempt(s)
                    </span>
                    <span className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 font-mono text-[11px] text-amber-200">
                      {advisoryBrief.provenance_mode}
                    </span>
                  </div>

                  {/* Headline & Summary */}
                  <div className="rounded-lg border border-grid-border bg-grid-bg/60 p-4">
                    <h3 className="text-sm font-semibold text-white">
                      {advisoryBrief.headline}
                    </h3>
                    <p className="mt-1 text-xs leading-relaxed text-slate-300">
                      {advisoryBrief.summary}
                    </p>
                  </div>

                  {/* Warnings */}
                  {advisoryBrief.warnings.length > 0 && (
                    <div className="space-y-1 rounded-lg border border-amber-500/40 bg-amber-950/50 p-3 text-xs text-amber-200">
                      {advisoryBrief.warnings.map((w, i) => (
                        <p key={i}>• {w}</p>
                      ))}
                    </div>
                  )}

                  {/* Prioritized Actions */}
                  <div className="grid gap-3 md:grid-cols-3">
                    {advisoryBrief.prioritized_actions.map((act, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-grid-border bg-grid-bg/60 p-3.5 text-xs"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <span className="font-semibold text-white">{act.title}</span>
                          <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase text-slate-300">
                            {act.effort}
                          </span>
                        </div>
                        <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">
                          {act.detail}
                        </p>
                        <div className="mt-2.5 flex items-center justify-between gap-2">
                          <span className="font-mono text-[11px] text-emerald-300">
                            {act.estimated_impact_label}
                          </span>
                          <ProvenanceBadge
                            tag="COMPUTED"
                            source={advisoryBrief.provenance_mode}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
