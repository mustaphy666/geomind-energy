"use client";

import { useState } from "react";
import { percent } from "@/lib/measurements";
import { judgeIntervals, LIGHTS, type TrustResult } from "@/lib/trust";

export default function IntervalTable({ result, trust, trustError }: {
  result: any; trust: TrustResult | null; trustError: string;
}) {
  const [showAll, setShowAll] = useState(false);
  const all = judgeIntervals(result, trust, trustError);
  const pay = all.filter((i) => i.kind === "pay");
  const others = all.length - pay.length;
  const rows = showAll ? all : pay;
  return (
    <section id="intervals" className="scroll-mt-28 rounded-2xl border border-white/10 bg-white/5 p-5">
      <h2 className="text-lg font-semibold">Intervals</h2>
      <p className="mt-1 text-sm text-slate-300">Possible pay from top to bottom, and whether to believe it.</p>
      {rows.length === 0 ? <p className="mt-4 text-sm">No interval passes the pay cutoffs.</p> : (
        <div className="mt-4 overflow-x-auto">
          <table aria-label="Intervals" className="w-full min-w-[860px] text-left text-sm">
            <thead className="text-xs text-slate-400">
              <tr>{["Result", "Top", "Base", "Gross", "Net pay", "Porosity", "Sw", "Vsh", "Quality"].map((h) => (
                <th key={h} className="pb-2 pr-4 font-normal">{h}</th>))}</tr>
            </thead>
            <tbody>
              {rows.map((i) => (
                <tr key={`${i.kind}-${i.top}`} data-kind={i.kind} className="border-t border-white/10 align-top">
                  <td className="py-3 pr-4">
                    <span className="flex gap-2">
                      <span aria-hidden className="mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ background: i.light ? LIGHTS[i.light].color : "#64748b" }} />
                      <span><span className={i.kind === "pay" ? "font-medium" : "text-slate-300"}>{i.verdict}</span>
                        <span className="block text-xs text-slate-400">{i.detail}</span></span>
                    </span>
                  </td>
                  <td className="whitespace-nowrap py-3 pr-4">{i.top.toFixed(1)} {i.depth_unit}</td>
                  <td className="whitespace-nowrap py-3 pr-4">{i.base.toFixed(1)} {i.depth_unit}</td>
                  <td className="whitespace-nowrap py-3 pr-4">{i.gross_thickness.toFixed(1)} m</td>
                  <td className="whitespace-nowrap py-3 pr-4 font-medium">{i.kind === "pay" ? `${i.net_pay.toFixed(1)} m` : "–"}</td>
                  <td className="py-3 pr-4">{percent(i.average_porosity)}</td>
                  <td className="py-3 pr-4">{percent(i.average_sw)}</td>
                  <td className="py-3 pr-4">{percent(i.average_vsh)}</td>
                  <td className="py-3">{i.quality == null ? "–" : `${Math.round(i.quality)}/100`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {others > 0 && (
        <button className="mt-3 text-sm text-teal-200 underline underline-offset-4" aria-expanded={showAll} onClick={() => setShowAll(!showAll)}>
          {showAll ? "Hide" : "Show"} reservoir rock without pay ({others})
        </button>
      )}
      <p className="mt-3 text-xs text-slate-400">Quality scores porosity, water saturation, shale and thickness for the whole reservoir interval. It does not include trust.</p>
    </section>
  );
}
