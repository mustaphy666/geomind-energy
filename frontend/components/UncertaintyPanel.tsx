"use client";

import { useState } from "react";
import { Activity } from "lucide-react";

import { runUncertainty } from "@/lib/api";
import { lengthLabel } from "@/lib/measurements";

interface UncertaintyPanelProps {
  wellId: string;
  settings: Record<string, unknown>;
  busy?: boolean;
  onResult?: (result: UncertaintyResult) => void;
}

export const LABELS: Record<string, string> = {
  rw: "Formation water resistivity (Rw)",
  m: "Cementation exponent (m)",
  n: "Saturation exponent (n)",
  gr_clean: "GR clean endpoint",
  gr_shale: "GR shale endpoint",
  rho_matrix: "Matrix density",
};

interface Percentiles { p10: number; p50: number; p90: number; mean: number; min: number; max: number }
interface SensitivityRow { parameter: string; rank_correlation: number }
interface IntervalRow {
  interval_id: number; top: number; base: number; base_net_pay: number;
  net_pay: Percentiles; probability_any_pay: number;
}
export interface UncertaintyResult {
  draws: number; seed: number; depth_unit: string; base_net_pay: number;
  net_pay: Percentiles; probability_any_pay: number; sensitivity: SensitivityRow[];
  intervals: IntervalRow[]; depth: number[]; sample_pay_probability: number[]; notes: string[];
}

const MAX_POINTS = 400;

function downsample(depth: number[], prob: number[]) {
  const step = Math.max(1, Math.ceil(depth.length / MAX_POINTS));
  const out: [number, number][] = [];
  for (let i = 0; i < depth.length; i += step) out.push([depth[i], prob[i]]);
  return out;
}

function ProbabilityTrack({ depth, prob, unit }: { depth: number[]; prob: number[]; unit: string }) {
  const points = downsample(depth, prob);
  if (points.length < 2) return null;
  const top = points[0][0];
  const base = points[points.length - 1][0];
  const height = 320;
  const width = 140;
  const y = (d: number) => ((d - top) / (base - top || 1)) * height;
  const x = (p: number) => p * width;
  const area =
    `M0,${y(top)} ` +
    points.map(([d, p]) => `L${x(p).toFixed(1)},${y(d).toFixed(1)}`).join(" ") +
    ` L0,${y(base)} Z`;

  return (
    <figure className="shrink-0">
      <svg
        width={width + 48}
        height={height + 24}
        viewBox={`-44 -4 ${width + 48} ${height + 24}`}
        role="img"
        aria-label="Probability that each depth sample qualifies as candidate pay"
      >
        {[0, 0.5, 1].map((p) => (
          <g key={p}>
            <line x1={x(p)} x2={x(p)} y1={0} y2={height} stroke="currentColor" opacity={0.15} />
            <text x={x(p)} y={height + 14} fontSize={10} textAnchor="middle" fill="currentColor" opacity={0.6}>
              {p}
            </text>
          </g>
        ))}
        <text x={-6} y={8} fontSize={10} textAnchor="end" fill="currentColor" opacity={0.6}>{top}</text>
        <text x={-6} y={height} fontSize={10} textAnchor="end" fill="currentColor" opacity={0.6}>{base}</text>
        <path d={area} fill="#22d3ee" fillOpacity={0.35} stroke="#22d3ee" strokeWidth={1.2} />
      </svg>
      <figcaption className="mt-1 text-center text-xs text-gray-500">
        P(pay) by depth ({unit})
      </figcaption>
    </figure>
  );
}

export default function UncertaintyPanel({ wellId, settings, busy, onResult }: UncertaintyPanelProps) {
  const [draws, setDraws] = useState(300);
  const [result, setResult] = useState<UncertaintyResult | null>(null);
  const [ranWith, setRanWith] = useState("");
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const current = JSON.stringify({ ...settings, include_ai: false });
  const stale = result !== null && ranWith !== current;

  async function run() {
    setRunning(true);
    setError("");
    try {
      const value = (await runUncertainty(wellId, settings, draws)) as UncertaintyResult;
      setResult(value);
      onResult?.(value);
      setRanWith(current);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Uncertainty analysis failed");
    } finally {
      setRunning(false);
    }
  }

  const net = result?.net_pay;
  const scaleMax = net ? Math.max(net.max, result.base_net_pay, 1e-9) : 1;
  const pos = (v: number) => `${Math.min(100, Math.max(0, (v / scaleMax) * 100))}%`;

  return (
    <section className="mt-6 rounded-2xl border border-white/10 bg-white/5 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/10">
            <Activity size={18} />
          </div>
          <div>
            <p className="text-sm font-medium">Net-Pay Uncertainty</p>
            <p className="text-xs text-gray-500">
              Monte Carlo over Rw, m, n, GR endpoints and matrix density. Cutoffs stay fixed.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <label className="text-xs text-gray-400" htmlFor="uncertainty-draws">Draws</label>
          <select
            id="uncertainty-draws"
            value={draws}
            onChange={(e) => setDraws(Number(e.target.value))}
            className="rounded-lg border border-white/10 bg-black/30 px-2 py-1.5 text-sm"
          >
            {[100, 300, 500, 1000].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
          <button
            type="button"
            onClick={run}
            disabled={running || busy}
            className="rounded-lg bg-white px-4 py-1.5 text-sm font-medium text-black disabled:opacity-50"
          >
            {running ? "Running…" : result ? "Re-run" : "Run analysis"}
          </button>
        </div>
      </div>

      {error && <p role="alert" className="whitespace-pre-line px-5 py-3 text-sm text-red-400">{error}</p>}

      {!result && !error && (
        <p className="px-5 py-6 text-sm text-gray-500">
          A single net-pay value hides how much it depends on uncertain inputs. Run the analysis to see the
          spread of outcomes when those inputs vary within plausible ranges.
        </p>
      )}

      {result && (
        <div className="space-y-6 p-5">
          {stale && (
            <p className="rounded-lg border border-amber-400/30 bg-amber-400/10 px-3 py-2 text-xs text-amber-200">
              Settings changed since this run. Re-run to refresh.
            </p>
          )}

          <div>
            <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2 text-sm">
              <span className="font-medium">Total net pay distribution</span>
              <span className="text-xs text-gray-500">
                {result.draws} draws · seed {result.seed} · P(any pay) {(result.probability_any_pay * 100).toFixed(0)}%
              </span>
            </div>
            <div className="relative h-8 rounded-lg bg-black/30" aria-hidden>
              <div
                className="absolute inset-y-1 rounded bg-cyan-400/40"
                style={{ left: pos(result.net_pay.p10), width: `calc(${pos(result.net_pay.p90)} - ${pos(result.net_pay.p10)})`, minWidth: 4 }}
              />
              <div className="absolute inset-y-0 w-0.5 bg-cyan-300" style={{ left: pos(result.net_pay.p50) }} />
              <div className="absolute inset-y-0 w-0.5 border-l border-dashed border-white" style={{ left: pos(result.base_net_pay) }} />
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              {[
                ["P10 (low)", result.net_pay.p10],
                ["P50", result.net_pay.p50],
                ["P90 (high)", result.net_pay.p90],
                ["Base case", result.base_net_pay],
              ].map(([label, value]) => (
                <div key={label as string} className="rounded-lg border border-white/10 bg-black/20 p-3">
                  <dt className="text-xs text-gray-500">{label as string}</dt>
                  <dd className="mt-1 font-medium">{lengthLabel(value as number, "m")}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div className="flex flex-wrap gap-8">
            <ProbabilityTrack depth={result.depth} prob={result.sample_pay_probability} unit={result.depth_unit} />

            <div className="min-w-64 flex-1 space-y-6">
              <div>
                <p className="mb-2 text-sm font-medium">What moves the answer</p>
                {result.sensitivity.length === 0 && (
                  <p className="text-xs text-gray-500">No parameter varied enough to rank.</p>
                )}
                <ul className="space-y-2">
                  {result.sensitivity.map((row) => (
                    <li key={row.parameter} className="text-xs">
                      <div className="mb-1 flex justify-between text-gray-300">
                        <span>{LABELS[row.parameter] ?? row.parameter}</span>
                        <span>{row.rank_correlation > 0 ? "+" : ""}{row.rank_correlation.toFixed(2)}</span>
                      </div>
                      <div className="h-1.5 rounded bg-black/30">
                        <div
                          className={`h-full rounded ${row.rank_correlation < 0 ? "bg-amber-400/70" : "bg-cyan-400/70"}`}
                          style={{ width: `${Math.min(100, Math.abs(row.rank_correlation) * 100)}%` }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
                <p className="mt-2 text-xs text-gray-500">
                  Rank correlation with total net pay. A negative sign means a higher value reduces net pay.
                </p>
              </div>

              {result.intervals.length > 0 && (
                <div>
                  <p className="mb-2 text-sm font-medium">Interval stability</p>
                  <table className="w-full text-xs">
                    <thead className="text-left text-gray-500">
                      <tr>
                        <th className="pb-1 font-normal">Interval</th>
                        <th className="pb-1 font-normal">Base</th>
                        <th className="pb-1 font-normal">P10–P90</th>
                        <th className="pb-1 text-right font-normal">Holds pay</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.intervals.map((i) => (
                        <tr key={i.interval_id} className="border-t border-white/5">
                          <td className="py-1.5">{i.top}–{i.base} {result.depth_unit}</td>
                          <td>{lengthLabel(i.base_net_pay, "m")}</td>
                          <td>{i.net_pay.p10.toFixed(1)}–{i.net_pay.p90.toFixed(1)} m</td>
                          <td className="text-right">{(i.probability_any_pay * 100).toFixed(0)}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>

          <ul className="space-y-1 text-xs text-gray-500">
            {result.notes.map((note: string) => <li key={note}>{note}</li>)}
          </ul>
        </div>
      )}
    </section>
  );
}
