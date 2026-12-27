"use client";

import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { loadDemoSeed } from "@/lib/api";
import { DEFAULT_TARIFF_PACK_ID } from "@/lib/config";
import { isTransientDemoError, isTransientStatus, sanitizeErrorMessage } from "@/lib/demo-client";
import type { DemoLoadPayload, EngineHealth } from "@/lib/types";
import { Sheet } from "./sheet";

export type EngineWakeState = "checking" | "online" | "waking" | "offline";

export interface TariffOptionMeta {
  id: string;
  name: string;
  detail: string;
  isPlaceholderSample: boolean;
  pfThreshold: number;
  effectiveFrom?: string;
  effectiveTo?: string;
  sourceUrl?: string;
}

const TARIFF_OPTIONS: TariffOptionMeta[] = [
  {
    id: "sample-residential-placeholder-v1",
    name: "Sample Residential Slab (Demo)",
    detail: "Progressive 3-slab fixture · isPlaceholderSample: true",
    isPlaceholderSample: true,
    pfThreshold: 0.9,
  },
  {
    id: "sample-commercial-tod-placeholder-v1",
    name: "Sample Commercial ToD (Demo)",
    detail: "Time-of-Day multipliers fixture · isPlaceholderSample: true",
    isPlaceholderSample: true,
    pfThreshold: 0.9,
  },
  {
    id: "kerc-hescom-lt1-fy2627",
    name: "KERC / HESCOM LT-1 Domestic (FY 2026-27)",
    detail: "₹150/kW fixed · ₹5.80/kWh flat · 9% duty · PF 0.85 lag",
    isPlaceholderSample: false,
    pfThreshold: 0.85,
    effectiveFrom: "2026-04-01",
    effectiveTo: "2027-03-31",
    sourceUrl: "https://kerc.karnataka.gov.in/",
  },
  {
    id: "kerc-hescom-lt3a-fy2627",
    name: "KERC / HESCOM LT-3(a) Commercial (FY 2026-27)",
    detail: "₹215/kW fixed (opt ₹235/kW) · ₹6.80/kWh flat · PF 0.85 lag",
    isPlaceholderSample: false,
    pfThreshold: 0.85,
    effectiveFrom: "2026-04-01",
    effectiveTo: "2027-03-31",
    sourceUrl: "https://kerc.karnataka.gov.in/",
  },
];

interface AppContextValue {
  demo: DemoLoadPayload | null;
  activeTariffId: string;
  activeTariffMeta: TariffOptionMeta;
  engineState: EngineWakeState;
  engineHealth: EngineHealth | null;
  setActiveTariffId: (id: string) => void;
  loadingDemo: boolean;
  loadingSlow: boolean;
  demoError: string | null;
  clearDemoError: () => void;
  clearDemo: () => void;
  runLoadDemo: () => Promise<DemoLoadPayload | null>;
  openTariffSheet: () => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function Providers({ children }: { children: React.ReactNode }) {
  const [demo, setDemo] = useState<DemoLoadPayload | null>(null);
  const [activeTariffId, setActiveTariffId] = useState<string>(DEFAULT_TARIFF_PACK_ID);
  const [loadingDemo, setLoadingDemo] = useState(false);
  const [loadingSlow, setLoadingSlow] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [engineState, setEngineState] = useState<EngineWakeState>("checking");
  const [engineHealth, setEngineHealth] = useState<EngineHealth | null>(null);

  useEffect(() => {
    let cancelled = false;
    const maxAttempts = 3; // initial + up to 2 retries

    async function probeEngine(attempt: number) {
      try {
        const res = await fetch("/api/health", { cache: "no-store" });
        if (cancelled) return;
        if (res.ok) {
          const data = (await res.json()) as EngineHealth;
          if (!cancelled) {
            setEngineHealth(data);
            setEngineState("online");
          }
          return;
        }
        if (isTransientStatus(res.status) && attempt < maxAttempts) {
          setEngineState("waking");
          window.setTimeout(() => {
            if (!cancelled) void probeEngine(attempt + 1);
          }, 4000);
          return;
        }
        setEngineState("offline");
      } catch {
        if (cancelled) return;
        if (attempt < maxAttempts) {
          setEngineState("waking");
          window.setTimeout(() => {
            if (!cancelled) void probeEngine(attempt + 1);
          }, 4000);
          return;
        }
        setEngineState("offline");
      }
    }

    void probeEngine(1);
    return () => {
      cancelled = true;
    };
  }, []);

  const activeTariffMeta =
    TARIFF_OPTIONS.find((t) => t.id === activeTariffId) ?? TARIFF_OPTIONS[0];

  const clearDemo = useCallback(() => {
    setDemo(null);
  }, []);

  const clearDemoError = useCallback(() => {
    setDemoError(null);
  }, []);

  const runLoadDemo = useCallback(async () => {
    setLoadingDemo(true);
    setLoadingSlow(false);
    setDemoError(null);
    const slowTimer = window.setTimeout(() => setLoadingSlow(true), 4000);
    const retryDelaysMs = [4000, 8000, 12000]; // up to 3 retries on transient 502/503/504/network errors

    try {
      for (let attempt = 0; attempt <= retryDelaysMs.length; attempt++) {
        try {
          const payload = await loadDemoSeed();
          setDemo(payload);
          setEngineState("online");
          setActiveTariffId(payload.tariff_pack_id || DEFAULT_TARIFF_PACK_ID);
          return payload;
        } catch (err) {
          if (attempt < retryDelaysMs.length && isTransientDemoError(err)) {
            setEngineState("waking");
            setLoadingSlow(true);
            await new Promise((resolve) => window.setTimeout(resolve, retryDelaysMs[attempt]));
            continue;
          }
          const rawDetail = err instanceof Error ? err.message : String(err);
          const cleanDetail = sanitizeErrorMessage(rawDetail);
          setDemoError(
            isTransientDemoError(err)
              ? "Calculation engine is waking up or restarting on Render. Please wait a few seconds and retry."
              : cleanDetail
          );
          return null;
        }
      }
      return null;
    } finally {
      window.clearTimeout(slowTimer);
      setLoadingDemo(false);
      setLoadingSlow(false);
    }
  }, []);

  return (
    <AppContext.Provider
      value={{
        demo,
        activeTariffId,
        activeTariffMeta,
        engineState,
        engineHealth,
        setActiveTariffId,
        loadingDemo,
        loadingSlow,
        demoError,
        clearDemoError,
        clearDemo,
        runLoadDemo,
        openTariffSheet: () => setSheetOpen(true),
      }}
    >
      {children}
      <Sheet
        open={sheetOpen}
        title="Active Tariff / Scenario"
        onClose={() => setSheetOpen(false)}
      >
        <p className="mb-4 text-xs text-zinc-600">
          Choose between synthetic demo fixtures (
          <code className="rounded bg-zinc-100 px-1 py-0.5 font-mono">isPlaceholderSample: true</code>
          ) and source-cited Karnataka KERC/HESCOM FY 2026-27 schedules.
        </p>
        <div className="space-y-2.5">
          {TARIFF_OPTIONS.map((opt) => {
            const active = activeTariffId === opt.id;
            return (
              <button
                key={opt.id}
                type="button"
                onClick={() => {
                  setActiveTariffId(opt.id);
                  setSheetOpen(false);
                }}
                className={`w-full rounded-xl border p-3.5 text-left transition ${
                  active
                    ? "border-brand bg-brand-50"
                    : "border-zinc-200 bg-white hover:border-zinc-300"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-zinc-900">{opt.name}</span>
                  <span
                    className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                      opt.isPlaceholderSample
                        ? "bg-orange-100 text-orange-800"
                        : "bg-teal-100 text-teal-800"
                    }`}
                  >
                    {opt.isPlaceholderSample ? "Demo" : "Verified"}
                  </span>
                </div>
                <p className="mt-1 text-xs text-zinc-600">{opt.detail}</p>
                <p className="mt-1 font-mono text-[11px] text-zinc-500">{opt.id}</p>
              </button>
            );
          })}
        </div>
      </Sheet>
    </AppContext.Provider>
  );
}

export function useGridPilot() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useGridPilot must be used inside <Providers>");
  return ctx;
}
