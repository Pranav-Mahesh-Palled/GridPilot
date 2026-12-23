"use client";

import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Loader2, Play } from "lucide-react";
import { optimizeSchedule } from "@/lib/api";
import { DEFAULT_TOD_PACK_ID } from "@/lib/config";
import { formatKwh, formatRupees } from "@/lib/format";
import type { FlexibleLoad, TodOptimizationResult } from "@/lib/types";
import { ProvenanceBadge } from "./provenance-badge";
import { useGridPilot } from "./providers";

const DEFAULT_LOADS: FlexibleLoad[] = [
  {
    load_id: "ev-charger",
    name: "EV Home Charger",
    energy_kwh: 12,
    max_power_kw: 3.3,
    allowed_hours: [0, 1, 2, 3, 4, 5, 18, 19, 20, 21, 22, 23],
    baseline_hours: [18, 19, 20, 21],
  },
  {
    load_id: "water-heater",
    name: "Water Heater",
    energy_kwh: 4,
    max_power_kw: 2.0,
    allowed_hours: [4, 5, 6, 7, 8, 9, 10],
    baseline_hours: [7, 8],
  },
];

export function TodSchedulerPanel() {
  const { demo } = useGridPilot();
  const [baseRate, setBaseRate] = useState(8.5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [localResult, setLocalResult] = useState<TodOptimizationResult | null>(null);

  const result = localResult ?? demo?.tod_optimization ?? null;
  const loads = demo?.demo_loads?.length ? demo.demo_loads : DEFAULT_LOADS;

  async function runOptimization() {
    setBusy(true);
    setError(null);
    try {
      const res = await optimizeSchedule({
        pack_id: demo?.tod_pack_id ?? DEFAULT_TOD_PACK_ID,
        loads,
        base_rate_per_kwh: baseRate,
      });
      setLocalResult(res.optimization);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  const chartData = result
    ? result.baseline_hourly_kwh.map((b, h) => ({
        hour: `${String(h).padStart(2, "0")}:00`,
        Baseline: Number(b.toFixed(2)),
        Optimized: Number((result.optimized_hourly_kwh[h] ?? 0).toFixed(2)),
      }))
    : [];

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-zinc-900">ToD Load Shift Optimizer</h2>
              <ProvenanceBadge tag="COMPUTED" source="tod_optimizer.py" />
            </div>
            <p className="mt-1 text-xs text-zinc-600">
              Shifts {loads.length} deferrable loads to lowest-multiplier Time-of-Day hours.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <label className="flex items-center gap-2 text-xs text-zinc-600">
              Base ₹/kWh
              <input
                type="number"
                step="0.5"
                min="1"
                value={baseRate}
                onChange={(e) => setBaseRate(Number(e.target.value) || 8.5)}
                className="h-10 w-24 rounded-lg border border-zinc-200 bg-zinc-50 px-2.5 tabular-nums text-sm text-zinc-900"
              />
            </label>
            <button
              type="button"
              onClick={() => void runOptimization()}
              disabled={busy}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-brand px-4 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              Run Optimizer
            </button>
          </div>
        </div>
        {error && (
          <p className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </p>
        )}
      </section>

      {result ? (
        <>
          <div className="grid gap-4 sm:grid-cols-4">
            {[
              { label: "Total Shiftable Energy", val: formatKwh(result.total_energy_kwh), tag: "USER_INPUT" as const },
              { label: "Baseline Cost", val: formatRupees(result.baseline_cost, 2), tag: "COMPUTED" as const },
              { label: "Optimized Cost", val: formatRupees(result.optimized_cost, 2), tag: "COMPUTED" as const },
              { label: "Estimated Savings", val: formatRupees(result.estimated_savings, 2), tag: "ESTIMATE" as const },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-zinc-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs text-zinc-500">{item.label}</span>
                  <ProvenanceBadge tag={item.tag} source="tod_optimizer.py" />
                </div>
                <p className="mt-2 tabular-nums text-xl font-bold text-zinc-900">{item.val}</p>
              </div>
            ))}
          </div>

          <section className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-base font-semibold text-zinc-900">Baseline vs. Optimized Schedule (24h)</h3>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" />
                  <XAxis dataKey="hour" tick={{ fontSize: 10, fill: "#52525b" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#52525b" }} />
                  <Tooltip contentStyle={{ borderRadius: 10, border: "1px solid #e4e4e7", fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="Baseline" fill="#a1a1aa" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Optimized" fill="#0f9d76" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
        </>
      ) : (
        <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center text-sm text-zinc-500">
          Click <strong>Run Optimizer</strong> above or <strong>Load 7-Day Demo</strong> in the header to view baseline vs. optimized hourly allocations.
        </div>
      )}
    </div>
  );
}
