import Link from "next/link";
import { ArrowLeft, Download, ShieldCheck } from "lucide-react";
import { ProvenanceBadge } from "@/components/provenance-badge";
import { WarningBanner } from "@/components/warning-banner";
import { formatShortHash } from "@/lib/format";
import { fetchEngineServer } from "@/lib/http";

export const dynamic = "force-dynamic";

interface EvidencePackDetail {
  pack_id: string;
  pack_hash: string;
  is_placeholder_sample?: boolean;
  payload?: Record<string, unknown>;
}

export default async function EvidencePackPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const pack = await fetchEngineServer<EvidencePackDetail>(
    `/api/v1/evidence-packs/${encodeURIComponent(id)}`
  );

  if (!pack) {
    return (
      <div className="space-y-4 rounded-2xl border border-zinc-200 bg-white p-8 text-center">
        <h1 className="text-lg font-semibold text-zinc-900">EvidencePack not found</h1>
        <p className="text-sm text-zinc-600">
          Could not load <code className="font-mono">{id}</code> from the FastAPI engine. Ensure
          the engine is running and click <strong>Load 7-Day Demo</strong> to seed a pack.
        </p>
        <Link
          href="/"
          className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-brand px-4 text-xs font-semibold text-white hover:bg-brand-700"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Overview
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <WarningBanner isPlaceholderSample={Boolean(pack.is_placeholder_sample ?? true)} />

      <section className="rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <ShieldCheck className="h-5 w-5 text-brand" />
              <h1 className="text-xl font-bold text-zinc-900">EvidencePack</h1>
              <code className="rounded bg-zinc-100 px-2 py-0.5 font-mono text-xs text-zinc-800">
                {pack.pack_id}
              </code>
              <ProvenanceBadge tag="VERIFIED" source="SHA-256 pack_hash" />
            </div>
            <p className="font-mono text-xs text-zinc-600">
              SHA-256: <span title={pack.pack_hash}>{formatShortHash(pack.pack_hash, 20, 14)}</span>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={`/api/evidence-packs/${encodeURIComponent(pack.pack_id)}/export?format=html&lang=en`}
              className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-brand px-3.5 text-xs font-semibold text-white hover:bg-brand-700"
            >
              <Download className="h-3.5 w-3.5" />
              Export HTML
            </a>
            <a
              href={`/api/evidence-packs/${encodeURIComponent(pack.pack_id)}/export?format=md&lang=en`}
              className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3.5 text-xs font-semibold text-zinc-800 hover:border-zinc-300"
            >
              <Download className="h-3.5 w-3.5" />
              Export Markdown
            </a>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wider text-zinc-500">
          Canonical Payload Snapshot
        </h2>
        <pre className="max-h-[540px] overflow-auto rounded-xl border border-zinc-200 bg-zinc-50 p-4 font-mono text-xs leading-relaxed text-zinc-800">
          {JSON.stringify(pack.payload ?? pack, null, 2)}
        </pre>
      </section>
    </div>
  );
}
