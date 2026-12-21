export function lengthLabel(value: number | null, unit: string) {
  return value != null && Number.isFinite(value) && unit
    ? `${value.toFixed(3)} ${unit}`
    : "N/A";
}

export function percent(value: number | null) {
  return value != null && Number.isFinite(value)
    ? `${(value * 100).toFixed(1)}%`
    : "N/A";
}

export function zoneLabel(value: string) {
  if (value === "candidate_reservoir") return "Candidate reservoir";
  if (value === "non_reservoir") return "Non-reservoir";
  return "Unclassified";
}
