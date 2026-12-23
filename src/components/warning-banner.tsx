import { AlertTriangle } from "lucide-react";

interface WarningBannerProps {
  isPlaceholderSample: boolean;
  policyStatus?: string | null;
  policyEffectiveUntil?: string | null;
}

export function WarningBanner({
  isPlaceholderSample,
  policyStatus,
  policyEffectiveUntil,
}: WarningBannerProps) {
  const showPolicy = Boolean(policyStatus || policyEffectiveUntil);
  if (!isPlaceholderSample && !showPolicy) return null;

  return (
    <div
      role="alert"
      className="rounded-xl border border-orange-200 bg-orange-50 px-4 py-3 text-xs text-orange-950"
    >
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <span className="inline-flex items-center gap-1.5 font-semibold text-orange-800">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          Notice
        </span>
        {isPlaceholderSample && (
          <span>
            Active tariff packs use{" "}
            <code className="rounded bg-orange-100 px-1 py-0.5 font-mono text-[11px] text-orange-900">
              isPlaceholderSample: true
            </code>{" "}
            synthetic test rates — never real DISCOM billing rates.
          </span>
        )}
        {showPolicy && (
          <span className="text-orange-900/90">
            Subsidy status:{" "}
            <strong className="font-semibold">{policyStatus ?? "tracked"}</strong>
            {policyEffectiveUntil ? ` (expires ${policyEffectiveUntil})` : ""}. Always compare
            unsubsidized vs. subsidized payback.
          </span>
        )}
      </div>
    </div>
  );
}
