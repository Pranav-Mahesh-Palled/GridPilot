import { sanitizeErrorMessage } from "./demo-client";
import type {
  AdvisoryBrief,
  AnomalyResult,
  DemoLoadPayload,
  EngineHealth,
  EvidencePackSummary,
  FlexibleLoad,
  HourlyProfilePoint,
  PolicyWarning,
  SolarRoiResult,
  SupportedLocale,
  TariffSummary,
  TodOptimizationResult,
} from "./types";

async function jsonRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`API ${res.status}: ${sanitizeErrorMessage(errText, res.status)}`);
  }
  return (await res.json()) as T;
}

export function fetchHealth() {
  return jsonRequest<EngineHealth & { gemini_configured?: boolean }>("/api/health");
}

export function fetchTariffs() {
  return jsonRequest<{ count?: number; tariffs?: TariffSummary[] } | TariffSummary[]>("/api/tariffs");
}

export function loadDemoSeed() {
  return jsonRequest<DemoLoadPayload>("/api/demo/load", { method: "POST" });
}

export function listEvidencePacks() {
  return jsonRequest<{ count: number; evidence_packs: EvidencePackSummary[] }>("/api/evidence-packs");
}

export function fetchEvidencePack(packId: string) {
  return jsonRequest<{
    pack_id: string;
    pack_hash: string;
    is_placeholder_sample: boolean;
    payload: {
      bill: DemoLoadPayload["bill"];
      anomalies: AnomalyResult | null;
      tod_optimization: TodOptimizationResult | null;
      solar_roi: SolarRoiResult | null;
    };
  }>(`/api/evidence-packs/${encodeURIComponent(packId)}`);
}

export function generateAdvisoryBrief(params: {
  pack_id: string;
  language: SupportedLocale;
  force_offline?: boolean;
}) {
  return jsonRequest<AdvisoryBrief>("/api/ai/advisory", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export function listAdvisoryBriefs(packId: string) {
  return jsonRequest<{
    pack_id: string;
    count: number;
    briefs: Array<{ payload: AdvisoryBrief }>;
  }>(`/api/ai/advisory/${encodeURIComponent(packId)}`);
}

export function getReportExportUrl(
  packId: string,
  format: "html" | "md",
  lang: SupportedLocale
): string {
  return `/api/evidence-packs/${encodeURIComponent(packId)}/export?format=${format}&lang=${lang}`;
}

export async function analyzeMeterCsv(
  file: File,
  timestampConvention: "interval_end" | "interval_start",
  packId: string,
  tariffId?: string
): Promise<{
  upload_id: string;
  interval_minutes: number;
  timestamp_convention: "interval_end" | "interval_start";
  row_count: number;
  total_kwh: number;
  dropped_pii_columns: string[];
  isPlaceholderSample: boolean;
  hourly_profile: HourlyProfilePoint[];
  anomalies: AnomalyResult;
}> {
  const form = new FormData();
  form.append("file", file);
  form.append("timestamp_convention", timestampConvention);
  form.append("pack_id", packId);
  if (tariffId) {
    form.append("tariff_id", tariffId);
  }

  const res = await fetch("/api/meter/analyze", {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`CSV upload failed (${res.status}): ${sanitizeErrorMessage(errText, res.status)}`);
  }
  return res.json();
}

export function optimizeSchedule(params: {
  pack_id: string;
  loads: FlexibleLoad[];
  base_rate_per_kwh: number;
  max_hourly_kwh?: number;
}) {
  return jsonRequest<{
    run_id: string;
    isPlaceholderSample: boolean;
    optimization: TodOptimizationResult;
  }>("/api/optimize/schedule", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export function simulateSolar(params: {
  roof_area_sqm: number;
  system_size_kw: number;
  unit_capex_per_kw: number;
  tariff_rate_per_kwh: number;
  tariff_inflation_rate: number;
  self_consumption_ratio: number;
  battery_kwh: number;
  tod_pack_id: string | null;
}) {
  return jsonRequest<{
    run_id: string;
    isPlaceholderSample: boolean;
    policy_warning: PolicyWarning | null;
    solar_roi: SolarRoiResult;
  }>("/api/solar/simulate", {
    method: "POST",
    body: JSON.stringify({
      request: {
        roof_area_sqm: params.roof_area_sqm,
        system_size_kw: params.system_size_kw,
        unit_capex_per_kw: params.unit_capex_per_kw,
        annual_yield_kwh_per_kw: 1450,
        tariff_rate_per_kwh: params.tariff_rate_per_kwh,
        tariff_inflation_rate: params.tariff_inflation_rate,
        self_consumption_ratio: params.self_consumption_ratio,
        consumer_type: "residential",
        battery:
          params.battery_kwh > 0
            ? {
                capacity_kwh: params.battery_kwh,
                round_trip_efficiency: 0.9,
                cycle_cost_per_kwh: 1.0,
                capex_per_kwh: 25000,
              }
            : null,
      },
      include_subsidy_policy: true,
      tod_pack_id: params.tod_pack_id,
    }),
  });
}
