import type { ProvenanceTag } from "./types";

export function formatRupees(amount: number, digits = 0): string {
  const safe = Number.isFinite(amount) ? amount : 0;
  return `₹${safe.toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`;
}

export function formatKwh(kwh: number, digits = 1): string {
  const safe = Number.isFinite(kwh) ? kwh : 0;
  return `${safe.toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })} kWh`;
}

export function formatShortHash(hash: string, prefix = 10, suffix = 6): string {
  if (!hash) return "—";
  if (hash.length <= prefix + suffix + 1) return hash;
  return `${hash.slice(0, prefix)}…${hash.slice(-suffix)}`;
}

export function formatPayback(years: number | null): string {
  if (years === null || !Number.isFinite(years)) return "N/A";
  return `${years.toFixed(1)} yrs`;
}

export function provenanceLabel(tag: ProvenanceTag): string {
  return tag.replace("_", " ");
}
