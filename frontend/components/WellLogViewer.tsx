"use client";

import dynamic from "next/dynamic";
import { useMemo, useRef } from "react";

import { LIGHTS, type Light, type TrustResult } from "@/lib/trust";

const Plot = dynamic(() => import("react-plotly.js"), { ssr: false });

interface Excluded { mineral: string; top: number; base: number }

// Left and right edge of each track, as a share of the plot width.
const TRACKS = {
  gr: [0, 0.18], rt: [0.205, 0.385], nd: [0.41, 0.62], sw: [0.645, 0.82], trust: [0.845, 0.91], pay: [0.925, 0.99],
} as const;
const COLORS = { gr: "#86d39b", rt: "#f2a65a", rhob: "#ff8080", nphi: "#7cb8ff", phi: "#f4d35e", sw: "#7cb8ff", pay: "#c792ea" };
// Curves stop here, which leaves room for a second scale above paired curves.
const CEILING = 0.94;
const GRID = "rgba(255,255,255,0.09)";

function Axis(domain: readonly number[], title: string, color: string, extra: object = {}) {
  return {
    domain: [...domain], title: { text: title, font: { color, size: 13 }, standoff: 4 }, tickfont: { color, size: 11 },
    side: "top", anchor: "free", position: CEILING, gridcolor: GRID, zeroline: false, fixedrange: true, ...extra,
  };
}

export default function WellLogViewer({ data, depthUnit, baseline, trust, excluded }: {
  data: any[]; depthUnit: string; baseline?: any[]; trust: TrustResult | null; excluded: Excluded[];
}) {
  const panel = useRef<HTMLDivElement>(null);

  const { traces, shapes, annotations, grMax } = useMemo(() => {
    const changes = baseline ? data.filter((r, i) =>
      baseline[i]?.DEPTH === r.DEPTH && baseline[i].RETAINED_PAY !== r.RETAINED_PAY) : [];
    // A null row breaks every curve across an unlogged gap.
    const rows = data.flatMap((row) => row.DEPTH_BREAK ? [null, row] : [row]);
    const depth = rows.map((row) => row?.DEPTH ?? null);
    const curve = (name: string, key: string, axis: string, color: string, extra: object = {}) => ({
      x: rows.map((row) => row?.[key] ?? null), y: depth, type: "scatter", mode: "lines", name,
      xaxis: axis, yaxis: "y", line: { color, width: 1.3 }, ...extra,
    });
    const bands: object[] = [];
    const band = (track: readonly number[], top: number, base: number, color: string, opacity = 1) => bands.push({
      type: "rect", xref: "paper", yref: "y", x0: track[0], x1: track[1], y0: top, y1: base,
      fillcolor: color, opacity, line: { width: 0 }, layer: "below",
    });

    if (trust) {
      let start = trust.intervals[0], end = start;
      const flush = () => band(TRACKS.trust, start.top, end.base, LIGHTS[start.light as Light].color);
      for (const next of trust.intervals.slice(1)) {
        if (next.light !== start.light) { end = { ...end, base: next.top }; flush(); start = next; }
        end = next;
      }
      flush();
    }
    let from: any = null, last: any = null;
    for (const row of [...data, null]) {
      if (row?.RETAINED_PAY && !row.DEPTH_BREAK) from ??= row;
      else if (from) {
        band(TRACKS.pay, from.DEPTH, last.DEPTH, COLORS.pay);
        from = row?.RETAINED_PAY ? row : null;
      } else if (row?.RETAINED_PAY) from = row;
      last = row;
    }
    for (const i of excluded) band([0, TRACKS.sw[1]], i.top, i.base, "#94a3b8", 0.22);
    const label = (track: readonly number[], text: string) => ({
      xref: "paper", yref: "paper", x: (track[0] + track[1]) / 2, xanchor: "center", y: CEILING, yanchor: "bottom", yshift: 6,
      text, showarrow: false, font: { size: 13, color: "#e2e8f0" },
    });
    const thickest = [...excluded].sort((a, b) => (b.base - b.top) - (a.base - a.top)).slice(0, 2);
    const gr = data.map((r) => r.GR).filter(Number.isFinite).sort((a: number, b: number) => a - b);
    return {
      grMax: Math.max(150, gr[Math.floor(gr.length * 0.995)] ?? 0),
      shapes: bands,
      annotations: [
        label(TRACKS.trust, "Trust"), label(TRACKS.pay, "Pay"),
        ...thickest.map((i) => ({
          xref: "paper", yref: "y", x: TRACKS.gr[1] - 0.005, xanchor: "right", y: (i.top + i.base) / 2, text: i.mineral,
          showarrow: false, font: { size: 13, color: "#f1f5f9" }, bgcolor: "rgba(15,29,33,0.8)",
        })),
      ],
      traces: [
        curve("GR", "GR", "x", COLORS.gr), curve("RT", "RT", "x2", COLORS.rt),
        curve("RHOB", "RHOB", "x3", COLORS.rhob), curve("NPHI", "NPHI", "x4", COLORS.nphi, { line: { color: COLORS.nphi, width: 1.3, dash: "dot" } }),
        curve("Porosity", "POROSITY", "x5", COLORS.phi), curve("Sw", "SW", "x6", COLORS.sw),
        {
          type: "scatter", mode: "markers", xaxis: "x7", yaxis: "y", name: "Change vs A",
          x: changes.map(() => 0.5), y: changes.map((r) => r.DEPTH), text: changes.map((r) => r.RETAINED_PAY ? "Gained" : "Lost"),
          marker: { size: 9, color: changes.map((r) => r.RETAINED_PAY ? "#34d399" : "#fb7185") },
          hovertemplate: "%{text}<extra></extra>",
        },
      ],
    };
  }, [data, baseline, trust, excluded]);

  if (!data.length) return <p className="p-6 text-slate-300">No well-log data available.</p>;

  return (
    <section ref={panel} aria-label="Well logs" className="w-full overflow-auto rounded-2xl border border-white/10 bg-[#0f1d21]">
      <div className="flex flex-wrap items-start justify-between gap-3 px-5 pt-4">
        <div>
          <h2 className="text-lg font-semibold">Well logs</h2>
          <p className="mt-1 text-sm text-slate-300">Drag up or down on the plot to zoom. Double-click to reset.</p>
        </div>
        <button className="rounded-lg border border-teal-300/50 px-3 py-2 text-sm text-teal-200"
          onClick={async () => {
            if (document.fullscreenElement) await document.exitFullscreen();
            else if (panel.current?.requestFullscreen) await panel.current.requestFullscreen();
            else alert("Full screen is unavailable in this browser.");
          }}>Toggle full screen</button>
      </div>
      <div className="flex flex-wrap gap-x-5 gap-y-1 px-5 pt-3 text-sm text-slate-300">
        {(Object.keys(LIGHTS) as Light[]).map((l) => (
          <span key={l} className="flex items-center gap-2"><span aria-hidden className="h-3 w-3 rounded-sm" style={{ background: LIGHTS[l].color }} />{LIGHTS[l].label}</span>
        ))}
        <span className="flex items-center gap-2"><span aria-hidden className="h-3 w-3 rounded-sm" style={{ background: COLORS.pay }} />Possible pay</span>
        {excluded.length > 0 && <span className="flex items-center gap-2"><span aria-hidden className="h-3 w-3 rounded-sm bg-slate-500" />{[...new Set(excluded.map((i) => i.mineral))].join(" and ")}, left out</span>}
      </div>
      <Plot
        useResizeHandler
        data={traces as any}
        layout={{
          autosize: true, paper_bgcolor: "#0f1d21", plot_bgcolor: "#0f1d21", showlegend: false,
          font: { color: "#e2e8f0", family: "system-ui, Segoe UI, sans-serif" },
          margin: { l: 70, r: 20, t: 56, b: 20 }, hovermode: "y unified", dragmode: "zoom",
          hoverlabel: { bgcolor: "#152529" },
          shapes, annotations,
          xaxis: Axis(TRACKS.gr, "GR (API)", COLORS.gr, { range: [0, grMax] }),
          xaxis2: Axis(TRACKS.rt, "RT (ohm m)", COLORS.rt, { type: "log", range: [Math.log10(0.2), Math.log10(2000)], tickvals: [1, 10, 100, 1000] }),
          xaxis3: Axis(TRACKS.nd, "RHOB (g/cc)", COLORS.rhob, { range: [1.95, 2.95], tickvals: [2, 2.2, 2.4, 2.6, 2.8] }),
          xaxis4: Axis(TRACKS.nd, "NPHI (v/v)", COLORS.nphi, { range: [0.45, -0.15], tickvals: [0.4, 0.3, 0.2, 0.1, 0, -0.1], overlaying: "x3", showgrid: false, position: 1 }),
          xaxis5: Axis(TRACKS.sw, "Porosity", COLORS.phi, { range: [0.5, 0], tickvals: [0.4, 0.3, 0.2, 0.1] }),
          xaxis6: Axis(TRACKS.sw, "Sw", COLORS.sw, { range: [1, 0], tickvals: [0.8, 0.6, 0.4, 0.2], overlaying: "x5", showgrid: false, position: 1 }),
          xaxis7: { domain: [...TRACKS.pay], range: [0, 1], visible: false, fixedrange: true },
          yaxis: { title: { text: `Depth (${depthUnit})` }, autorange: "reversed", domain: [0, CEILING], gridcolor: GRID, zeroline: false },
        } as any}
        config={{ responsive: true, displaylogo: false, modeBarButtonsToRemove: ["select2d", "lasso2d", "autoScale2d"] }}
        style={{ width: "100%", height: "88vh", minHeight: "620px", minWidth: "860px" }}
      />
    </section>
  );
}
