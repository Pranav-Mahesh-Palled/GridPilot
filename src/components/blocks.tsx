"use client";

import Link from "next/link";
import { ArrowRight, CheckCircle2, Database, Loader2, ShieldCheck } from "lucide-react";
import type { Block } from "@/lib/blocks";
import { formatKwh, formatRupees, formatShortHash } from "@/lib/format";
import { BillWaterfallPanel } from "./bill-waterfall-panel";
import { EvidenceBar } from "./evidence-bar";
import { ProvenanceBadge } from "./provenance-badge";
import { useGridPilot } from "./providers";
import { WarningBanner } from "./warning-banner";

export function BlockRenderer({ blocks }: { blocks: Block[] }) {
  const {
    demo,
    loadingDemo,
    demoError,
    runLoadDemo,
    activeTariffMeta,
    engineState,
    engineHealth,
  } = useGridPilot();

  return (
    <div className="space-y-6">
      {blocks.map((block) => {
        switch (block.type) {
          case "warning_notice":
            return (
              <WarningBanner
                key={block.id}
                isPlaceholderSample={activeTariffMeta.isPlaceholderSample}
                policyStatus={block.data.policyStatus}
                policyEffectiveUntil={block.data.policyEffectiveUntil}
                sourceUrl={activeTariffMeta.sourceUrl}
                effectiveFrom={activeTariffMeta.effectiveFrom}
                effectiveTo={activeTariffMeta.effectiveTo}
                packLabel={activeTariffMeta.name}
              />
            );

          case "hero_demo": {
            const isOnline = block.data.engineOnline || engineState === "online";
            const isWaking = !isOnline && (engineState === "waking" || engineState === "checking");
            const version = engineHealth?.engine_version ?? block.data.engineVersion;
            return (
              <section
                key={block.id}
                className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm"
              >
                <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
                  <div className="max-w-3xl space-y-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          isOnline
                            ? "bg-emerald-50 text-emerald-700"
                            : isWaking
                            ? "bg-teal-50 text-teal-700"
                            : "bg-orange-50 text-orange-800"
                        }`}
                      >
                        <span className="h-2 w-2 rounded-full bg-current" />
                        {isOnline
                          ? `Engine Online · v${version ?? "?"}`
                          : isWaking
                          ? "Waking Engine…"
                          : "Engine Offline"}
                      </span>
                      <ProvenanceBadge tag="VERIFIED" source="GET /api/v1/health" />
                    </div>
                    <h1 className="text-2xl font-bold tracking-tight text-zinc-900 sm:text-3xl">
                      {block.data.title}
                    </h1>
                    <p className="text-sm leading-relaxed text-zinc-600">{block.data.subtitle}</p>
                  </div>

                  <div className="flex shrink-0 flex-wrap items-center gap-2.5">
                    <button
                      type="button"
                      onClick={() => void runLoadDemo()}
                      disabled={loadingDemo}
                      className="inline-flex h-11 items-center gap-2 rounded-xl bg-brand px-5 text-sm font-semibold text-white transition hover:bg-brand-700 disabled:opacity-60"
                    >
                      {loadingDemo ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Database className="h-4 w-4" />
                      )}
                      {demo ? "Reload 7-Day Demo" : "Load 7-Day Demo"}
                    </button>
                    <Link
                      href="/meter"
                      className="inline-flex h-11 items-center gap-1.5 rounded-xl border border-zinc-200 bg-zinc-50 px-4 text-sm font-medium text-zinc-800 transition hover:border-brand hover:bg-white"
                    >
                      Upload CSV
                      <ArrowRight className="h-4 w-4" />
                    </Link>
                  </div>
                </div>
                {demoError && (
                  <p className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                    Failed to load demo: {demoError}
                  </p>
                )}
              </section>
            );
          }

          case "kpi_strip": {
            const liveItems = demo
              ? [
                  {
                    id: "live-bill",
                    label: "Projected Monthly Bill",
                    value: formatRupees(demo.bill.total_bill),
                    subtitle: `${formatKwh(demo.projected_monthly_kwh, 0)} projected`,
                    tag: "COMPUTED" as const,
                    source: "slab_calculator.py",
                  },
                  {
                    id: "live-anomalies",
                    label: "Anomalies Flagged",
                    value: String(demo.anomalies.findings.length),
                    subtitle: `${demo.row_count} IS 15959 intervals`,
                    tag: "COMPUTED" as const,
                    source: "anomaly_detector.py",
                  },
                  {
                    id: "live-savings",
                    label: "ToD Shift Savings",
                    value: formatRupees(demo.tod_optimization.estimated_savings),
                    subtitle: `${demo.demo_loads.length} deferrable loads`,
                    tag: "ESTIMATE" as const,
                    source: "tod_optimizer.py",
                  },
                  {
                    id: "live-solar",
                    label: "Base Payback (Unsub / Sub)",
                    value: `${demo.solar_roi.unsubsidized.base.simple_payback_years?.toFixed(1) ?? "N/A"} / ${demo.solar_roi.subsidized.base.simple_payback_years?.toFixed(1) ?? "N/A"} yrs`,
                    subtitle: `${demo.solar_roi.system_size_kw} kW rooftop system`,
                    tag: "ESTIMATE" as const,
                    source: "solar_roi.py",
                  },
                ]
              : block.data.items;

            return (
              <section key={block.id} className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-500">
                    {demo ? "Live 7-Day Demo Snapshot" : block.data.title}
                  </h2>
                  {demo && (
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Seeded in SQLite
                    </span>
                  )}
                </div>
                <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  {liveItems.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-xl border border-zinc-200 bg-white p-4 shadow-sm"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-medium text-zinc-500">{item.label}</span>
                        <ProvenanceBadge tag={item.tag} source={item.source} />
                      </div>
                      <p className="mt-2 tabular-nums text-2xl font-bold text-zinc-900">
                        {item.value}
                      </p>
                      {item.subtitle && (
                        <p className="mt-1 text-xs text-zinc-500">{item.subtitle}</p>
                      )}
                    </div>
                  ))}
                </div>
                {demo && <BillWaterfallPanel bill={demo.bill} nextSlab={demo.next_slab} />}
              </section>
            );
          }

          case "module_cards":
            return (
              <section key={block.id} className="space-y-3">
                <h2 className="text-sm font-semibold uppercase tracking-wider text-zinc-500">
                  {block.data.title}
                </h2>
                <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                  {block.data.items.map((card) => {
                    const badgeClass =
                      card.accent === "accent"
                        ? "bg-orange-50 text-orange-800 border-orange-200"
                        : card.accent === "brand"
                        ? "bg-brand-50 text-brand-700 border-brand-100"
                        : "bg-zinc-100 text-zinc-700 border-zinc-200";
                    return (
                      <Link
                        key={card.title}
                        href={card.href}
                        className="group flex flex-col justify-between rounded-xl border border-zinc-200 bg-white p-5 shadow-sm transition hover:border-brand hover:shadow"
                      >
                        <div>
                          <span
                            className={`inline-block rounded-md border px-2 py-0.5 text-[11px] font-semibold ${badgeClass}`}
                          >
                            {card.badge}
                          </span>
                          <h3 className="mt-3 text-base font-semibold text-zinc-900 group-hover:text-brand-700">
                            {card.title}
                          </h3>
                          <p className="mt-1.5 text-sm leading-relaxed text-zinc-600">
                            {card.description}
                          </p>
                        </div>
                        <span className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-brand">
                          Open workspace
                          <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-0.5" />
                        </span>
                      </Link>
                    );
                  })}
                </div>
              </section>
            );

          case "evidence_summary": {
            const packId = demo?.pack_id ?? block.data.packId;
            const packHash = demo?.pack_hash ?? block.data.packHash;
            if (packId && packHash) {
              return (
                <EvidenceBar
                  key={block.id}
                  packId={packId}
                  packHash={packHash}
                  droppedPiiColumns={demo?.dropped_pii_columns ?? []}
                />
              );
            }
            return (
              <section
                key={block.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed border-zinc-300 bg-white px-5 py-4"
              >
                <div className="flex items-center gap-2.5 text-sm text-zinc-600">
                  <ShieldCheck className="h-5 w-5 text-brand" />
                  <span>
                    No EvidencePack loaded yet ({block.data.packCount} in SQLite). Click{" "}
                    <strong>Load 7-Day Demo</strong> to generate a SHA-256 verifiable pack.
                  </span>
                </div>
                <span className="font-mono text-xs text-zinc-400">
                  {formatShortHash(packHash ?? "")}
                </span>
              </section>
            );
          }

          default:
            return null;
        }
      })}
    </div>
  );
}
