import type { Layout } from "./blocks";
import { fetchEngineServer } from "./http";
import type { EngineHealth, EvidencePackSummary } from "./types";

export async function homeLayout(): Promise<Layout> {
  const [health, packsRes] = await Promise.all([
    fetchEngineServer<EngineHealth>("/api/v1/health"),
    fetchEngineServer<{ count: number; evidence_packs: EvidencePackSummary[] }>("/api/v1/evidence-packs"),
  ]);

  const latestPack = packsRes?.evidence_packs?.[0] ?? null;

  return {
    page: "home",
    blocks: [
      {
        type: "warning_notice",
        id: "notice-sample-tariff",
        data: {
          isPlaceholderSample: true,
          policyStatus: "reopening_scheduled_per_mnre_om",
          policyEffectiveUntil: "2027-03-31",
        },
      },
      {
        type: "hero_demo",
        id: "hero-overview",
        data: {
          title: "Deterministic energy analytics with radical provenance.",
          subtitle:
            "Inspect slab bills, strip PII from IS 15959 smart-meter CSVs, shift deferrable loads to off-peak ToD windows, compare unsubsidized vs. subsidized rooftop solar ROI, and verify every multilingual advisory number against a SHA-256 EvidencePack.",
          engineOnline: Boolean(health),
          engineVersion: health?.engine_version ?? null,
          tariffCount: health?.tariff_count ?? 0,
        },
      },
      {
        type: "kpi_strip",
        id: "kpi-engine-status",
        data: {
          title: "System & Provenance Posture",
          items: [
            {
              id: "kpi-engine",
              label: "FastAPI Engine",
              value: health ? `Online · v${health.engine_version}` : "Offline",
              subtitle: health ? `SQLite ${health.db_journal_mode.toUpperCase()}` : "Start uvicorn on :8000",
              tag: health ? "VERIFIED" : "ESTIMATE",
              source: "GET /api/v1/health",
            },
            {
              id: "kpi-tariffs",
              label: "Tariff Packs Loaded",
              value: String(health?.tariff_count ?? 0),
              subtitle: "isPlaceholderSample: true",
              tag: "VERIFIED",
              source: "data/tariffs/*.json",
            },
            {
              id: "kpi-packs",
              label: "EvidencePacks",
              value: String(packsRes?.count ?? 0),
              subtitle: latestPack ? `Latest: ${latestPack.pack_id}` : "Click Load 7-Day Demo",
              tag: "COMPUTED",
              source: "SQLite evidence_packs",
            },
            {
              id: "kpi-locales",
              label: "Firewall Locales",
              value: "4 (EN/HI/KN/MR)",
              subtitle: "Unicode digit normalization",
              tag: "VERIFIED",
              source: "evidence_pack.py",
            },
          ],
        },
      },
      {
        type: "module_cards",
        id: "modules-grid",
        data: {
          title: "Core Workspaces",
          items: [
            {
              href: "/meter",
              title: "IS 15959 Meter & Anomalies",
              description:
                "Upload 15-minute smart-meter CSVs with in-memory PII column stripping, hourly profiles, and rupee-impact anomaly bands.",
              badge: "CSV + PII Strip",
              accent: "brand",
            },
            {
              href: "/optimizer",
              title: "ToD Load Scheduler",
              description:
                "Optimize deferrable loads (EV, geyser, pump) across Time-of-Day windows with deterministic baseline vs. optimized cost deltas.",
              badge: "Deterministic",
              accent: "brand",
            },
            {
              href: "/solar",
              title: "Solar + Battery ROI",
              description:
                "Compare unsubsidized vs. subsidized payback across conservative, base, and optimistic bands with subsidy expiry tracking.",
              badge: "Dual Bands",
              accent: "accent",
            },
            {
              href: "/advisory",
              title: "Multilingual Advisory Briefs",
              description:
                "Generate EN / HI / KN / MR action briefs verified by the Unicode numeric firewall (OFFLINE_TEMPLATE or GEMINI_GROUNDED).",
              badge: "Firewall Checked",
              accent: "accent",
            },
            {
              href: latestPack ? `/evidence/${encodeURIComponent(latestPack.pack_id)}` : "/advisory",
              title: "EvidencePack & Export",
              description:
                "Inspect canonical JSON snapshots, SHA-256 pack_hash integrity, and stream downloadable HTML or Markdown reports.",
              badge: "SHA-256",
              accent: "slate",
            },
          ],
        },
      },
      {
        type: "evidence_summary",
        id: "evidence-latest",
        data: {
          packId: latestPack?.pack_id ?? null,
          packHash: latestPack?.pack_hash ?? null,
          packCount: packsRes?.count ?? 0,
        },
      },
    ],
  };
}
