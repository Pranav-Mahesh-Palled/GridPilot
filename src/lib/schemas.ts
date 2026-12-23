import { z } from "zod";

export const SupportedLocaleSchema = z.enum(["en", "hi", "kn", "mr"]);

export const BillComputeSchema = z.object({
  pack_id: z.string().min(1),
  consumption_kwh: z.number().nonnegative().optional(),
  billed_kwh: z.number().nonnegative().optional(),
  sanctioned_load_kw: z.number().nonnegative(),
  fppca_per_kwh: z.number().nonnegative().optional(),
  true_up_per_kwh: z.number().nonnegative().optional(),
});

export const AdvisoryBriefRequestSchema = z.object({
  pack_id: z.string().min(1),
  language: SupportedLocaleSchema.default("en"),
  force_offline: z.boolean().optional(),
});

export const FlexibleLoadSchema = z.object({
  load_id: z.string().min(1),
  name: z.string().min(1),
  energy_kwh: z.number().positive(),
  max_power_kw: z.number().positive(),
  allowed_hours: z.array(z.number().int().min(0).max(23)).min(1),
  baseline_hours: z.array(z.number().int().min(0).max(23)).nullable(),
});

export const OptimizeScheduleRequestSchema = z.object({
  pack_id: z.string().min(1),
  loads: z.array(FlexibleLoadSchema).min(1),
  base_rate_per_kwh: z.number().positive(),
  max_hourly_kwh: z.number().positive().optional(),
});

export const SolarSimulateRequestSchema = z.object({
  request: z.record(z.unknown()),
  include_subsidy_policy: z.boolean().optional(),
  tod_pack_id: z.string().nullable().optional(),
});
