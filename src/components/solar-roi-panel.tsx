"use client";

import { useState } from "react";
import { Loader2, Sun } from "lucide-react";
import { simulateSolar } from "@/lib/api";
import { DEFAULT_TOD_PACK_ID } from "@/lib/config";
import { formatPayback, formatRupees } from "@/lib/format";
import type { SolarRoiResult } from "@/lib/types";
import { ProvenanceBadge } from "./provenance-badge";
import { useGridPilot } from "./providers";
import { WarningBanner } from "./warning-banner";

export function SolarRoiPanel() {
  const { demo } = useGridPilot();
  const [systemKw, setSystemKw] = useState(3);
  const [batteryKwh, setBatteryKwh] = useState(0);
  const [tariffRate, setTariffRate] = useState(8.5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [localResult, setLocalResult] = useState<SolarRoiResult | null>(null);

  const result = localResult ?? demo?.solar_roi ?? null;

  async function runSimulation() {
    setBusy(true);
    setError(null);
    try {
      const res = await simulateSolar({
        roof_area_sqm: Math.max(25, systemKw * 10),
        system_size_kw: systemKw,
        unit_capex_per_kw: 58000,
        tariff_rate_per_kwh: tariffRate,
        tariff_inflation_rate: 0.04,
        self_consumption_ratio: 0.65,
        battery_kwh: batteryKwh,
        tod_pack_id: demo?.tod_pack_id ?? DEFAULT_TOD_PACK_ID,
      });
      setLocalResult(res.solar_roi);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <WarningBanner
        isPlaceholderSample={true}
        policyStatus={result?.policy_application_status ?? "reopening_scheduled_per_mnre_om"}
        policyEffectiveUntil={result?.policy_effective_until ?? "2027-03-31"}
      />

      <section className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-zinc-900">Rooftop Solar + Battery ROI</h2>
              <ProvenanceBadge tag="ESTIMATE" source="solar_roi.py" />
            </div>
            <p className="mt-1 text-xs text-zinc-600">
              Side-by-side unsubsidized vs. subsidized bands (conservative / base / optimistic).
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <label className="flex items-center gap-1.5 text-xs text-zinc-600">
              Solar kW
              <input
                type="number"
                min="1"
                max="20"
                step="0.5"
                value={systemKw}
                onChange={(e) => setSystemKw(Number(e.target.value) || 3)}
                className="h-10 w-20 rounded-lg border border-zinc-200 bg-zinc-50 px-2 tabular-nums text-sm text-zinc-900"
              />
            </label>
            <label className="flex items-center gap-1.5 text-xs text-zinc-600">
              Battery kWh
              <input
                type="number"
                min="0"
                max="30"
                step="1"
                value={batteryKwh}
                onChange={(e) => setBatteryKwh(Number(e.target.value) || 0)}
                className="h-10 w-20 rounded-lg border border-zinc-200 bg-zinc-50 px-2 tabular-nums text-sm text-zinc-900"
              />
            </label>
            <label className="flex items-center gap-1.5 text-xs text-zinc-600">
              ₹/kWh
              <input
                type="number"
                min="1"
                step="0.5"
                value={tariffRate}
                onChange={(e) => setTariffRate(Number(e.target.value) || 8.5)}
                className="h-10 w-20 rounded-lg border border-zinc-200 bg-zinc-50 px-2 tabular-nums text-sm text-zinc-900"
              />
            </label>
            <button
              type="button"
              onClick={() => void runSimulation()}
              disabled={busy}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-brand px-4 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sun className="h-4 w-4" />}
              Simulate ROI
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
        <div className="grid gap-4 lg:grid-cols-2">
          {(["unsubsidized", "subsidized"] as const).map((mode) => (
            <section
              key={mode}
              className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm"
            >
              <div className="mb-4 flex items-center justify-between">
                <h3 className="text-base font-semibold capitalize text-zinc-900">
                  {mode} ({result.system_size_kw} kW)
                </h3>
                <ProvenanceBadge
                  tag={mode === "subsidized" ? "ESTIMATE" : "COMPUTED"}
                  source="solar_roi.py"
                />
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-zinc-200 text-zinc-500">
                      <th className="py-2 pr-3 font-medium">Band</th>
                      <th className="py-2 pr-3 font-medium">Net Capex</th>
                      <th className="py-2 pr-3 font-medium">Subsidy</th>
                      <th className="py-2 pr-3 font-medium">Payback</th>
                      <th className="py-2 font-medium">10Y Savings</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-zinc-100 tabular-nums">
                    {(["conservative", "base", "optimistic"] as const).map((band) => {
                      const s = result[mode][band];
                      return (
                        <tr key={band}>
                          <td className="py-2.5 pr-3 font-semibold capitalize text-zinc-800">{band}</td>
                          <td className="py-2.5 pr-3">{formatRupees(s.net_capex)}</td>
                          <td className="py-2.5 pr-3 text-emerald-700">{formatRupees(s.subsidy_amount)}</td>
                          <td className="py-2.5 pr-3 font-semibold text-zinc-900">
                            {formatPayback(s.simple_payback_years)}
                          </td>
                          <td className="py-2.5 font-semibold text-brand-700">
                            {formatRupees(s.net_savings_10y)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
          ))}
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center text-sm text-zinc-500">
          Click <strong>Simulate ROI</strong> above or <strong>Load 7-Day Demo</strong> in the header to compare unsubsidized vs. subsidized payback bands.
        </div>
      )}
    </div>
  );
}
