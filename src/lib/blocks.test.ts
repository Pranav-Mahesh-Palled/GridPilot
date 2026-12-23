import { describe, expect, it } from "vitest";
import { countBlocksByType, type Layout } from "./blocks";

describe("countBlocksByType", () => {
  it("counts each server-driven block type accurately", () => {
    const layout: Layout = {
      page: "home",
      blocks: [
        { type: "warning_notice", id: "w1", data: { isPlaceholderSample: true } },
        {
          type: "hero_demo",
          id: "h1",
          data: { title: "GridPilot", subtitle: "Energy", engineOnline: true, tariffCount: 2 },
        },
        { type: "kpi_strip", id: "k1", data: { title: "KPIs", items: [] } },
        { type: "module_cards", id: "m1", data: { title: "Modules", items: [] } },
        { type: "evidence_summary", id: "e1", data: { packId: "p1", packHash: "abc", packCount: 1 } },
      ],
    };

    expect(countBlocksByType(layout)).toEqual({
      warning_notice: 1,
      hero_demo: 1,
      kpi_strip: 1,
      module_cards: 1,
      evidence_summary: 1,
    });
  });
});
