"use client";

import { useRef } from "react";
import dynamic from "next/dynamic";

const Plot = dynamic(
  () => import("react-plotly.js"),
  {
    ssr: false,
  }
);

interface WellLogViewerProps {
  data: any[];
  depthUnit: string;
  baseline?: any[];
}

export default function WellLogViewer({
  data,
  depthUnit,
  baseline,
}: WellLogViewerProps) {

  const panel = useRef<HTMLDivElement>(null);
  if (!data || data.length === 0) {
    return (
      <div className="flex items-center justify-center h-[600px] text-gray-500">
        No well-log data available.
      </div>
    );
  }

  // Break every track across unlogged depth spans.
  const changes = baseline ? data.filter((r, i) =>
    baseline[i]?.DEPTH === r.DEPTH && baseline[i].RETAINED_PAY !== r.RETAINED_PAY
  ) : [];
  const rows = data.flatMap((row) => row.DEPTH_BREAK ? [null, row] : [row]);
  const depth = rows.map((row) => row?.DEPTH ?? null);
  const gr = rows.map((row) => row?.GR ?? null);
  const rt = rows.map((row) => row?.RT ?? null);
  const rhob = rows.map((row) => row?.RHOB ?? null);
  const nphi = rows.map((row) => row?.NPHI ?? null);
  const pay = rows.map((row) =>
    row == null || row.SW == null || row.VSH == null || row.POROSITY == null
      ? null : Number(row.RETAINED_PAY)
  );

  return (
    <div ref={panel} className="w-full overflow-auto rounded-2xl border border-white/10 bg-black">

      <div className="border-b border-white/10 px-5 py-4">

        <button className="float-right rounded border border-teal-300/50 px-3 py-2 text-sm text-teal-200"
          onClick={async () => {
            if (document.fullscreenElement) await document.exitFullscreen();
            else if (panel.current?.requestFullscreen) await panel.current.requestFullscreen();
            else alert("Full screen is unavailable in this browser.");
          }}>Toggle full screen</button>
        <h3 className="font-medium">
          Well Log Interpretation
        </h3>

        <p className="text-xs text-gray-500 mt-1">
          Interactive formation evaluation
        </p>

      </div>


      <div className="w-full overflow-x-auto">

        <Plot
          useResizeHandler
          data={[
            {
              x: gr,
              y: depth,
              type: "scatter",
              mode: "lines",
              name: "GR",
              xaxis: "x",
              yaxis: "y",
            },

            {
              x: rt,
              y: depth,
              type: "scatter",
              mode: "lines",
              name: "RT",
              xaxis: "x2",
              yaxis: "y",
            },

            {
              x: rhob,
              y: depth,
              type: "scatter",
              mode: "lines",
              name: "RHOB",
              xaxis: "x3",
              yaxis: "y",
            },

            {
              x: nphi,
              y: depth,
              type: "scatter",
              mode: "lines",
              name: "NPHI",
              xaxis: "x3",
              yaxis: "y",
            },

            {
              x: pay,
              y: depth,
              type: "scatter",
              mode: "lines",
              line: { shape: "vhv" },
              name: "Retained pay",
              xaxis: "x4",
              yaxis: "y",
            },
            {
              type: "scatter", mode: "markers", xaxis: "x4", yaxis: "y",
              name: "Change vs A", showlegend: changes.length > 0,
              x: changes.map(() => 0.5), y: changes.map(r => r.DEPTH),
              text: changes.map(r => r.RETAINED_PAY ? "Gained" : "Lost"),
              marker: { size: 9, color: changes.map(r => r.RETAINED_PAY ? "#34d399" : "#fb7185") },
              hovertemplate: "%{text} at %{y} " + depthUnit + "<extra></extra>",
            },
          ]}

          layout={{
            autosize: true,

            paper_bgcolor: "#0f1d21",
            plot_bgcolor: "#0f1d21",

            font: {
              color: "white",
            },

            margin: {
              l: 70,
              r: 30,
              t: 40,
              b: 50,
            },

            xaxis: {
              domain: [0, 0.22],
              title: { text: "GR" },
            },

            xaxis2: {
              domain: [0.25, 0.47],
              title: { text: "RT" },
              type: "log",
            },

            xaxis3: {
              domain: [0.50, 0.72],
              title: { text: "RHOB / NPHI" },
            },

            xaxis4: {
              domain: [0.75, 1],
              title: { text: "Retained pay" },
              range: [0, 1],
            },

            yaxis: {
              title: { text: `Depth (${depthUnit})` },
              autorange: "reversed",
            },

            showlegend: true,

            legend: {
              orientation: "h",
            },

            hovermode: "y unified",
          }}

          config={{
            responsive: true,
            displaylogo: false,
          }}

          style={{
            width: "100%", height: "80vh", minWidth: "700px",
          }}
        />

      </div>

    </div>
  );
}
