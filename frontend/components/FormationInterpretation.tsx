"use client";

import { lengthLabel, percent } from "../lib/measurements";

import {
  Sparkles,
  AlertTriangle,
} from "lucide-react";


interface FormationInterpretationProps {
  summary: any;
  interpretation: string;
}


export default function FormationInterpretation({
  summary,
  interpretation,
}: FormationInterpretationProps) {

  if (!summary) return null;


  return (
    <div className="
      mt-6
      rounded-2xl
      border
      border-white/10
      bg-white/5
      overflow-hidden
    ">

      {/* Header */}

      <div className="
        flex
        items-center
        gap-3
        border-b
        border-white/10
        px-5
        py-4
      ">

        <div className="
          flex
          h-9
          w-9
          items-center
          justify-center
          rounded-lg
          bg-white/10
        ">
          <Sparkles size={17} />
        </div>

        <div>

          <p className="text-sm font-medium">
            GeoMind Interpretation
          </p>

          <p className="text-xs text-gray-500">
            Candidate pay along the measured well path
          </p>

        </div>

      </div>


      {/* Summary */}

      <div className="
        grid
        grid-cols-2
        md:grid-cols-4
        gap-3
        p-5
      ">

        <Metric label="Avg. Vsh" value={percent(summary.average_vsh)} />
        <Metric label="Avg. porosity" value={percent(summary.average_porosity)} />
        <Metric label="Avg. Sw" value={percent(summary.average_sw)} />
        <Metric label="Retained intervals" value={String(summary.pay_interval_count)} />
        <Metric label="Cumulative net pay" value={lengthLabel(summary.net_pay, summary.thickness_unit)} />
        <Metric label="Pay-zone gross" value={lengthLabel(summary.gross_pay_thickness, summary.thickness_unit)} />
        <Metric label="Pay-zone net-to-gross" value={percent(summary.net_to_gross)} />
        <Metric label="Retained / qualifying samples" value={`${summary.pay_samples} / ${summary.raw_pay_samples}`} />
      </div>

      {summary.unassessed_sw_samples > 0 && (
        <p className="px-5 pb-4 text-sm text-amber-300">
          Sw unavailable for {summary.unassessed_sw_samples} samples. These are excluded from pay.
          {" "}{summary.unranked_reservoirs} reservoir intervals lack saturation data and remain unranked.
        </p>
      )}

      {/* Interpretation */}

      <div className="
        border-t
        border-white/10
        p-5
      ">

        <p className="
          mb-3
          text-xs
          uppercase
          tracking-wider
          text-gray-500
        ">
          Interpretation
        </p>

        <div className="
          whitespace-pre-wrap
          text-sm
          leading-7
          text-gray-300
        ">
          {interpretation}
        </div>

      </div>


      {/* Disclaimer */}

      <div className="
        flex
        gap-3
        border-t
        border-white/10
        bg-black/20
        px-5
        py-4
      ">

        <AlertTriangle
          size={15}
          className="mt-0.5 shrink-0"
        />

        <p className="text-xs leading-5 text-gray-500">
          Evaluation is based on the
          selected petrophysical assumptions
          and should be reviewed by a qualified
          petrophysicist or subsurface professional.
        </p>

      </div>

    </div>
  );
}


function Metric({
  label,
  value,
}: {
  label: string;
  value: string;
}) {

  return (
    <div className="
      rounded-xl
      border
      border-white/10
      bg-black/20
      p-4
    ">

      <p className="text-xs text-gray-500">
        {label}
      </p>

      <p className="
        mt-2
        text-lg
        font-semibold
      ">
        {value}
      </p>

    </div>
  );
}
