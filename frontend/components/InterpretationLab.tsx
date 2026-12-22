"use client";

import { useMemo } from "react";
import { lengthLabel, percent } from "../lib/measurements";

type Sample = {
  DEPTH: number; SUPPORT_M: number; PAY_ZONE_ID: number; PAY: boolean; RETAINED_PAY: boolean;
  SW: number | null; VSH: number | null; POROSITY: number | null;
};
type Snapshot = { rows: Sample[]; summary: {
  source_sha256: string; depth_unit: string; net_pay: number; gross_pay_thickness: number;
  net_to_gross: number | null; pay_interval_count: number; raw_pay_samples: number;
  settings: Record<string, number | string | null>;
} };
const metres = (m: number) => lengthLabel(m, "m");

function exclusion(row: Sample, settings: Snapshot["summary"]["settings"]) {
  if (row.PAY) return "Below minimum gross thickness";
  const reasons = [];
  if (row.SW == null) reasons.push("Sw unavailable");
  else if (row.SW > Number(settings.sw_cutoff)) reasons.push("Sw above cutoff");
  if (row.VSH == null) reasons.push("Vsh unavailable");
  else if (row.VSH > Number(settings.vsh_cutoff)) reasons.push("Vsh above cutoff");
  if (row.POROSITY == null) reasons.push("Porosity unavailable");
  else if (row.POROSITY < Number(settings.porosity_cutoff)) reasons.push("Porosity below cutoff");
  return reasons.join(", ");
}

function compare(a: Snapshot, b: Snapshot) {
  if (!a.summary.source_sha256 || a.summary.source_sha256 !== b.summary.source_sha256 ||
      a.summary.depth_unit !== b.summary.depth_unit || a.rows.length !== b.rows.length) return null;
  const links = new Map<number, Set<number>>();
  const changes = [];
  let gained = 0, lost = 0;
  for (const [i, before] of a.rows.entries()) {
    const after = b.rows[i];
    if (before.DEPTH !== after.DEPTH || before.SUPPORT_M !== after.SUPPORT_M) return null;
    if (before.RETAINED_PAY) {
      const targets = links.get(before.PAY_ZONE_ID) ?? new Set<number>();
      if (after.RETAINED_PAY) targets.add(after.PAY_ZONE_ID);
      links.set(before.PAY_ZONE_ID, targets);
    }
    if (before.RETAINED_PAY === after.RETAINED_PAY) continue;
    const added = after.RETAINED_PAY;
    if (added) gained += after.SUPPORT_M;
    else lost += after.SUPPORT_M;
    const reason = added ? exclusion(before, a.summary.settings) : exclusion(after, b.summary.settings);
    changes.push({depth: after.DEPTH, support_m: after.SUPPORT_M, change: added ? "Gained" : "Lost",
      excludedIn: added ? "A" : "B", reason, before, after});
  }
  const delta = b.summary.net_pay - a.summary.net_pay;
  if (Math.abs(gained - lost - delta) > 1e-7) return null;
  const intervals = Array.from(links, ([id, targets]) =>
    !targets.size ? "A" + id + " disappeared" :
    targets.size > 1 ? "A" + id + " split into B" + [...targets].join(", B") : ""
  ).filter(Boolean);
  return {delta, gained, lost, changes, intervals};
}

export default function InterpretationLab({a, b, save, dirty}: {
  a: Snapshot | null; b: Snapshot; save: (value: Snapshot | null) => void; dirty: boolean;
}) {
  const result = useMemo(() => a && compare(a, b), [a, b.rows, b.summary]);
  const metrics = (s: Snapshot["summary"]) => ({
    "Net pay": metres(s.net_pay), "Retained gross": metres(s.gross_pay_thickness),
    "Net / gross": percent(s.net_to_gross), "Intervals": s.pay_interval_count,
    "Qualifying samples": s.raw_pay_samples, ...s.settings
  } as Record<string, string | number | null>);
  function download() {
    const payload = {version: "0.2", baseline: a?.summary, current: b.summary, ...result};
    const url = URL.createObjectURL(new Blob([JSON.stringify(payload, null, 2)], {type: "application/json"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "GeoMind-comparison.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const button = "rounded-lg border border-teal-400/40 px-3 py-2 text-teal-200 disabled:opacity-40";
  return <section id="comparison" className="mt-6 space-y-4 rounded-2xl border border-teal-400/30 bg-teal-950/30 p-5 text-left text-sm">
    <h3 className="text-xl font-semibold">Interpretation Lab</h3>
    {!a ? <>
      <p>Save this evaluation as A, then edit the settings and run again to compare B. Use Save evaluation to keep A in this browser.</p>
      <button className={button} disabled={dirty} onClick={() => save(b)}>Save baseline A</button>
    </> : <>
      <button className={button} onClick={() => save(null)}>Clear baseline</button>
      {!result ? <p>Source, depth grid or totals differ unexpectedly. Comparison unavailable.</p> : <>
        <p>Net change {metres(result.delta)} ({percent(a.summary.net_pay ? result.delta / a.summary.net_pay : null)})</p>
        <p><span className="text-emerald-300">Gained {metres(result.gained)}</span> · <span className="text-rose-300">Lost {metres(result.lost)}</span></p>
        <table className="w-full"><thead><tr><th>Metric / setting</th><th>A · Baseline</th><th>B · Last run</th></tr></thead>
          <tbody>{Object.entries(metrics(a.summary)).map(([key, value]) => {
            const next = metrics(b.summary)[key];
            return <tr key={key} className={value !== next ? "text-teal-200" : "text-gray-400"}>
              <td>{key.replaceAll("_", " ")}</td><td>{value ?? "—"}</td><td>{next ?? "—"}</td>
            </tr>;
          })}</tbody></table>
        {result.intervals.map(label => <p key={label}>{label}</p>)}
        <details><summary className="cursor-pointer">Explain changes ({result.changes.length} samples)</summary>
          <p>Depth in {b.summary.depth_unit}. Each reason describes the excluded side. Export for all measurements.</p>
          {result.changes.slice(0,100).map(c => <p key={c.depth} className="border-t border-white/10 py-2">
            {lengthLabel(c.depth,b.summary.depth_unit)} · {c.change} {metres(c.support_m)} · {c.excludedIn} · {c.reason}
          </p>)}
          {result.changes.length > 100 && <p>Showing first 100 changes.</p>}
        </details>
        <button className={button} disabled={dirty} onClick={() => window.print()}>Print comparison / Save PDF</button>{" "}
        <style>{`
          @media print {
            body:has(#comparison) *:not(:has(#comparison)):not(#comparison):not(#comparison *) {display:none!important}
            body:has(#comparison) *:has(#comparison) {display:block!important; padding:0!important; margin:0!important}
            #comparison, #comparison * {background:white!important;color:black!important;font-size:10pt}
            #comparison button, #comparison details {display:none!important}
            #comparison tr {break-inside:avoid}
            #comparison h3 {font-size:18pt}
          }
        `}</style>
        <section className="hidden print:block">
          <h4>GeoMind Energy · Comparison of candidate pay</h4>
          <p className="break-all">LAS SHA-256 {a.summary.source_sha256}</p>
          <p>Measured depths in {a.summary.depth_unit}. Support in metres. Review assumptions before operational use.</p>
          <table className="w-full"><thead><tr><th>Depth</th><th>Change</th><th>Support</th><th>Excluded in</th><th>Reason</th></tr></thead>
            <tbody>{result.changes.map(c=><tr key={c.depth}><td>{c.depth}</td><td>{c.change}</td><td>{metres(c.support_m)}</td><td>{c.excludedIn}</td><td>{c.reason}</td></tr>)}</tbody>
          </table>
        </section>
        <button disabled={dirty} className={button} onClick={download}>Export comparison JSON</button>
      </>}
    </>}
  </section>;
}
