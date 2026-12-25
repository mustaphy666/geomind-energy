import { LABELS, type UncertaintyResult } from "@/components/UncertaintyPanel";
import { untouched } from "@/lib/curves";
import {
  judgeIntervals, payByLight, type Judged, type Light, type Row, type TrustInterval, type TrustResult,
} from "@/lib/trust";

const m = (v: number) => `${v.toFixed(1)} m`;
const pct = (v: number | null) => (v == null ? "unavailable" : `${Math.round(v * 100)}%`);
const lower = (s: string) => s[0].toLowerCase() + s.slice(1);

interface Excluded { mineral: string; top: number; base: number; thickness_m: number }

/** The written interpretation. The page and the PDF both show exactly this. */
export function interpret(result: any, trust: TrustResult | null, trustError: string): string[] {
  const { summary } = result;
  const unit: string = summary.depth_unit;
  const all = judgeIntervals(result, trust, trustError);
  const pay = all.filter((i) => i.kind === "pay");
  const place = (i: Judged) => `${i.top.toFixed(1)} to ${i.base.toFixed(1)} ${unit}`;
  const facts = (i: Judged) =>
    `${m(i.net_pay)} net, porosity ${pct(i.average_porosity)}, water saturation ${pct(i.average_sw)}`;
  const out: string[] = [];

  if (!pay.length) {
    out.push(all.length
      ? `No interval passes all the pay cutoffs. GeoMind found ${all.length} ${all.length === 1 ? "interval" : "intervals"} of reservoir rock, but none has low enough water saturation and enough thickness.`
      : "No interval passes the reservoir cutoffs with these settings.");
  } else {
    const where = pay.length === 1 ? place(pay[0]) : `between ${pay[0].top.toFixed(1)} and ${pay[pay.length - 1].base.toFixed(1)} ${unit}`;
    let first = `GeoMind found ${m(summary.net_pay)} of possible pay in ${pay.length === 1 ? "one interval, " : `${pay.length} intervals `}${where}.`;
    if (trust) {
      const light = payByLight(result.data, trust);
      if (light.red >= summary.net_pay * 0.995) first += " All of it falls in red zones, so none of it should be relied on yet.";
      else if (light.red > 0) first += ` ${m(light.red)} of that falls in red zones, which leaves ${m(light.green + light.yellow)} worth a closer look.`;
      else first += " None of it falls in a red zone.";
    }
    out.push(first);
    const byNet = [...pay].sort((a, b) => b.net_pay - a.net_pay);
    const rank: Record<string, number> = { green: 0, yellow: 1 };
    const believable = byNet.filter((i) => i.light && i.light !== "red")
      .sort((a, b) => rank[a.light as string] - rank[b.light as string])[0];
    const thickest = byNet[0];
    if (believable) out.push(`${believable.light === "green" ? "The most believable interval" : "The interval with the fewest warnings"} is ${place(believable)} (${facts(believable)}). ${believable.verdict}: ${lower(believable.detail)}.`);
    if (thickest !== believable)
      out.push(`The thickest interval is ${place(thickest)} (${facts(thickest)}).${thickest.light ? ` ${thickest.verdict}: ${lower(thickest.detail)}.` : ""}`);
  }

  const excluded: Excluded[] = summary.excluded ?? [];
  for (const mineral of [...new Set(excluded.map((i) => i.mineral))]) {
    const found = excluded.filter((i) => i.mineral === mineral);
    const thickness = found.reduce((sum, i) => sum + i.thickness_m, 0);
    out.push(`${mineral} found: ${m(thickness)} between ${found[0].top.toFixed(1)} and ${found[found.length - 1].base.toFixed(1)} ${unit}. It is left out of pay, because its low density makes it look like porous rock.`);
  }

  if (trust) {
    out.push(`The rock prediction can be trusted over ${pct(trust.shares.green)} of the well, needs checking over ${pct(trust.shares.yellow)}, and should not be trusted over ${pct(trust.shares.red)}.`);
    if (pay.some((i) => i.light === "red")) out.push("Next step: compare the red pay intervals with cuttings, core or pressure data before using them.");
    else if (pay.length) out.push("Next step: confirm the fluid with pressure data, samples or a test before using this pay.");
  } else if (trustError) out.push("The trust check could not run on this file, so the rock behind this pay has not been checked.");
  return out;
}

/** Problems with the data itself. */
export function dataNotes(result: any, trust: TrustResult | null, trustError: string): string[] {
  const { summary, data_quality: quality } = result;
  const missing: string[] = quality?.missing_curves ?? [];
  return [
    ...(trust?.warnings ?? []).filter((w) => !w.startsWith("Missing logs")),
    missing.length > 0 && `Missing logs: ${missing.join(", ")}.`,
    ...(quality?.issues ?? []).filter((i: { curve: string }) => !missing.includes(i.curve)).map((i: { message: string }) => i.message),
    summary.unassessed_sw_samples > 0 && `Sw unavailable for ${summary.unassessed_sw_samples} samples. These are excluded from pay.`,
    ...(summary.read_notes ?? []),
    trustError && `Trust check not available: ${trustError}`,
  ].filter(Boolean) as string[];
}

export function assumptions(settings: any): string[] {
  const starting = untouched(settings ?? {});
  const curves = [["gamma ray", settings?.gr_curve], ["density", settings?.rhob_curve], ["resistivity", settings?.rt_curve], ["neutron", settings?.nphi_curve]]
    .filter(([, curve]) => curve).map(([log, curve]) => `${log} ${curve}`).join(", ");
  return [
    starting.length > 0 && `General starting values, not measured in this well: ${starting.join(", ")}. Different values can change the pay.`,
    curves && `Curves used: ${curves}.`,
    "The rock model has only learned Norwegian North Sea wells. Elsewhere, treat its colours as unproven.",
  ].filter(Boolean) as string[];
}

/** Neighbouring intervals of one colour, joined. */
function bands(intervals: TrustInterval[]) {
  const out: { top: number; base: number; light: Light }[] = [];
  for (const i of intervals) {
    const last = out[out.length - 1];
    if (last?.light === i.light) last.base = i.base;
    else {
      if (last) last.base = i.top;
      out.push({ top: i.top, base: i.base, light: i.light });
    }
  }
  return out;
}

const TRACKS = ["GR", "RT", "RHOB", "NPHI", "POROSITY", "SW"];

/** Everything the PDF prints. The server only lays it out. */
export function reportPage(result: any, trust: TrustResult | null, trustError: string, info: any, spread: UncertaintyResult | null) {
  const rows: (Row & Record<string, any>)[] = result.data;
  const step = Math.max(1, Math.ceil(rows.length / 1500));
  const kept: (typeof rows[number] | null)[] = [];
  let gap = false;
  rows.forEach((row, i) => {
    gap ||= Boolean(row.DEPTH_BREAK);
    if (i % step) return;
    if (gap && i) kept.push(null);
    gap = false;
    kept.push(row);
  });
  const pay: { top: number; base: number }[] = [];
  let open = false;
  rows.forEach((row) => {
    if (row.RETAINED_PAY && open && !row.DEPTH_BREAK) pay[pay.length - 1].base = row.DEPTH;
    else if (row.RETAINED_PAY) pay.push({ top: row.DEPTH, base: row.DEPTH });
    open = row.RETAINED_PAY;
  });
  const light = trust ? payByLight(rows, trust) : null;
  const judged = judgeIntervals(result, trust, trustError);
  return {
    file: info?.filename ?? null, well: info?.metadata?.well_name ?? null,
    interpretation: interpret(result, trust, trustError),
    notes: dataNotes(result, trust, trustError),
    assumptions: assumptions(result.summary.settings),
    pay_by_light: light,
    intervals: judged.filter((i) => i.kind === "pay").map((i) => ({
      light: i.light, verdict: i.verdict, detail: i.detail, top: i.top, base: i.base, gross: i.gross_thickness,
      net: i.net_pay, porosity: i.average_porosity, sw: i.average_sw, vsh: i.average_vsh, quality: i.quality,
    })),
    uncertainty: spread && {
      draws: spread.draws, base: spread.base_net_pay, net: spread.net_pay, any_pay: spread.probability_any_pay,
      drivers: spread.sensitivity.map((s) => ({ name: LABELS[s.parameter] ?? s.parameter, effect: s.rank_correlation })),
      intervals: [...spread.intervals].sort((a, b) => a.top - b.top).map((i) => ({ top: i.top, base: i.base, p10: i.net_pay.p10, p90: i.net_pay.p90, holds: i.probability_any_pay })),
      notes: spread.notes,
    },
    other_reservoirs: judged.filter((i) => i.kind === "reservoir").length,
    trust: trust && {
      shares: trust.shares, validation: trust.validation, notes: trust.notes, bands: bands(trust.intervals),
      review: trust.intervals.filter((i) => i.light !== "green").sort((a, b) => b.thickness_m - a.thickness_m).slice(0, 12),
    },
    log: {
      depth: kept.map((r) => r?.DEPTH ?? null), pay, excluded: result.summary.excluded ?? [],
      curves: Object.fromEntries(TRACKS.map((name) => [name, kept.map((r) => {
        const v = r?.[name];
        return typeof v === "number" ? Number(v.toPrecision(5)) : null;
      })])),
    },
  };
}
