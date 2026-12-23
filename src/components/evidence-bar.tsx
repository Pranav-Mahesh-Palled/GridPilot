"use client";

import Link from "next/link";
import { Download, ExternalLink, ShieldCheck } from "lucide-react";
import { getReportExportUrl } from "@/lib/api";
import { formatShortHash } from "@/lib/format";
import { ProvenanceBadge } from "./provenance-badge";

interface EvidenceBarProps {
  packId: string;
  packHash: string;
  droppedPiiColumns?: string[];
}

export function EvidenceBar({ packId, packHash, droppedPiiColumns = [] }: EvidenceBarProps) {
  return (
    <section className="rounded-xl border border-brand-100 bg-brand-50/70 p-4">
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-brand-700" />
            <span className="text-sm font-semibold text-zinc-900">EvidencePack</span>
            <code className="rounded bg-white px-2 py-0.5 font-mono text-xs text-zinc-800 border border-brand-100">
              {packId}
            </code>
            <ProvenanceBadge tag="VERIFIED" source="SHA-256 canonical pack_hash" />
          </div>
          <p className="font-mono text-xs text-zinc-600">
            pack_hash: <span title={packHash}>{formatShortHash(packHash, 14, 10)}</span>
            {droppedPiiColumns.length > 0 && (
              <span className="ml-3 font-sans text-zinc-600">
                · Stripped PII cols:{" "}
                <strong className="font-medium">{droppedPiiColumns.join(", ")}</strong>
              </span>
            )}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={`/evidence/${encodeURIComponent(packId)}`}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-brand-100 bg-white px-3 text-xs font-semibold text-brand-700 hover:bg-brand-50"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Inspect
          </Link>
          <a
            href={getReportExportUrl(packId, "html", "en")}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand px-3 text-xs font-semibold text-white hover:bg-brand-700"
          >
            <Download className="h-3.5 w-3.5" />
            HTML
          </a>
          <a
            href={getReportExportUrl(packId, "md", "en")}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 text-xs font-semibold text-zinc-800 hover:border-zinc-300"
          >
            <Download className="h-3.5 w-3.5" />
            MD
          </a>
        </div>
      </div>
    </section>
  );
}
