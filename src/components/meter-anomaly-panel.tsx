"use client";

import { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, FileUp, Loader2, ShieldCheck } from "lucide-react";
import { analyzeMeterCsv } from "@/lib/api";
import { formatKwh, formatRupees } from "@/lib/format";
import type { AnomalyResult, HourlyProfilePoint } from "@/lib/types";
import { ProvenanceBadge } from "./provenance-badge";
import { useGridPilot } from "./providers";

export function MeterAnomalyPanel() {
  const { demo, activeTariffId, activeTariffMeta } = useGridPilot();
  const [convention, setConvention] = useState<"interval_end" | "interval_start">("interval_end");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{
    row_count: number;
    interval_minutes: number;
    total_kwh: number;
    dropped_pii_columns: string[];
    hourly_profile: HourlyProfilePoint[];
    anomalies: AnomalyResult;
  } | null>(null);

  const profile = result?.hourly_profile ?? demo?.hourly_profile ?? [];
  const anomalies = result?.anomalies ?? demo?.anomalies ?? null;
  const dropped = result?.dropped_pii_columns ?? demo?.dropped_pii_columns ?? [];
  const totalKwh = result?.total_kwh ?? demo?.sample_total_kwh_7d ?? null;

  async function onUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      const data = await analyzeMeterCsv(file, convention, activeTariffId, activeTariffId);
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-zinc-900">IS 15959 Smart-Meter CSV</h2>
              <ProvenanceBadge tag="USER_INPUT" source="meter_ingestion.py" />
            </div>
            <p className="mt-1 text-xs text-zinc-600">
              PII columns (name, consumer_no, account_id, meter_serial, address, phone, email) are
              stripped in memory before storage.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={convention}
              onChange={(e) =>
                setConvention(e.target.value === "interval_start" ? "interval_start" : "interval_end")
              }
              className="h-10 rounded-lg border border-zinc-200 bg-zinc-50 px-3 text-xs font-medium text-zinc-800"
              aria-label="Timestamp convention"
            >
              <option value="interval_end">Interval End (IS 15959 default)</option>
              <option value="interval_start">Interval Start</option>
            </select>
            <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg bg-brand px-4 text-xs font-semibold text-white hover:bg-brand-700">
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
              <span>{busy ? "Analyzing..." : "Upload CSV"}</span>
              <input type="file" accept=".csv,text/csv" className="hidden" onChange={onUpload} />
            </label>
          </div>
        </div>
        {error && (
          <p className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </p>
        )}
        <div className="mt-4 flex flex-wrap items-center gap-3 text-xs text-zinc-600">
          <span className="inline-flex items-center gap-1.5 rounded-md bg-emerald-50 px-2.5 py-1 font-medium text-emerald-800">
            <ShieldCheck className="h-3.5 w-3.5" />
            Dropped PII cols: {dropped.length ? dropped.join(", ") : "none detected"}
          </span>
          <span className="rounded-md bg-teal-50 px-2.5 py-1 tabular-nums font-medium text-teal-800">
            Active PF threshold: {activeTariffMeta.pfThreshold.toFixed(2)} lag ({activeTariffMeta.id})
          </span>
          {totalKwh !== null && (
            <span className="rounded-md bg-zinc-100 px-2.5 py-1 tabular-nums font-medium text-zinc-800">
              Total ingested: {formatKwh(totalKwh, 2)}
            </span>
          )}
        </div>
      </section>

      {profile.length > 0 ? (
        <section className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between gap-2">
            <h3 className="text-base font-semibold text-zinc-900">Average Hourly Load Profile</h3>
            <ProvenanceBadge tag="COMPUTED" source="meter_ingestion.py" />
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={profile} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#52525b" }} />
                <YAxis tick={{ fontSize: 11, fill: "#52525b" }} />
                <Tooltip
                  formatter={(v: number) => [`${v.toFixed(3)} kWh/hr`, "Avg Load"]}
                  contentStyle={{ borderRadius: 10, border: "1px solid #e4e4e7", fontSize: 12 }}
                />
                <Area
                  type="monotone"
                  dataKey="avg_kwh_per_hour"
                  stroke="#0f9d76"
                  fill="#d1fae9"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>
      ) : (
        <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center text-sm text-zinc-500">
          Upload an IS 15959 CSV above or click <strong>Load 7-Day Demo</strong> in the header to inspect hourly profiles and anomaly findings.
        </div>
      )}

      {anomalies && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-semibold text-zinc-900">
              Detected Anomalies ({anomalies.findings.length})
            </h3>
            <ProvenanceBadge tag="ESTIMATE" source="anomaly_detector.py" />
          </div>
          {anomalies.findings.length === 0 ? (
            <div className="rounded-xl border border-zinc-200 bg-white p-5 text-sm text-zinc-600">
              No anomalies flagged for this dataset.
            </div>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {anomalies.findings.map((f) => (
                <article
                  key={f.finding_id}
                  className="rounded-xl border border-zinc-200 bg-white p-4 shadow-sm"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <AlertTriangle
                        className={`h-4 w-4 shrink-0 ${
                          f.severity === "high"
                            ? "text-red-600"
                            : f.severity === "medium"
                            ? "text-orange-600"
                            : "text-zinc-500"
                        }`}
                      />
                      <h4 className="text-sm font-semibold text-zinc-900">{f.title}</h4>
                    </div>
                    <ProvenanceBadge tag={f.estimated_monthly_rupee_impact.tag} source={f.formula_id} />
                  </div>
                  <p className="mt-2 text-xs leading-relaxed text-zinc-600">{f.explanation}</p>
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-zinc-100 pt-2.5 text-xs">
                    <span className="tabular-nums text-zinc-600">
                      {f.observed_value.toFixed(2)} vs {f.baseline_value.toFixed(2)} {f.unit}
                    </span>
                    <span className="tabular-nums font-semibold text-orange-800">
                      {formatRupees(f.estimated_monthly_rupee_impact.low)} –{" "}
                      {formatRupees(f.estimated_monthly_rupee_impact.high)}/mo
                    </span>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
