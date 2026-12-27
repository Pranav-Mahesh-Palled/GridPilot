"use client";

import { useState } from "react";
import { Download, Loader2, ShieldCheck, Sparkles } from "lucide-react";
import { generateAdvisoryBrief, getReportExportUrl } from "@/lib/api";
import { SUPPORTED_LOCALES } from "@/lib/config";
import { isNotFoundError } from "@/lib/demo-client";
import type { AdvisoryBrief, SupportedLocale } from "@/lib/types";
import { ProvenanceBadge } from "./provenance-badge";
import { useGridPilot } from "./providers";

export function AdvisoryPanel() {
  const { demo, runLoadDemo, clearDemo } = useGridPilot();
  const [language, setLanguage] = useState<SupportedLocale>("en");
  const [forceOffline, setForceOffline] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [brief, setBrief] = useState<AdvisoryBrief | null>(null);

  async function onGenerate() {
    setBusy(true);
    setError(null);
    try {
      let packId = demo?.pack_id;
      if (!packId) {
        const seeded = await runLoadDemo();
        packId = seeded?.pack_id;
      }
      if (!packId) throw new Error("Unable to load an EvidencePack. Ensure FastAPI engine is running.");
      let data: AdvisoryBrief;
      try {
        data = await generateAdvisoryBrief({
          pack_id: packId,
          language,
          force_offline: forceOffline,
        });
      } catch (innerErr) {
        if (isNotFoundError(innerErr)) {
          // Recover cleanly if Render Free reset /tmp/gridpilot.db and invalidated the old pack_id
          clearDemo();
          const reseeded = await runLoadDemo();
          if (!reseeded?.pack_id) throw innerErr;
          data = await generateAdvisoryBrief({
            pack_id: reseeded.pack_id,
            language,
            force_offline: forceOffline,
          });
        } else {
          throw innerErr;
        }
      }
      setBrief(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-lg font-semibold text-zinc-900">
                Multilingual Advisory Briefs
              </h2>
              <ProvenanceBadge tag="VERIFIED" source="Unicode numeric firewall" />
            </div>
            <p className="mt-1 text-xs text-zinc-600">
              Every number in EN / HI / KN / MR briefs is normalized and verified against the active
              EvidencePack SHA-256 snapshot.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value as SupportedLocale)}
              className="h-10 rounded-lg border border-zinc-200 bg-zinc-50 px-3 text-xs font-medium text-zinc-800"
              aria-label="Advisory language"
            >
              {SUPPORTED_LOCALES.map((loc) => (
                <option key={loc.code} value={loc.code}>
                  {loc.label}
                </option>
              ))}
            </select>
            <label className="flex items-center gap-1.5 text-xs text-zinc-600">
              <input
                type="checkbox"
                checked={forceOffline}
                onChange={(e) => setForceOffline(e.target.checked)}
                className="rounded border-zinc-300 text-brand"
              />
              Offline template
            </label>
            <button
              type="button"
              onClick={() => void onGenerate()}
              disabled={busy}
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-brand px-4 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
            >
              {busy ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4" />
              )}
              Generate Brief
            </button>
          </div>
        </div>
        {error && (
          <p className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </p>
        )}
      </section>

      {brief ? (
        <article className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-3 border-b border-zinc-100 pb-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Firewall {brief.firewall_status.passed ? "PASS" : "FAIL"} (
                  {brief.firewall_status.checked_count} numbers checked)
                </span>
                <span className="rounded-md bg-zinc-100 px-2 py-0.5 font-mono text-[11px] text-zinc-700">
                  {brief.provenance_mode}
                </span>
              </div>
              <h3 className="mt-2 text-xl font-bold text-zinc-900">{brief.headline}</h3>
            </div>
            <div className="flex items-center gap-2">
              <a
                href={getReportExportUrl(brief.pack_id, "html", brief.language)}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand px-3 text-xs font-semibold text-white hover:bg-brand-700"
              >
                <Download className="h-3.5 w-3.5" />
                HTML ({brief.language.toUpperCase()})
              </a>
              <a
                href={getReportExportUrl(brief.pack_id, "md", brief.language)}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 text-xs font-semibold text-zinc-800 hover:border-zinc-300"
              >
                <Download className="h-3.5 w-3.5" />
                MD
              </a>
            </div>
          </div>

          <p className="text-sm leading-relaxed text-zinc-700">{brief.summary}</p>

          <div className="space-y-2.5">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
              Prioritized Actions
            </h4>
            <div className="grid gap-3 md:grid-cols-2">
              {brief.prioritized_actions.map((action) => (
                <div
                  key={action.title}
                  className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-4"
                >
                  <div className="flex items-center justify-between gap-2">
                    <h5 className="text-sm font-semibold text-zinc-900">{action.title}</h5>
                    <span className="rounded bg-white px-2 py-0.5 text-[10px] font-semibold uppercase text-zinc-600 border border-zinc-200">
                      {action.effort} effort
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-zinc-600">{action.detail}</p>
                  <p className="mt-2 tabular-nums text-xs font-semibold text-brand-700">
                    {action.estimated_impact_label}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </article>
      ) : (
        <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-10 text-center text-sm text-zinc-500">
          Choose a locale (EN / HI / KN / MR) and click <strong>Generate Brief</strong> to run the Unicode numeric firewall against an EvidencePack.
        </div>
      )}
    </div>
  );
}
