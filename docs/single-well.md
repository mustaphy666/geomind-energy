# Reproduce a single-well evaluation

Use the CPU setup in the [README](../README.md). In the workspace, upload
[Demo01_m.las](../backend/tests/fixtures/Demo01_m.las) and run the evaluation
with AI unchecked. Change one setting at a time and rerun. Settings edits leave
the previous results and PDF visible with a warning until the next successful run.

| Maximum Sw | Minimum gross | Qualifying samples | Retained samples | Net pay |
| --- | --- | --- | --- | --- |
| 0.60 | 2 m | 6 | 6 | 6 m |
| 0.50 | 2 m | 4 | 3 | 3 m |
| 0.50 | 1 m | 4 | 4 | 4 m |

At the default settings the intervals cover sample centres at 1000–1002 m and
1010–1012 m. Each has 3 m of measured support. Tightening the Sw cutoff excludes
1011 and 1012 m. The isolated sample at 1010 m still qualifies, but its 1 m
support falls below the 2 m minimum. Reducing the minimum to 1 m restores it.
The [18 scenarios](../backend/tests/fixtures/scenarios.csv) use this synthetic
design. These thresholds illustrate software behaviour.

## Calculation conventions

- Supply a single LAS log with the first curve labelled DEPT, DEPTH or MD in metres
  or feet. Depths must be finite and unique. The analysis sorts depths. STEP, when
  nonzero, must agree in units with the depth curve. Otherwise spacing is inferred
  from the median positive depth difference. A lone sample requires STEP.
- Inspect the spacing, particularly on sparse or irregular logs. A jump exceeding
  1.5 times nominal spacing starts new coverage. This heuristic can miss outages
  if the header is incorrect or the inferred spacing is unrepresentative.
- Top and base describe sample centres. Explicit boundary depths in JSON extend to
  midpoints between adjacent samples, with half a nominal step at coverage ends.
  The measured-depth coordinates stay in source units. Support and thickness are
  in metres along the well path. True vertical thickness requires additional data.
- GR is assumed in API units. RHOB must be in a supported density unit. RT must
  be in ohm metres. Use a reviewed alternate resistivity curve when RT is absent.
  NPHI is optional. Recognised percentage units are divided by 100 and densities
  in kg/m³ by 1000. In the absence of a neutron curve, porosity uses density alone.
  Check curve definitions, environmental corrections and units before interpreting.
- Vsh uses linear GR endpoints. Porosity combines density and neutron by a simple
  average when both curves are selected. Saturation follows Archie. Calibrate these
  assumptions to the formation. Missing Vsh or porosity gives unclassified zones.
  Missing Sw excludes a sample from pay. An interval lacking all Sw values remains
  in the reservoir list without a quality score. Partial means use measured values.
- Raw reservoir zones use Vsh ≤ 0.45 and porosity ≥ 0.10. Pay uses the selected
  Vsh, porosity and Sw cutoffs. A zone may differ from the filtered interval list.
  PAY records qualifying samples, RETAINED_PAY marks those surviving the gross
  minimum and DEPTH_BREAK marks the first sample after a discontinuity.
- Bridging defaults to off. Enabling it requires both limits to allow an interior
  measured nonqualifying run between qualifying samples. The UI caps it at two
  samples. The API accepts max_gap_m and max_gap_samples. A depth discontinuity
  or a missing eligibility measurement interrupts coverage for that calculation.
- Gross includes measured bridged gaps. The minimum applies to gross. Net sums
  the qualifying support only. Pay-zone net-to-gross divides total net pay by
  total retained pay-zone gross. It is undefined (null) without retained gross.
  It does not measure a whole formation. Interval means weight qualifying sample
  support. Whole-log means are sample averages over finite measurements.

## Offline regression suite

From the backend directory, after installing the dependencies, run

```sh
python -m pip install -r requirements-test.txt
python -m pytest -q --disable-socket --allow-unix-socket tests
```

The API tests use in-memory HTTP and temporary storage. Optional provider
failures use stubs. The workspace CI job separately starts local FastAPI and
Next.js servers, drives Chrome on both depth units and extracts PDF text.
The browser check assumes Chrome and the Python Playwright driver are installed.
Dependency installation requires network access.

## Optional field arithmetic check

Use the two example logs from [welly at revision 6ed78b5](https://github.com/agilescientific/welly/tree/6ed78b533ac7a5878bf7fd353d2b27ce3981b96a/tutorial/data)
in a directory outside the checkout. Keep the original bytes and filenames.
The check reads local files and verifies their SHA-256 digests. It never
downloads or uploads logs to an external service.

```sh
python -m scripts.check_field_logs /path/to/logs
```

| File | Resistivity input | Neutron input | Samples | Retained intervals | Net along well |
| --- | --- | --- | ---: | ---: | ---: |
| P-129_out.LAS | RT_HRLT | NPHI_SAN | 12,718 | 3 | 8.9916 m |
| P-130_out.LAS | M2R9 | NPHI_SAN | 26,033 | 1 | 3.8000 m |

These local results use the default demonstration settings and regular logging
increments. M2R9 is a deep resistivity proxy for this exercise. It has not been
validated as true formation resistivity. Both paths use lasio for parsing.
The reference recomputes properties with scalar formulas and groups flags by
consecutive runs, independently of the application interval code. Agreement
checks implementation consistency. Geological validity, log calibration, pay
interpretation and production potential still need independent domain evidence.

## Data handling

Keep the server local. Uploaded logs persist in backend/well_logs until removed.
This pilot provides no per-user isolation or automatic retention policy. Use
synthetic or authorised data. Optional AI interpretation can send summaries
and interval information to a third party and incur charges. The core workflow
and tests operate without an API key. Document chat has separate dependencies
and is outside these tests.
