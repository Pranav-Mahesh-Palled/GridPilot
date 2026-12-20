"use client";

import { AlertTriangle } from "lucide-react";
import type { PolicyWarning } from "@/lib/types";

interface WarningBannerProps {
  isPlaceholderSample: boolean;
  policyWarning: PolicyWarning | null;
}

export function WarningBanner({
  isPlaceholderSample,
  policyWarning,
}: WarningBannerProps) {
  const showPolicyWarning =
    policyWarning &&
    (policyWarning.applicationStatus.includes("paused") ||
      Boolean(policyWarning.effectiveUntil));

  if (!isPlaceholderSample && !showPolicyWarning) return null;

  return (
    <div
      role="alert"
      className="sticky top-0 z-40 border-b border-amber-500/40 bg-amber-950/90 px-4 py-2 text-xs text-amber-100 backdrop-blur"
    >
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-1">
        <span className="inline-flex items-center gap-1.5 font-semibold text-amber-300">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          Notice
        </span>
        {isPlaceholderSample && (
          <span>
            Active rates use{" "}
            <code className="rounded bg-amber-900/70 px-1 py-0.5 font-mono text-[11px] text-amber-200">
              isPlaceholderSample: true
            </code>{" "}
            synthetic tariff packs — not real DISCOM billing rates.
          </span>
        )}
        {showPolicyWarning && policyWarning && (
          <span className="text-amber-200/90">
            Subsidy pack status:{" "}
            <strong className="font-semibold">{policyWarning.applicationStatus}</strong>{" "}
            (expires {policyWarning.effectiveUntil}). Compare unsubsidized vs.
            subsidized payback.
          </span>
        )}
      </div>
    </div>
  );
}
