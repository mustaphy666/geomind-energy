import { untouched } from "@/lib/curves";

export type Light = "green" | "yellow" | "red";
export interface TrustInterval {
  top: number; base: number; thickness_m: number; light: Light; reason: string;
  predicted: string; expected_accuracy: number | null;
}
export interface TrustResult {
  shares: Record<Light, number>; validation: Record<Light, number | null>; tested_without: string[];
  expected_accuracy: number; warnings: string[]; intervals: TrustInterval[]; depth_unit: string; notes: string[];
}
export interface Row {
  DEPTH: number; SUPPORT_M: number; RETAINED_PAY: boolean; [key: string]: unknown;
}
export interface Interval {
  top: number; base: number; depth_unit: string; gross_thickness: number; net_pay: number; net_to_gross: number;
  average_porosity: number | null; average_sw: number | null; average_vsh: number | null; quality_score?: number;
}
export interface Judged extends Interval {
  kind: "pay" | "reservoir"; quality: number | null; light: Light | null; verdict: string; detail: string;
}

export const LIGHTS: Record<Light, { label: string; color: string }> = {
  green: { label: "Trust", color: "#34d399" },
  yellow: { label: "Check", color: "#fbbf24" },
  red: { label: "Don't trust", color: "#f87171" },
};
export const ORDER: Light[] = ["green", "yellow", "red"];

const RESERVOIR_ROCKS = ["Sandstone", "Sand/Shale", "Limestone", "Chalk", "Dolomite"];

/** Trust interval holding a depth. Intervals are sorted and do not overlap. */
export function trustAt(intervals: TrustInterval[], depth: number) {
  let low = 0, high = intervals.length - 1, found = 0;
  while (low <= high) {
    const mid = (low + high) >> 1;
    if (intervals[mid].top <= depth + 1e-6) { found = mid; low = mid + 1; } else high = mid - 1;
  }
  return intervals[found];
}

function heaviest(weights: Map<string, number>) {
  return [...weights].sort((a, b) => b[1] - a[1])[0]?.[0] ?? "";
}

/** Net pay in metres that falls in each light. */
export function payByLight(rows: Row[], trust: TrustResult) {
  const total: Record<Light, number> = { green: 0, yellow: 0, red: 0 };
  for (const row of rows) if (row.RETAINED_PAY) total[trustAt(trust.intervals, row.DEPTH).light] += row.SUPPORT_M;
  return total;
}

function judgePay(interval: Interval, rows: Row[], trust: TrustResult) {
  const lights: Record<Light, number> = { green: 0, yellow: 0, red: 0 };
  const reasons = new Map<string, number>(), rocks = new Map<string, number>();
  let total = 0;
  for (const row of rows) {
    if (!row.RETAINED_PAY || row.DEPTH < interval.top || row.DEPTH > interval.base) continue;
    const part = trustAt(trust.intervals, row.DEPTH);
    lights[part.light] += row.SUPPORT_M;
    total += row.SUPPORT_M;
    if (part.light === "red") reasons.set(part.reason, (reasons.get(part.reason) ?? 0) + row.SUPPORT_M);
    rocks.set(part.predicted, (rocks.get(part.predicted) ?? 0) + row.SUPPORT_M);
  }
  const rock = heaviest(rocks);
  if (lights.red >= total / 2)
    return { light: "red" as const, verdict: "Looks like pay, but don't trust it", detail: heaviest(reasons) };
  if (!RESERVOIR_ROCKS.includes(rock))
    return { light: "yellow" as const, verdict: "Passes the cutoffs, check the rock", detail: `The rock model reads this as ${rock.toLowerCase()}` };
  if (lights.green >= total / 2)
    return { light: "green" as const, verdict: "Possible pay", detail: `The rock model agrees: ${rock.toLowerCase()}` };
  return { light: "yellow" as const, verdict: "Possible pay, check it", detail: "The rock call is uncertain here" };
}

/** Pay and non-pay reservoir intervals in one list, ordered by depth. */
export function judgeIntervals(
  result: { data: Row[]; pay_intervals: { pay: Interval[]; reservoir: Interval[] }; reservoir_quality: Interval[] },
  trust: TrustResult | null, unavailable: string,
): Judged[] {
  const pay = result.pay_intervals?.pay ?? [], reservoir = result.pay_intervals?.reservoir ?? [];
  const overlaps = (a: Interval, b: Interval) => a.top <= b.base && b.top <= a.base;
  const quality = (i: Interval) =>
    result.reservoir_quality?.find((q) => overlaps(q, i))?.quality_score ?? null;
  return [
    ...pay.map((i) => ({
      ...i, kind: "pay" as const, quality: quality(i),
      ...(trust ? judgePay(i, result.data, trust)
        : { light: null, verdict: "Possible pay", detail: unavailable ? "Trust not checked" : "Checking trust…" }),
    })),
    ...reservoir.filter((r) => !pay.some((p) => overlaps(p, r))).map((i) => ({
      ...i, kind: "reservoir" as const, net_pay: 0, net_to_gross: 0, quality: quality(i), light: null,
      verdict: "Reservoir rock, no pay", detail: i.average_sw == null ? "Water saturation unavailable" : "Fails the water saturation or thickness cutoff",
    })),
  ].sort((a, b) => a.top - b.top);
}

/** Carry the trust warnings into the PDF, so they are not lost on export. */
export function reportNotes(report: any, trust: TrustResult | null, unavailable: string) {
  const summary = report.formation_summary;
  const notes: string[] = [];
  const starting = untouched(summary.settings ?? {});
  if (starting.length) notes.push(`General starting values, not measured in this well: ${starting.join(", ")}.`);
  if (!trust) notes.push(`Lithology trust was not checked for this report${unavailable ? `: ${unavailable}` : "."}`);
  else for (const i of summary.pay_intervals ?? []) {
    const lights = trust.intervals.filter((t) => t.top <= i.base && t.base >= i.top);
    const length = (l: Light) => lights.filter((t) => t.light === l)
      .reduce((sum, t) => sum + Math.max(0, Math.min(t.base, i.base) - Math.max(t.top, i.top)), 0);
    if (length("red") >= (length("green") + length("yellow") + length("red")) / 2)
      notes.push(`${i.top.toFixed(1)} to ${i.base.toFixed(1)} ${i.depth_unit} looks like pay, but the lithology trust check is red.`);
  }
  return { ...report, formation_summary: { ...summary, model_notes: [...(summary.model_notes ?? []), ...notes] } };
}
