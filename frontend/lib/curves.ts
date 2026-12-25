export interface CurveMatch {
  label: string; curve: string | null; required: boolean; options: { curve: string; unit: string }[];
}
export type Matches = Record<string, CurveMatch>;

/** Settings that name a curve, by the log they hold. */
export const PICKS = [["GR", "gr_curve"], ["RHOB", "rhob_curve"], ["RT", "rt_curve"], ["NPHI", "nphi_curve"]] as const;

/** Curve choices for a new file, from the names the server recognised. */
export function curvePicks(info: { matches?: Matches } | null | undefined) {
  const found = (role: string) => info?.matches?.[role]?.curve ?? null;
  return { gr_curve: found("GR"), rhob_curve: found("RHOB"), rt_curve: found("RT") ?? "RT", nphi_curve: found("NPHI") };
}

/** Values GeoMind starts with. They describe no particular well. */
export const DEFAULTS = {
  gr_clean: 20, gr_shale: 120, rho_matrix: 2.65, rho_fluid: 1, rw: 0.05, a: 1, m: 2, n: 2,
  vsh_cutoff: 0.4, porosity_cutoff: 0.1, sw_cutoff: 0.6,
};
const NAMES: [string, (keyof typeof DEFAULTS)[], (s: typeof DEFAULTS) => string][] = [
  ["Rw", ["rw"], (s) => `${s.rw} ohm m`],
  ["clean and shale gamma ray", ["gr_clean", "gr_shale"], (s) => `${s.gr_clean} and ${s.gr_shale} API`],
  ["rock density", ["rho_matrix"], (s) => `${s.rho_matrix} g/cc, for sandstone`],
  ["Archie a, m, n", ["a", "m", "n"], (s) => `${s.a}, ${s.m}, ${s.n}`],
  ["cutoffs", ["vsh_cutoff", "porosity_cutoff", "sw_cutoff"],
    (s) => `Vsh ${s.vsh_cutoff}, porosity ${s.porosity_cutoff}, Sw ${s.sw_cutoff}`],
];

/** Starting values nobody has changed, such as "Rw (0.05 ohm m)". */
export function untouched(settings: Partial<typeof DEFAULTS>) {
  return NAMES.filter(([, keys]) => keys.every((k) => settings[k] === DEFAULTS[k]))
    .map(([name, , value]) => `${name} (${value(DEFAULTS)})`);
}
