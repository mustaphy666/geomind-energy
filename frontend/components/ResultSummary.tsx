"use client";

import { Download } from "lucide-react";
import { untouched } from "@/lib/curves";
import { LIGHTS, ORDER, payByLight, type TrustResult } from "@/lib/trust";

const metres = (v: number) => `${v.toFixed(1)} m`;
const pct = (v: number) => `${Math.round(v * 100)}%`;

function Tile({ label, value, children }: { label: string; value: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-xl border border-white/10 bg-black/20 p-4">
      <dt className="text-sm text-slate-300">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold">{value}</dd>
      {children && <dd className="mt-1 text-sm text-slate-300">{children}</dd>}
    </div>
  );
}

export default function ResultSummary({ result, trust, trustError, onDownloadPDF }: {
  result: any; trust: TrustResult | null; trustError: string; onDownloadPDF: () => void;
}) {
  const { summary, data_quality: quality } = result;
  const pay = trust ? payByLight(result.data, trust) : null;
  const excluded: { mineral: string; thickness_m: number }[] = summary.excluded ?? [];
  const minerals = [...new Set(excluded.map((i) => i.mineral))];
  const starting = untouched(summary.settings ?? {});
  const missing: string[] = quality?.missing_curves ?? [];
  const issues: string[] = (quality?.issues ?? [])
    .filter((i: { curve: string }) => !missing.includes(i.curve)).map((i: { message: string }) => i.message);

  const notes = [
    pay && pay.red > 0 && `${metres(pay.red)} of the possible pay should not be relied on without another check.`,
    ...minerals.map((m) => `${m} found: ${metres(excluded.filter((i) => i.mineral === m).reduce((s, i) => s + i.thickness_m, 0))}. Left out of pay, because low density makes it look like porous rock.`),
    ...(trust?.warnings ?? []).filter((w) => !w.startsWith("Missing logs")),
    missing.length > 0 && `Missing logs: ${missing.join(", ")}.`,
    ...issues,
    summary.unassessed_sw_samples > 0 && `Sw unavailable for ${summary.unassessed_sw_samples} samples. These are excluded from pay.`,
    ...(summary.read_notes ?? []),
    trustError && `Trust check not available: ${trustError}`,
  ].filter(Boolean) as string[];

  return (
    <section id="summary" aria-label="Summary" className="scroll-mt-28 rounded-2xl border border-white/10 bg-white/5 p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Summary</h2>
        <button onClick={onDownloadPDF} disabled={!trust && !trustError}
          className="flex items-center gap-2 rounded-lg border border-teal-300/50 px-4 py-2 text-sm text-teal-200 disabled:opacity-50">
          <Download size={16} /> Download PDF
        </button>
      </div>
      <dl className="grid gap-3 sm:grid-cols-3">
        <Tile label="Possible net pay" value={metres(summary.net_pay)}>
          {summary.pay_interval_count === 1 ? "1 interval" : `${summary.pay_interval_count} intervals`}
        </Tile>
        <Tile label="Pay outside red zones" value={pay ? metres(pay.green + pay.yellow) : trustError ? "Not checked" : "Checking…"}>
          {pay && `${metres(pay.red)} is in red zones`}
        </Tile>
        <Tile label="Rock prediction you can trust" value={trust ? pct(trust.shares.green) : trustError ? "Not checked" : "Checking…"}>
          {trust && (
            <span className="mt-2 flex h-2.5 overflow-hidden rounded-full" role="img"
              aria-label={ORDER.map((l) => `${LIGHTS[l].label} ${pct(trust.shares[l])}`).join(", ")}>
              {ORDER.map((l) => <span key={l} style={{ width: `${trust.shares[l] * 100}%`, background: LIGHTS[l].color }} />)}
            </span>
          )}
        </Tile>
      </dl>
      {notes.length > 0 && (
        <ul className="mt-4 space-y-1.5 border-l-2 border-amber-300/60 pl-4 text-sm text-amber-100">
          {notes.map((n) => <li key={n}>{n}</li>)}
        </ul>
      )}
      <div className="mt-4 rounded-xl border border-white/10 bg-black/20 p-4 text-sm text-slate-300">
        <h3 className="font-medium text-white">What these results assume</h3>
        <ul className="mt-2 list-disc space-y-1.5 pl-5">
          {starting.length > 0 && <li>General starting values, not measured in this well: {starting.join(", ")}. Different values can change the pay.</li>}
          <li>Curves used: {[["gamma ray", summary.settings?.gr_curve], ["density", summary.settings?.rhob_curve], ["resistivity", summary.settings?.rt_curve], ["neutron", summary.settings?.nphi_curve]]
            .filter(([, curve]) => curve).map(([log, curve]) => `${log} ${curve}`).join(", ")}.</li>
          <li>The rock model has only learned Norwegian North Sea wells. Elsewhere, treat its colours as unproven.</li>
        </ul>
      </div>
      {result.interpretation && !result.interpretation.startsWith("AI interpretation disabled") && (
        <div className="mt-5 border-t border-white/10 pt-4">
          <h3 className="mb-2 text-sm font-medium">AI interpretation</h3>
          <p className="whitespace-pre-wrap text-sm leading-7 text-slate-200">{result.interpretation}</p>
        </div>
      )}
      <p className="mt-4 text-xs text-slate-400">Possible pay is not proof of hydrocarbons. Have a qualified petrophysicist review it.</p>
    </section>
  );
}
