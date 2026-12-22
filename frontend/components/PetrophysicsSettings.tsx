"use client";

interface PetrophysicsSettingsProps {
  settings: any;
  setSettings: (settings: any) => void;
  curves: { mnemonic: string; unit: string }[];
  analyzing: boolean;
}

export default function PetrophysicsSettings({
  settings,
  setSettings,
  curves,
  analyzing,
}: PetrophysicsSettingsProps) {

  const resistivity = curves.some(c => c.mnemonic === "RT")
    ? curves.filter(c => c.mnemonic === "RT")
    : curves.filter(c => /^ohm[. *-]?m$/i.test(c.unit.trim()));
  const neutron = curves.filter(c =>
    ["%", "percent", "pu", "p.u.", "v/v", "m3/m3", "dec", "fraction", "frac", "v/v.dec"]
      .includes(c.unit.trim().toLowerCase())
  );

  function update(
    key: string,
    value: string
  ) {
    setSettings({
      ...settings,
      [key]: Number(value),
    });
  }

  return (
    <fieldset disabled={analyzing} className="rounded-2xl border border-white/10 bg-white/5 p-5">

      <div className="mb-5">
        <h3 className="font-medium">
          Formation Evaluation Settings
        </h3>

        <p className="mt-1 text-xs text-gray-500">
          Configure assumptions and interpretation cutoffs.
        </p>
      </div>


      <div className="mb-6 grid gap-3 md:grid-cols-2">
        <label className="text-sm">
          Resistivity curve (ohm m)
          <select className="mt-2 block w-full rounded-lg bg-neutral-900 p-2"
            value={settings.rt_curve}
            onChange={(e) => setSettings({...settings, rt_curve: e.target.value})}>
            {!curves.some(c => c.mnemonic === "RT") &&
              <option value="RT" disabled>Select a resistivity curve</option>}
            {resistivity.map(c => <option key={c.mnemonic} value={c.mnemonic}>{c.mnemonic} ({c.unit})</option>)}
          </select>
        </label>
        <label className="text-sm">
          Neutron porosity
          <select className="mt-2 block w-full rounded-lg bg-neutral-900 p-2"
            value={settings.nphi_curve ?? ""}
            onChange={(e) => setSettings({...settings, nphi_curve: e.target.value || null})}>
            <option value="">{curves.some(c => c.mnemonic === "NPHI") ? "NPHI (default)" : "Density only"}</option>
            {!curves.some(c => c.mnemonic === "NPHI") &&
              neutron.map(c => <option key={c.mnemonic} value={c.mnemonic}>{c.mnemonic} ({c.unit})</option>)}
          </select>
        </label>
      </div>

      <div className="mb-6 grid gap-4 text-sm sm:grid-cols-2">
        <label>Shale model
          <select className="block w-full rounded bg-neutral-900 p-2" value={settings.vsh_model ?? "linear"}
            onChange={e => setSettings({...settings, vsh_model:e.target.value})}>
            <option value="linear">Linear GR</option>
            <option value="larionov_older">Larionov · older rocks</option>
          </select>
        </label>
        <label>Saturation model
          <select className="block w-full rounded bg-neutral-900 p-2" value={settings.sw_model ?? "archie"}
            onChange={e => setSettings({...settings, sw_model:e.target.value,
              porosity_basis:e.target.value === "indonesia" ? "effective" : settings.porosity_basis})}>
            <option value="archie">Archie</option>
            <option value="indonesia">Indonesia · shaly sands</option>
          </select>
        </label>
        <label>Porosity basis
          <select className="block w-full rounded bg-neutral-900 p-2" value={settings.porosity_basis ?? "total"}
            disabled={settings.sw_model === "indonesia"}
            onChange={e => setSettings({...settings, porosity_basis:e.target.value})}>
            <option value="total">Total estimate</option>
            <option value="effective">Effective estimate</option>
          </select>
        </label>
        {settings.porosity_basis === "effective" && <label>Shale porosity (fraction)
          <input className="block w-full rounded bg-neutral-900 p-2" type="number" step="0.01" min="0" max="1"
            value={settings.phi_sh ?? ""} onChange={e => setSettings({...settings, phi_sh:e.target.value === "" ? null : Number(e.target.value)})}/>
        </label>}
        {settings.sw_model === "indonesia" && <label>Shale resistivity (ohm m)
          <input className="block w-full rounded bg-neutral-900 p-2" type="number" step="any"
            value={settings.r_sh ?? ""} onChange={e => setSettings({...settings,r_sh:e.target.value === "" ? null : Number(e.target.value)})}/>
        </label>}
        <p className="text-amber-200 sm:col-span-2">
          {settings.sw_model === "indonesia" ? "Indonesia requires local shale parameters and selects effective porosity." : "Use Archie where shale conductivity is negligible."}
          {" "}The selected porosity drives saturation, cutoffs and quality scores.
        </p>
      </div>
      {/* Gamma Ray */}

      <div className="mb-6">

        <p className="mb-3 text-xs uppercase tracking-wider text-gray-500">
          Gamma Ray
        </p>

        <div className="grid grid-cols-2 gap-3">

          <SettingInput
            label="Clean GR"
            value={settings.gr_clean}
            onChange={(value) =>
              update("gr_clean", value)
            }
          />

          <SettingInput
            label="Shale GR"
            value={settings.gr_shale}
            onChange={(value) =>
              update("gr_shale", value)
            }
          />

        </div>

      </div>


      {/* Density */}

      <div className="mb-6">

        <p className="mb-3 text-xs uppercase tracking-wider text-gray-500">
          Density
        </p>

        <div className="grid grid-cols-2 gap-3">

          <SettingInput
            label="Matrix Density"
            value={settings.rho_matrix}
            step="0.01"
            onChange={(value) =>
              update("rho_matrix", value)
            }
          />

          <SettingInput
            label="Fluid Density"
            value={settings.rho_fluid}
            step="0.01"
            onChange={(value) =>
              update("rho_fluid", value)
            }
          />

        </div>

      </div>


      {/* Archie */}

      <div className="mb-6">

        <p className="mb-3 text-xs uppercase tracking-wider text-gray-500">
          Archie Parameters
        </p>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">

          <SettingInput
            label="Rw"
            value={settings.rw}
            step="0.001"
            onChange={(value) =>
              update("rw", value)
            }
          />

          <SettingInput
            label="a"
            value={settings.a}
            step="0.1"
            onChange={(value) =>
              update("a", value)
            }
          />

          <SettingInput
            label="m"
            value={settings.m}
            step="0.1"
            onChange={(value) =>
              update("m", value)
            }
          />

          <SettingInput
            label="n"
            value={settings.n}
            step="0.1"
            onChange={(value) =>
              update("n", value)
            }
          />

        </div>

      </div>


      {/* Pay */}

      <div className="mb-6">

        <p className="mb-3 text-xs uppercase tracking-wider text-gray-500">
          Pay Cutoffs
        </p>

        <div className="grid grid-cols-3 gap-3">

          <SettingInput
            label="Max Vsh"
            value={settings.vsh_cutoff}
            step="0.01"
            onChange={(value) =>
              update("vsh_cutoff", value)
            }
          />

          <SettingInput
            label="Min Phi"
            value={settings.porosity_cutoff}
            step="0.01"
            onChange={(value) =>
              update("porosity_cutoff", value)
            }
          />

          <SettingInput
            label="Max Sw"
            value={settings.sw_cutoff}
            step="0.01"
            onChange={(value) =>
              update("sw_cutoff", value)
            }
          />

        </div>

      </div>


      <div className="mb-5 grid grid-cols-2 gap-3">
        <SettingInput label="Minimum gross (m)" value={settings.min_thickness}
          onChange={(value) => update("min_thickness", value)} />
        <SettingInput label="Max gap (m, up to 2 samples)" value={settings.max_gap_m}
          onChange={(value) => update("max_gap_m", value)} />
      </div>

      {isPrivate() ? <p>External AI is disabled in private mode.</p> : <label className="flex items-start gap-2 text-sm">
        <input className="mt-1" type="checkbox" checked={settings.include_ai}
          onChange={(e) => setSettings({...settings, include_ai: e.target.checked})} />
        Include optional AI interpretation. Sends the well ID, interval data and summary to Gemini
        and may incur charges.
      </label>}
    </fieldset>
  );
}


function SettingInput({
  label,
  value,
  step = "0.01",
  onChange,
}: {
  label: string;
  value: number;
  step?: string;
  onChange: (value: string) => void;
}) {

  return (
    <label className="block">

      <span className="mb-1 block text-xs text-gray-500">
        {label}
      </span>

      <input
        type="number"
        step={step}
        value={value}
        onChange={(e) =>
          onChange(e.target.value)
        }
        className="
          w-full
          rounded-lg
          border
          border-white/10
          bg-black/30
          px-3
          py-2
          text-sm
          outline-none
          focus:border-white/30
        "
      />

    </label>
  );
}

import { isPrivate } from "@/lib/api";
