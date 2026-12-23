"use client";

import { createContext, useCallback, useContext, useState } from "react";
import { loadDemoSeed } from "@/lib/api";
import { DEFAULT_TARIFF_PACK_ID } from "@/lib/config";
import type { DemoLoadPayload } from "@/lib/types";
import { Sheet } from "./sheet";

interface AppContextValue {
  demo: DemoLoadPayload | null;
  activeTariffId: string;
  setActiveTariffId: (id: string) => void;
  loadingDemo: boolean;
  demoError: string | null;
  runLoadDemo: () => Promise<DemoLoadPayload | null>;
  openTariffSheet: () => void;
}

const AppContext = createContext<AppContextValue | null>(null);

const TARIFF_OPTIONS = [
  {
    id: "sample-residential-v1",
    name: "Sample Residential Slab",
    detail: "Progressive slab billing · isPlaceholderSample: true",
  },
  {
    id: "sample-commercial-tod-v1",
    name: "Sample Commercial ToD",
    detail: "Time-of-Day multipliers · isPlaceholderSample: true",
  },
];

export function Providers({ children }: { children: React.ReactNode }) {
  const [demo, setDemo] = useState<DemoLoadPayload | null>(null);
  const [activeTariffId, setActiveTariffId] = useState<string>(DEFAULT_TARIFF_PACK_ID);
  const [loadingDemo, setLoadingDemo] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);

  const runLoadDemo = useCallback(async () => {
    setLoadingDemo(true);
    setDemoError(null);
    try {
      const payload = await loadDemoSeed();
      setDemo(payload);
      setActiveTariffId(payload.tariff_pack_id || DEFAULT_TARIFF_PACK_ID);
      return payload;
    } catch (err) {
      setDemoError(err instanceof Error ? err.message : String(err));
      return null;
    } finally {
      setLoadingDemo(false);
    }
  }, []);

  return (
    <AppContext.Provider
      value={{
        demo,
        activeTariffId,
        setActiveTariffId,
        loadingDemo,
        demoError,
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
          Select the active synthetic tariff pack for dashboard calculations. All packs carry{" "}
          <code className="rounded bg-zinc-100 px-1 py-0.5 font-mono">isPlaceholderSample: true</code>.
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
                  {active && (
                    <span className="rounded bg-brand px-2 py-0.5 text-[10px] font-semibold uppercase text-white">
                      Active
                    </span>
                  )}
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
