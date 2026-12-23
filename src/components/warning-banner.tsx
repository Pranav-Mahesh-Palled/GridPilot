import { AlertTriangle, CheckCircle2, ExternalLink } from "lucide-react";

interface WarningBannerProps {
  isPlaceholderSample: boolean;
  policyStatus?: string | null;
  policyEffectiveUntil?: string | null;
  sourceUrl?: string | null;
  effectiveFrom?: string | null;
  effectiveTo?: string | null;
  packLabel?: string | null;
}

export function WarningBanner({
  isPlaceholderSample,
  policyStatus,
  policyEffectiveUntil,
  sourceUrl,
  effectiveFrom,
  effectiveTo,
  packLabel,
}: WarningBannerProps) {
  const showPolicy = Boolean(policyStatus || policyEffectiveUntil);

  return (
    <div className="space-y-2">
      {isPlaceholderSample ? (
        <div
          role="alert"
          className="rounded-xl border border-orange-200 bg-orange-50 px-4 py-3 text-xs text-orange-950"
        >
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="inline-flex items-center gap-1.5 font-semibold text-orange-800">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
              Notice
            </span>
            <span>
              Active tariff packs use{" "}
              <code className="rounded bg-orange-100 px-1 py-0.5 font-mono text-[11px] text-orange-900">
                isPlaceholderSample: true
              </code>{" "}
              synthetic test rates — never real DISCOM billing rates.
            </span>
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
      ) : (
        <div className="rounded-xl border border-teal-200 bg-teal-50 px-4 py-2.5 text-xs text-teal-950">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="inline-flex items-center gap-1.5 font-semibold text-teal-800">
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
              Verified Schedule{packLabel ? ` · ${packLabel}` : ""}
            </span>
            {effectiveFrom && (
              <span className="font-mono text-[11px] text-teal-800">
                {effectiveFrom} to {effectiveTo ?? "open"}
              </span>
            )}
            {sourceUrl && (
              <a
                href={sourceUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 font-medium text-teal-700 underline underline-offset-2 hover:text-teal-900"
              >
                Official source
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
            <span className="text-teal-900/80">
              Confirm variable FPPCA, true-up, and Gruha Jyothi credits against your physical bill.
            </span>
          </div>
          {showPolicy && (
            <div className="mt-1.5 flex items-center gap-1.5 text-[11px] text-orange-900">
              <AlertTriangle className="h-3 w-3 shrink-0 text-orange-700" />
              <span>
                PM Surya Ghar subsidy status:{" "}
                <strong className="font-semibold">{policyStatus ?? "tracked"}</strong>
                {policyEffectiveUntil ? ` (expires ${policyEffectiveUntil})` : ""}.
              </span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
