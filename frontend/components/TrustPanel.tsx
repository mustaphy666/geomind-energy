"use client";

import { LIGHTS, ORDER, type TrustResult } from "@/lib/trust";

const LOG_NAMES: Record<string, string> = {
  RHOB: "density", NPHI: "neutron", DTC: "sonic", RDEP: "resistivity", PEF: "photoelectric",
};
const pct = (v: number) => `${Math.round(v * 100)}%`;

export default function TrustPanel({ result }: { result: TrustResult }) {
  const review = result.intervals.filter((i) => i.light !== "green")
    .sort((a, b) => b.thickness_m - a.thickness_m).slice(0, 8);
  return (
    <section aria-label="Lithology trust check" className="rounded-2xl border border-white/10 bg-white/5 p-5">
      <h2 className="text-lg font-semibold">Can I trust the rock prediction?</h2>
      <p className="mt-1 text-sm text-slate-300">Where the rock model is reliable on this well, and where it is guessing.</p>
      <dl className="mt-4 grid gap-3 sm:grid-cols-3">
        {ORDER.map((l) => (
          <div key={l} className="rounded-xl border border-white/10 bg-black/20 p-4">
            <dt className="flex items-center gap-2 text-sm">
              <span aria-hidden className="h-3 w-3 rounded-full" style={{ background: LIGHTS[l].color }} />{LIGHTS[l].label}
            </dt>
            <dd className="mt-1 text-xl font-semibold">{pct(result.shares[l])} <span className="text-sm font-normal text-slate-300">of this well</span></dd>
            <dd className="mt-1 text-xs text-slate-400">
              {result.validation[l] === null ? "Too few cases to test" : `Correct ${pct(result.validation[l])} of the time in testing`}
            </dd>
          </div>
        ))}
      </dl>
      {result.tested_without.length > 0 && (
        <p className="mt-3 text-sm text-slate-300">
          The testing figures are for wells without {result.tested_without.map((c) => LOG_NAMES[c] ?? c).join(" and ")} logs, like this one.
        </p>
      )}
      <details className="mt-4">
        <summary className="cursor-pointer text-sm text-teal-200">Thickest zones to review ({review.length})</summary>
        <div className="mt-3 overflow-x-auto">
          <table aria-label="Zones to review" className="w-full min-w-[560px] text-left text-sm">
            <thead className="text-xs text-slate-400">
              <tr>{["Depth", "Thickness", "Model says", "Why flagged"].map((h) => <th key={h} className="pb-2 pr-4 font-normal">{h}</th>)}</tr>
            </thead>
            <tbody>
              {review.map((i) => (
                <tr key={i.top} className="border-t border-white/10">
                  <td className="whitespace-nowrap py-2 pr-4">
                    <span aria-hidden className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ background: LIGHTS[i.light].color }} />
                    {i.top.toFixed(1)}–{i.base.toFixed(1)} {result.depth_unit}
                  </td>
                  <td className="whitespace-nowrap py-2 pr-4">{i.thickness_m.toFixed(1)} m</td>
                  <td className="py-2 pr-4">{i.predicted}</td>
                  <td className="py-2 text-slate-300">{i.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <ul className="mt-4 space-y-1 text-xs text-slate-400">{result.notes.map((n) => <li key={n}>{n}</li>)}</ul>
    </section>
  );
}
