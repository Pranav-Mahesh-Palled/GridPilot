"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatKwh, formatRupees } from "@/lib/format";
import type { BillResult, NextSlabInfo } from "@/lib/types";
import { ProvenanceBadge } from "./provenance-badge";

interface BillWaterfallPanelProps {
  bill: BillResult;
  nextSlab?: NextSlabInfo | null;
}

export function BillWaterfallPanel({ bill, nextSlab }: BillWaterfallPanelProps) {
  const chartData = [
    ...bill.slab_breakdown.map((s) => ({
      label: s.upper_kwh === null ? `${s.lower_kwh}+` : `${s.lower_kwh}-${s.upper_kwh}`,
      charge: Number(s.charge.toFixed(2)),
      fill: "#0f9d76",
    })),
    { label: "Fixed", charge: Number(bill.fixed_charge.toFixed(2)), fill: "#0b6e53" },
    { label: "FAC", charge: Number(bill.fuel_adjustment_charge.toFixed(2)), fill: "#f97316" },
    ...((bill.fppca_charge ?? 0) > 0
      ? [{ label: "FPPCA", charge: Number((bill.fppca_charge ?? 0).toFixed(2)), fill: "#fb923c" }]
      : []),
    ...((bill.true_up_charge ?? 0) > 0
      ? [{ label: "True-Up", charge: Number((bill.true_up_charge ?? 0).toFixed(2)), fill: "#ea580c" }]
      : []),
    { label: "Tax", charge: Number(bill.tax_amount.toFixed(2)), fill: "#52525b" },
  ];

  return (
    <section className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-base font-semibold text-zinc-900">Progressive Slab Waterfall</h3>
          <p className="text-xs text-zinc-500">
            Pack <code className="font-mono">{bill.pack_id}</code> (v{bill.pack_version}) ·{" "}
            {formatKwh(bill.billed_kwh)} billed at {bill.sanctioned_load_kw} kW sanctioned load ·
            PF threshold {(bill.power_factor_threshold ?? 0.9).toFixed(2)} lag
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <ProvenanceBadge
            tag={bill.is_placeholder_sample ? "COMPUTED" : "VERIFIED"}
            source={bill.is_placeholder_sample ? "slab_calculator.py" : `tariff:${bill.pack_id}`}
          />
          <span className="rounded-md bg-zinc-100 px-2 py-0.5 tabular-nums text-xs font-medium text-zinc-700">
            Eff: ₹{bill.effective_rate_per_kwh.toFixed(2)}/kWh
          </span>
          <span className="rounded-md bg-orange-50 px-2 py-0.5 tabular-nums text-xs font-medium text-orange-800">
            Marginal: ₹{bill.marginal_rate_per_kwh.toFixed(2)}/kWh
          </span>
        </div>
      </div>

      <div className="h-64 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" />
            <XAxis dataKey="label" tick={{ fontSize: 12, fill: "#52525b" }} />
            <YAxis tick={{ fontSize: 12, fill: "#52525b" }} />
            <Tooltip
              formatter={(value: number) => [formatRupees(value, 2), "Charge"]}
              contentStyle={{
                borderRadius: 10,
                border: "1px solid #e4e4e7",
                fontSize: 12,
              }}
            />
            <Bar dataKey="charge" radius={[6, 6, 0, 0]}>
              {chartData.map((entry) => (
                <Cell key={entry.label} fill={entry.fill} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-4 grid gap-3 border-t border-zinc-100 pt-4 text-xs sm:grid-cols-4">
        <div>
          <span className="text-zinc-500">Total Bill</span>
          <p className="mt-0.5 tabular-nums text-sm font-bold text-zinc-900">
            {formatRupees(bill.total_bill, 2)}
          </p>
        </div>
        <div>
          <span className="text-zinc-500">Energy / Fixed / Tax</span>
          <p className="mt-0.5 tabular-nums text-sm font-medium text-zinc-800">
            {formatRupees(bill.energy_charge)} / {formatRupees(bill.fixed_charge)} /{" "}
            {formatRupees(bill.tax_amount)}
          </p>
        </div>
        <div>
          <span className="text-zinc-500">FPPCA / True-Up</span>
          <p className="mt-0.5 tabular-nums text-sm font-medium text-zinc-800">
            {formatRupees(bill.fppca_charge ?? 0, 2)} / {formatRupees(bill.true_up_charge ?? 0, 2)}
          </p>
        </div>
        <div>
          <span className="text-zinc-500">Next Slab Headroom</span>
          <p className="mt-0.5 tabular-nums text-sm font-medium text-zinc-800">
            {nextSlab?.kwh_to_next_slab != null
              ? `${nextSlab.kwh_to_next_slab.toFixed(1)} kWh to ${nextSlab.current_slab_upper_kwh} kWh`
              : "Flat / top slab"}
          </p>
        </div>
      </div>

      {(bill.tariff_notes || bill.subsidy_program_note) && (
        <div className="mt-3 space-y-2 border-t border-zinc-100 pt-3 text-xs text-zinc-600">
          {bill.tariff_notes && (
            <p className="rounded-lg bg-zinc-50 px-3 py-2 leading-relaxed">{bill.tariff_notes}</p>
          )}
          {bill.subsidy_program_note && (
            <p className="rounded-lg border border-teal-200 bg-teal-50/70 px-3 py-2 leading-relaxed text-teal-900">
              {bill.subsidy_program_note}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
