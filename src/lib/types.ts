export type ProvenanceTag = "VERIFIED" | "COMPUTED" | "ESTIMATE" | "USER_INPUT";

export interface SlabLineItem {
  lower_kwh: number;
  upper_kwh: number | null;
  rate_per_kwh: number;
  allocated_kwh: number;
  charge: number;
}

export interface BillResult {
  pack_id: string;
  pack_version: string;
  is_placeholder_sample: boolean;
  currency: string;
  billed_kwh: number;
  sanctioned_load_kw: number;
  slab_breakdown: SlabLineItem[];
  energy_charge: number;
  fixed_charge: number;
  fuel_adjustment_charge: number;
  fppca_charge?: number;
  true_up_charge?: number;
  power_factor_threshold?: number;
  tariff_notes?: string | null;
  subsidy_program_note?: string | null;
  subtotal_before_tax: number;
  tax_amount: number;
  total_bill: number;
  effective_rate_per_kwh: number;
  marginal_rate_per_kwh: number;
}

export interface NextSlabInfo {
  current_slab_upper_kwh: number | null;
  kwh_to_next_slab: number | null;
  current_marginal_rate: number;
}

export interface HourlyProfilePoint {
  hour: number;
  label: string;
  avg_kwh_per_hour: number;
  total_kwh: number;
  is_overnight_window: boolean;
  avg_power_factor: number | null;
}

export interface RupeeImpactRange {
  low: number;
  high: number;
  currency: string;
  tag: ProvenanceTag;
}

export interface AnomalyFinding {
  finding_id: string;
  anomaly_type: string;
  severity: "high" | "medium" | "low";
  title: string;
  evidence_window: string;
  baseline_value: number;
  observed_value: number;
  unit: string;
  estimated_monthly_rupee_impact: RupeeImpactRange;
  formula_id: string;
  explanation: string;
}

export interface AnomalyResult {
  findings: AnomalyFinding[];
  reading_count: number;
  days_covered: number;
  total_kwh: number;
  is_placeholder_sample: boolean;
}

export interface FlexibleLoad {
  load_id: string;
  name: string;
  energy_kwh: number;
  max_power_kw: number;
  allowed_hours: number[];
  baseline_hours: number[] | null;
}

export interface TodOptimizationResult {
  pack_id: string;
  pack_version: string;
  is_placeholder_sample: boolean;
  currency: string;
  base_rate_per_kwh: number;
  total_energy_kwh: number;
  baseline_hourly_kwh: number[];
  optimized_hourly_kwh: number[];
  hourly_multipliers: number[];
  baseline_cost: number;
  optimized_cost: number;
  estimated_savings: number;
}

export interface ScenarioOutcome {
  band: "conservative" | "base" | "optimistic";
  subsidized: boolean;
  gross_capex: number;
  subsidy_amount: number;
  net_capex: number;
  annual_generation_kwh_25y: number[];
  simple_payback_years: number | null;
  net_savings_10y: number;
  break_even_tariff_inflation: number | null;
  yield_kwh_per_kw_used: number;
  self_consumption_ratio_used: number;
}

export interface SolarRoiResult {
  system_size_kw: number;
  auto_sized: boolean;
  policy_id: string | null;
  policy_effective_until: string | null;
  policy_application_status: string | null;
  policy_source_url: string | null;
  policy_risk_note: string | null;
  tod_energy_multiplier_applied: number;
  assumption_ranges: Record<
    string,
    { low: number; base: number; high: number; unit: string; tag: ProvenanceTag }
  >;
  unsubsidized: Record<"conservative" | "base" | "optimistic", ScenarioOutcome>;
  subsidized: Record<"conservative" | "base" | "optimistic", ScenarioOutcome>;
  is_placeholder_sample: boolean;
}

export interface PolicyWarning {
  effectiveUntil: string;
  applicationStatus: string;
  riskNote: string;
  sourceUrl: string;
}

export interface EvidencePackSummary {
  pack_id: string;
  run_id?: string | null;
  pack_hash: string;
  placeholder_warning?: boolean;
  is_placeholder_sample?: boolean;
  created_at?: string;
}

export type SupportedLocale = "en" | "hi" | "kn" | "mr";

export interface VerificationResult {
  passed: boolean;
  checked_count: number;
  ungrounded_tokens: string[];
  normalized_matches: number[];
  rel_tol: number;
}

export interface PrioritizedAction {
  title: string;
  detail: string;
  estimated_impact_label: string;
  effort: "low" | "medium" | "high";
}

export interface AdvisoryBrief {
  brief_id: string;
  pack_id: string;
  pack_hash: string;
  language: SupportedLocale;
  headline: string;
  summary: string;
  prioritized_actions: PrioritizedAction[];
  warnings: string[];
  provenance_mode: "GEMINI_GROUNDED" | "OFFLINE_TEMPLATE";
  firewall_status: VerificationResult;
  firewall_fallback_used: boolean;
  attempts_used: number;
  created_at: string;
}

export interface TariffSummary {
  packId?: string;
  pack_id?: string;
  version?: string;
  pack_version?: string;
  region?: string;
  utility?: string;
  category?: string;
  isPlaceholderSample?: boolean;
  is_placeholder_sample?: boolean;
  effectiveFrom?: string;
  effectiveTo?: string | null;
  sourceUrl?: string;
  fixedChargePerKw?: number;
  taxRatePercent?: number;
  powerFactorThreshold?: number;
  powerFactorPenaltyPaisePerUnitPerStep?: number;
  powerFactorPenaltyCapPaisePerUnit?: number | null;
  optionalDemandFixedChargePerKw?: number | null;
  fppcaPerKwh?: number;
  trueUpPerKwh?: number;
  tariffNotes?: string | null;
  subsidyProgramNote?: string | null;
  verificationMeta?: Record<string, string> | null;
}

export interface EngineHealth {
  status: string;
  engine_version: string;
  db_journal_mode: string;
  tariff_count: number;
}

export interface DemoLoadPayload {
  demo: boolean;
  isPlaceholderSample: boolean;
  upload_id: string;
  run_id: string;
  pack_id: string;
  pack_hash: string;
  dropped_pii_columns: string[];
  interval_minutes: number;
  timestamp_convention: "interval_end" | "interval_start";
  row_count: number;
  sample_total_kwh_7d: number;
  projected_monthly_kwh: number;
  hourly_profile: HourlyProfilePoint[];
  next_slab: NextSlabInfo;
  tariff_pack_id: string;
  tod_pack_id: string;
  demo_loads: FlexibleLoad[];
  policy_warning: PolicyWarning | null;
  bill: BillResult;
  anomalies: AnomalyResult;
  tod_optimization: TodOptimizationResult;
  solar_roi: SolarRoiResult;
}
