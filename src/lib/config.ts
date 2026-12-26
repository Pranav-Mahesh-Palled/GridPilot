export const APP_NAME = "GridPilot";
export const APP_TAGLINE = "Deterministic Energy & Tariff Optimizer";

export const SUPPORTED_LOCALES = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी (HI)" },
  { code: "kn", label: "ಕನ್ನಡ (KN)" },
  { code: "mr", label: "मराठी (MR)" },
] as const;

export const DEFAULT_TARIFF_PACK_ID = "sample-residential-placeholder-v1";
export const DEFAULT_TOD_PACK_ID = "sample-commercial-tod-placeholder-v1";

export const NAV_LINKS = [
  { href: "/", label: "Overview" },
  { href: "/meter", label: "Meter" },
  { href: "/optimizer", label: "Optimizer" },
  { href: "/solar", label: "Solar ROI" },
  { href: "/advisory", label: "Advisory" },
] as const;

export function getEngineApiUrl(): string {
  const raw = (process.env.ENGINE_API_URL ?? "http://127.0.0.1:8000").trim();
  return raw.replace(/\/+$/, "");
}

export function isGeminiConfigured(): boolean {
  return Boolean(process.env.GEMINI_API_KEY && process.env.GEMINI_API_KEY.trim().length > 0);
}
