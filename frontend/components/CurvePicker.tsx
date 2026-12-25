"use client";

import { PICKS, type Matches } from "@/lib/curves";

export default function CurvePicker({ matches, settings, setSettings, disabled }: {
  matches: Matches; settings: Record<string, any>; setSettings: (s: any) => void; disabled: boolean;
}) {
  const chosen = (role: string, key: string) =>
    matches[role].options.some((o) => o.curve === settings[key]) ? settings[key] as string : "";
  const missing = PICKS.filter(([role, key]) => matches[role].required && !chosen(role, key));
  const impossible = missing.filter(([role]) => matches[role].options.length === 0);

  return (
    <details open={missing.length > 0 || undefined} className="rounded-2xl border border-white/10 bg-white/5 px-5 py-4">
      <summary className="cursor-pointer text-sm">
        <span className="font-medium">Logs in this file: </span>
        {PICKS.map(([role, key]) => `${matches[role].label} ${chosen(role, key) || "not found"}`).join(" · ")}
      </summary>
      {impossible.length > 0 ? (
        <p role="alert" className="mt-3 text-sm text-amber-200">
          This file has no {impossible.map(([role]) => matches[role].label).join(" or ")} log that GeoMind can use. It needs gamma ray, density and deep resistivity.
        </p>
      ) : missing.length > 0 && (
        <p role="alert" className="mt-3 text-sm text-amber-200">
          Choose the {missing.map(([role]) => matches[role].label).join(" and ")} curve before you run.
        </p>
      )}
      <fieldset disabled={disabled} className="mt-4 grid gap-4 sm:grid-cols-2">
        {PICKS.map(([role, key]) => (
          <label key={role} className="text-sm">
            {role === "RT" ? "Resistivity curve" : `${matches[role].label[0].toUpperCase()}${matches[role].label.slice(1)} curve`}
            <select className="mt-1.5 block w-full rounded-lg bg-neutral-900 p-2.5" value={chosen(role, key)}
              onChange={(e) => setSettings({ ...settings, [key]: e.target.value || null })}>
              <option value="" disabled={matches[role].required}>{matches[role].required ? "Choose a curve" : "Not used"}</option>
              {matches[role].options.map((o) => <option key={o.curve} value={o.curve}>{o.curve}{o.unit && ` (${o.unit})`}</option>)}
            </select>
          </label>
        ))}
      </fieldset>
      <p className="mt-3 text-xs text-slate-400">
        GeoMind matches curves by name. Check them, because companies name curves differently. For resistivity, choose the deepest reading.
      </p>
    </details>
  );
}
