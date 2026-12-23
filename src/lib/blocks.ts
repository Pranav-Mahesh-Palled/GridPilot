import type { ProvenanceTag } from "./types";

export interface KpiItem {
  id: string;
  label: string;
  value: string;
  subtitle?: string;
  tag: ProvenanceTag;
  source: string;
}

export interface ModuleCardItem {
  href: string;
  title: string;
  description: string;
  badge: string;
  accent: "brand" | "accent" | "slate";
}

export type Block =
  | {
      type: "warning_notice";
      id: string;
      data: {
        isPlaceholderSample: boolean;
        policyStatus?: string | null;
        policyEffectiveUntil?: string | null;
      };
    }
  | {
      type: "hero_demo";
      id: string;
      data: {
        title: string;
        subtitle: string;
        engineOnline: boolean;
        engineVersion?: string | null;
        tariffCount: number;
      };
    }
  | {
      type: "kpi_strip";
      id: string;
      data: {
        title: string;
        items: KpiItem[];
      };
    }
  | {
      type: "module_cards";
      id: string;
      data: {
        title: string;
        items: ModuleCardItem[];
      };
    }
  | {
      type: "evidence_summary";
      id: string;
      data: {
        packId: string | null;
        packHash: string | null;
        packCount: number;
      };
    };

export interface Layout {
  page: string;
  blocks: Block[];
}

export function countBlocksByType(layout: Layout): Record<Block["type"], number> {
  const counts: Record<Block["type"], number> = {
    warning_notice: 0,
    hero_demo: 0,
    kpi_strip: 0,
    module_cards: 0,
    evidence_summary: 0,
  };
  for (const block of layout.blocks) {
    counts[block.type] += 1;
  }
  return counts;
}
