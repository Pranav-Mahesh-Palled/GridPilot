import { describe, expect, it } from "vitest";
import { formatKwh, formatPayback, formatRupees, formatShortHash, provenanceLabel } from "./format";

describe("format helpers", () => {
  it("formats rupees using Indian locale grouping", () => {
    expect(formatRupees(123456)).toBe("₹1,23,456");
    expect(formatRupees(99.5, 2)).toBe("₹99.50");
  });

  it("formats kWh and payback safely", () => {
    expect(formatKwh(420.34, 1)).toBe("420.3 kWh");
    expect(formatPayback(4.26)).toBe("4.3 yrs");
    expect(formatPayback(null)).toBe("N/A");
  });

  it("truncates SHA-256 hashes cleanly", () => {
    expect(formatShortHash("abcdef1234567890fedcba", 6, 4)).toBe("abcdef…dcba");
    expect(formatShortHash("short", 6, 4)).toBe("short");
  });

  it("formats provenance tag labels", () => {
    expect(provenanceLabel("USER_INPUT")).toBe("USER INPUT");
    expect(provenanceLabel("VERIFIED")).toBe("VERIFIED");
  });
});
