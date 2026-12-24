"use client";

import { useState } from "react";
import { ShieldCheck } from "lucide-react";

import { runTrustCheck } from "@/lib/api";

type Light = "green" | "yellow" | "red";
interface Interval {
  top: number; base: number; thickness_m: number; light: Light; reason: string;
  predicted: string; expected_accuracy: number | null;
}
interface TrustResult {
  shares: Record<Light, number>; validation: Record<Light, number | null>; tested_without: string[]; expected_accuracy: number;
  warnings: string[]; intervals: Interval[]; depth_unit: string; notes: string[];
  curves_used: Record<string, string>;
}

const LIGHTS: Record<Light, { label: string; color: string }> = {
  green: { label: "Trust", color: "#34d399" },
  yellow: { label: "Check", color: "#fbbf24" },
  red: { label: "Don't trust", color: "#f87171" },
};
const ORDER: Light[] = ["green", "yellow", "red"];
const LOG_NAMES: Record<string, string> = {
  RHOB: "density", NPHI: "neutron", DTC: "sonic", RDEP: "resistivity", PEF: "photoelectric",
};
const pct = (v: number) => `${Math.round(v * 100)}%`;

function Track({ intervals, unit }: { intervals: Interval[]; unit: string }) {
  const top = intervals[0].top;
  const base = intervals[intervals.length - 1].base;
  const height = 420;
  const y = (d: number) => ((d - top) / (base - top || 1)) * height;
  return (
    <figure className="shrink-0">
      <svg width={150} height={height + 16} viewBox={`-70 -8 150 ${height + 16}`} role="img"
        aria-label="Trust in the predicted rock by depth">
        {intervals.map((i, n) => (
          <rect key={n} x={0} width={70} y={y(i.top)} height={Math.max(0.6, y(i.base) - y(i.top) + 0.4)}
            fill={LIGHTS[i.light].color}>
            <title>{`${i.top.toFixed(1)}–${i.base.toFixed(1)} ${unit}: ${LIGHTS[i.light].label}. ${i.reason}.`}</title>
          </rect>
        ))}
        {[0, 0.25, 0.5, 0.75, 1].map((f) => (
          <text key={f} x={-8} y={f * height + 4} fontSize={11} textAnchor="end" fill="currentColor" opacity={0.7}>
            {(top + f * (base - top)).toFixed(0)}
          </text>
        ))}
      </svg>
      <figcaption className="mt-1 text-center text-xs text-gray-500">Depth ({unit})</figcaption>
    </figure>
  );
}

export default function TrustPanel({ wellId, rtCurve, nphiCurve }: {
  wellId: string; rtCurve?: string; nphiCurve?: string | null;
}) {
  const [result, setResult] = useState<TrustResult | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  async function run() {
    setRunning(true);
    setError("");
    setResult(null);
    try {
      setResult((await runTrustCheck(wellId, rtCurve, nphiCurve)) as TrustResult);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Trust check failed");
    } finally {
      setRunning(false);
    }
  }

  const review = result
    ? result.intervals.filter((i) => i.light !== "green").sort((a, b) => b.thickness_m - a.thickness_m).slice(0, 8)
    : [];

  return (
    <section aria-label="Lithology trust check" className="mt-6 overflow-hidden rounded-2xl border border-white/10 bg-white/5">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/10"><ShieldCheck size={18} /></div>
          <div>
            <p className="text-sm font-medium">Can I trust the rock prediction?</p>
            <p className="text-xs text-gray-500">Shows where the lithology model is reliable on this well and where it is guessing.</p>
          </div>
        </div>
        <button type="button" onClick={run} disabled={running}
          className="rounded-lg bg-white px-4 py-1.5 text-sm font-medium text-black disabled:opacity-50">
          {running ? "Checking…" : "Check trust"}
        </button>
      </div>

      {error && <p role="alert" className="px-5 py-4 text-sm text-red-400">{error}</p>}

      {result && (
        <div className="space-y-5 p-5">
          {result.warnings.map((w) => (
            <p key={w} className="rounded-lg border border-amber-400/30 bg-amber-400/10 px-3 py-2 text-sm text-amber-200">{w}</p>
          ))}
          <dl className="grid gap-3 sm:grid-cols-3">
            {ORDER.map((l) => (
              <div key={l} className="rounded-lg border border-white/10 bg-black/20 p-3">
                <dt className="flex items-center gap-2 text-sm">
                  <span className="h-3 w-3 rounded-full" style={{ background: LIGHTS[l].color }} />{LIGHTS[l].label}
                </dt>
                <dd className="mt-1 text-xl font-medium">{pct(result.shares[l])} <span className="text-sm font-normal text-gray-400">of this well</span></dd>
                <dd className="mt-1 text-xs text-gray-500">{result.validation[l] === null ? "Too few cases to test" : `Correct ${pct(result.validation[l])} of the time in testing`}</dd>
              </div>
            ))}
          </dl>
          {result.tested_without.length > 0 && (
            <p className="text-sm text-gray-400">
              These figures are for wells without {result.tested_without.map((c) => LOG_NAMES[c] ?? c).join(", ")} logs, like this one.
            </p>
          )}
          <div className="flex flex-wrap gap-8">
            <Track intervals={result.intervals} unit={result.depth_unit} />
            <div className="min-w-64 flex-1">
              <p className="mb-2 text-sm font-medium">Thickest intervals to review</p>
              {review.length === 0 ? <p className="text-sm text-gray-500">Nothing flagged.</p> : (
                <div className="overflow-x-auto">
                  <table aria-label="Intervals to review" className="w-full min-w-[540px] text-sm">
                    <thead className="text-left text-xs text-gray-500">
                      <tr>{["Depth", "Thickness", "Model says", "Why flagged"].map((h) => <th key={h} className="pb-2 pr-4 font-normal">{h}</th>)}</tr>
                    </thead>
                    <tbody>
                      {review.map((i) => (
                        <tr key={i.top} className="border-t border-white/5 align-top">
                          <td className="whitespace-nowrap py-2 pr-4">
                            <span className="mr-2 inline-block h-2.5 w-2.5 rounded-full" style={{ background: LIGHTS[i.light].color }} />
                            {i.top.toFixed(1)}–{i.base.toFixed(1)} {result.depth_unit}
                          </td>
                          <td className="whitespace-nowrap py-2 pr-4">{i.thickness_m.toFixed(1)} m</td>
                          <td className="py-2 pr-4">{i.predicted}</td>
                          <td className="py-2 text-gray-400">{i.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <ul className="mt-5 space-y-1 text-xs text-gray-500">{result.notes.map((n) => <li key={n}>{n}</li>)}</ul>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
