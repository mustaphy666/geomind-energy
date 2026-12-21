"use client";

import { lengthLabel, percent } from "../lib/measurements";

import {
  Layers3,
} from "lucide-react";


interface PayIntervalTableProps {
  intervals: any[];
}


export default function PayIntervalTable({
  intervals,
}: PayIntervalTableProps) {

  if (!intervals || intervals.length === 0) {

    return (
      <div className="
        mt-6
        rounded-2xl
        border
        border-white/10
        bg-white/5
        p-6
      ">

        <div className="flex items-center gap-3">

          <Layers3 size={18} />

          <div>

            <p className="text-sm font-medium">
              Potential Pay Intervals
            </p>

            <p className="text-xs text-gray-500">
              No intervals meet the current
              interpretation criteria.
            </p>

          </div>

        </div>

      </div>
    );
  }


  return (
    <div className="
      mt-6
      overflow-hidden
      rounded-2xl
      border
      border-white/10
      bg-white/5
    ">

      <div className="
        border-b
        border-white/10
        px-5
        py-4
      ">

        <div className="flex items-center gap-3">

          <Layers3 size={18} />

          <div>

            <p className="text-sm font-medium">
              Potential Pay Intervals
            </p>

            <p className="text-xs text-gray-500">
              {intervals.length} candidate
              interval
              {intervals.length !== 1
                ? "s"
                : ""}
            </p>

          </div>

        </div>

      </div>


      <div className="overflow-x-auto">

        <table aria-label="Candidate pay" className="w-full text-sm">

          <thead>

            <tr className="
              border-b
              border-white/10
              text-xs
              text-gray-500
            ">

              <th className="px-5 py-3 text-left">
                Rank
              </th>

              <th className="px-5 py-3 text-left">
                Top
              </th>

              <th className="px-5 py-3 text-left">
                Base
              </th>

              <th className="px-5 py-3 text-left">
                Gross
              </th>
              <th className="px-5 py-3 text-left">Net pay</th>
              <th className="px-5 py-3 text-left">
                Net / gross
              </th>

              <th className="px-5 py-3 text-left">
                Vsh
              </th>

              <th className="px-5 py-3 text-left">
                Porosity
              </th>

              <th className="px-5 py-3 text-left">
                Sw
              </th>

            </tr>

          </thead>


          <tbody>

            {(intervals || []).map(
              (interval, index) => (

                <tr
                  key={index}
                  className="
                    border-b
                    border-white/5
                    last:border-0
                    hover:bg-white/5
                  "
                >

                  <td className="px-5 py-4">
                    #{interval.rank}
                  </td>

                  <td className="px-5 py-4">
                    {lengthLabel(interval.top, interval.depth_unit)}
                  </td>

                  <td className="px-5 py-4">
                    {lengthLabel(interval.base, interval.depth_unit)}
                  </td>

                  <td className="
                    px-5
                    py-4
                    font-medium
                  ">
                    {lengthLabel(interval.gross_thickness, interval.thickness_unit)}
                  </td>
                  <td className="px-5 py-4">
                    {lengthLabel(interval.net_pay, interval.thickness_unit)}
                  </td>
                  <td className="px-5 py-4">
                    {percent(interval.net_to_gross)}
                  </td>

                  <td className="px-5 py-4">
                    {percent(interval.average_vsh)}
                  </td>

                  <td className="px-5 py-4">
                    {percent(interval.average_porosity)}
                  </td>

                  <td className="px-5 py-4">
                    {percent(interval.average_sw)}
                  </td>

                </tr>

              )
            )}

          </tbody>

        </table>

      </div>

    </div>
  );
}
