"use client";

import type { ProvenanceTag } from "@/lib/types";

const TAG_STYLES: Record<ProvenanceTag, string> = {
  VERIFIED:
    "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  COMPUTED:
    "bg-cyan-500/15 text-cyan-300 border-cyan-500/40",
  ESTIMATE:
    "bg-amber-500/15 text-amber-300 border-amber-500/40",
  USER_INPUT:
    "bg-slate-500/20 text-slate-300 border-slate-500/40",
};

interface ProvenanceBadgeProps {
  tag: ProvenanceTag;
  source: string;
}

export function ProvenanceBadge({ tag, source }: ProvenanceBadgeProps) {
  return (
    <span
      title={`Provenance: ${tag} — Source: ${source}`}
      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider ${TAG_STYLES[tag]}`}
    >
      <span className="h-1.5 w-1.5 rounded-full bg-current opacity-80" />
      {tag.replace("_", " ")}
    </span>
  );
}
