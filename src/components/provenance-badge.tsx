import type { ProvenanceTag } from "@/lib/types";
import { provenanceLabel } from "@/lib/format";

const TAG_STYLES: Record<ProvenanceTag, string> = {
  VERIFIED: "border-emerald-200 bg-emerald-50 text-emerald-800",
  COMPUTED: "border-teal-200 bg-teal-50 text-teal-800",
  ESTIMATE: "border-orange-200 bg-orange-50 text-orange-800",
  USER_INPUT: "border-zinc-300 bg-zinc-100 text-zinc-700",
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
      {provenanceLabel(tag)}
    </span>
  );
}
