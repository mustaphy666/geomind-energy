"use client";

import { lengthLabel, percent, zoneLabel } from "../lib/measurements";

import { Layers3 } from "lucide-react";

interface ZoneTableProps {
  zones: any[];
}

export default function ZoneTable({
  zones,
}: ZoneTableProps) {

  if (!zones.length) {
    return null;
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

        <div className="
          flex
          items-center
          gap-3
        ">

          <Layers3 size={18} />

          <div>

            <p className="text-sm font-medium">
              Reservoir Zonation
            </p>

            <p className="text-xs text-gray-500">
              Raw classifications before gap and minimum thickness filters
            </p>

          </div>

        </div>

      </div>


      <div className="overflow-x-auto">

        <table className="w-full text-sm">

          <thead>

            <tr className="
              border-b
              border-white/10
              text-xs
              text-gray-500
            ">

              <th className="px-5 py-3 text-left">
                Zone
              </th>

              <th className="px-5 py-3 text-left">
                Top
              </th>

              <th className="px-5 py-3 text-left">
                Base
              </th>

              <th className="px-5 py-3 text-left">
                Thickness
              </th>

              <th className="px-5 py-3 text-left">
                Classification
              </th>

              <th className="px-5 py-3 text-left">
                Vsh
              </th>

              <th className="px-5 py-3 text-left">
                Phi
              </th>

              <th className="px-5 py-3 text-left">
                Sw
              </th>

            </tr>

          </thead>


          <tbody>

            {zones.map(
              (zone) => (

                <tr
                  key={zone.zone}
                  className="
                    border-b
                    border-white/5
                    last:border-0
                  "
                >

                  <td className="px-5 py-4">
                    Zone {zone.zone}
                  </td>

                  <td className="px-5 py-4">
                    {lengthLabel(zone.top, zone.depth_unit)}
                  </td>

                  <td className="px-5 py-4">
                    {lengthLabel(zone.base, zone.depth_unit)}
                  </td>

                  <td className="
                    px-5
                    py-4
                    font-medium
                  ">
                    {lengthLabel(zone.thickness, zone.thickness_unit)}
                  </td>

                  <td className="px-5 py-4">

                    {zoneLabel(zone.classification)}

                  </td>

                  <td className="px-5 py-4">
                    {percent(zone.average_vsh)}
                  </td>

                  <td className="px-5 py-4">
                    {percent(zone.average_porosity)}
                  </td>

                  <td className="px-5 py-4">
                    {percent(zone.average_sw)}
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
