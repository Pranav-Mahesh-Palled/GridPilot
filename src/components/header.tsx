"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Database, Loader2, Zap } from "lucide-react";
import { APP_NAME, NAV_LINKS } from "@/lib/config";
import { useGridPilot } from "./providers";

export function Header() {
  const pathname = usePathname();
  const {
    activeTariffId,
    openTariffSheet,
    demo,
    loadingDemo,
    loadingSlow,
    demoError,
    clearDemoError,
    runLoadDemo,
    engineState,
  } = useGridPilot();

  const evidenceHref = demo?.pack_id
    ? `/evidence/${encodeURIComponent(demo.pack_id)}`
    : "/advisory";

  return (
    <header className="sticky top-0 z-30 border-b border-zinc-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-4 py-3">
        <Link href="/" className="flex shrink-0 items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand text-white">
            <Zap className="h-4 w-4" />
          </span>
          <span className="text-xl font-black tracking-tight text-brand">
            {APP_NAME}
            <span className="text-accent">.</span>
          </span>
        </Link>

        <button
          type="button"
          onClick={openTariffSheet}
          className="hidden min-w-0 shrink-0 flex-col items-start rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-left transition hover:border-brand sm:flex"
        >
          <span className="text-[10px] font-semibold uppercase tracking-wide text-zinc-500">
            Active Tariff
          </span>
          <span className="max-w-[180px] truncate font-mono text-xs font-medium text-zinc-800">
            {activeTariffId} ▾
          </span>
        </button>

        <nav className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto">
          {NAV_LINKS.map((link) => {
            const active =
              link.href === "/" ? pathname === "/" : pathname.startsWith(link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                className={`shrink-0 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                  active
                    ? "bg-brand-50 text-brand-700"
                    : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
          <Link
            href={evidenceHref}
            className={`shrink-0 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
              pathname.startsWith("/evidence")
                ? "bg-brand-50 text-brand-700"
                : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900"
            }`}
          >
            Evidence
          </Link>
        </nav>

        <button
          type="button"
          onClick={() => void runLoadDemo()}
          disabled={loadingDemo}
          className="flex h-10 shrink-0 items-center gap-2 rounded-lg bg-brand px-3.5 text-sm font-semibold text-white transition hover:bg-brand-700 disabled:opacity-60"
        >
          {loadingDemo ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : (
            <Database className="h-4 w-4" />
          )}
          <span>{loadingDemo ? "Loading..." : "Load 7-Day Demo"}</span>
        </button>
      </div>
      {(engineState === "waking" || loadingSlow) && (
        <div className="border-t border-teal-100 bg-teal-50/90 px-4 py-1.5 text-center text-xs font-medium text-teal-800">
          Waking calculation engine (free tier takes ~25–60s)…
        </div>
      )}
      {demoError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-center gap-3 overflow-hidden border-t border-red-200 bg-red-50 px-4 py-2 text-xs text-red-800 break-words"
        >
          <span className="max-w-3xl break-words">Demo load failed: {demoError}</span>
          <button
            type="button"
            onClick={() => void runLoadDemo()}
            className="shrink-0 font-semibold underline underline-offset-2 hover:text-red-950"
          >
            Retry
          </button>
          <button
            type="button"
            onClick={clearDemoError}
            className="shrink-0 text-red-700 hover:text-red-950"
            aria-label="Dismiss error"
          >
            ×
          </button>
        </div>
      )}
    </header>
  );
}
