# 🌍 GeoMind Energy
## AI-Assisted Formation Evaluation Platform for Petroleum Geoscience

GeoMind Energy is an AI-assisted formation evaluation platform designed to support petroleum geoscientists and petrophysicists in the analysis and interpretation of well-log data.

The platform combines deterministic petrophysical calculations with Generative AI to create an end-to-end workflow for well-log analysis, reservoir evaluation, candidate pay-zone identification, AI-assisted interpretation, and automated technical reporting.

> **GeoMind Energy is a decision-support and analytical prototype. It does not replace professional geological, petrophysical, or petroleum-engineering judgment.**

---

## 🚀 Overview

Formation evaluation requires the integration of multiple measurements to understand subsurface formations, evaluate reservoir quality, and identify intervals that may warrant further investigation.

GeoMind Energy brings several of these processes into a single application. The platform accepts well-log data in LAS format and processes the available information through a structured formation-evaluation workflow.

The system performs data-quality assessment, petrophysical evaluation, reservoir characterization, interval analysis, candidate pay identification, and reservoir-quality scoring. The calculated results are then passed to an AI layer that assists with technical interpretation and report generation.

The project combines:
- Petroleum Geoscience
- Petrophysics
- Data Science
- Artificial Intelligence
- Machine Learning
- Software Engineering
- Energy Technology

---

## 🎯 Problem Statement

Traditional formation evaluation often requires analysts to move between multiple tools and workflows for data preparation, petrophysical calculations, interval interpretation, and reporting.

GeoMind Energy explores how these processes can be brought together into a unified application while maintaining a clear distinction between quantitative calculations and AI-generated interpretation.

The goal is not to replace the petroleum geoscientist. Instead, the goal is to provide an **AI-assisted workflow that reduces repetitive analysis and reporting tasks while keeping the underlying calculations traceable.**

---

## 🧠 What GeoMind Energy Does

The current system provides an end-to-end workflow:

```text
LAS Well-Log Data
        │
        ▼
Data Ingestion
        │
        ▼
Data Quality Assessment
        │
        ▼
Petrophysical Evaluation
        │
        ▼
Reservoir Zonation
        │
        ▼
Reservoir Quality Assessment
        │
        ▼
Candidate Pay Identification
        │
        ▼
Interval / Reservoir Scoring
        │
        ▼
AI-Assisted Interpretation
        │
        ▼
Technical Formation Evaluation Report
```

---

**Status:** Active Portfolio Project

---

## Table of Contents

- [Overview](#-overview)
- [Problem Statement](#-problem-statement)
- [What GeoMind Energy Does](#-what-geomind-energy-does)
- [Core Features](#core-features)
- [Net-Pay Uncertainty](#net-pay-uncertainty-monte-carlo)
- [Lithology Trust Check](#lithology-trust-check)
- [AI-Assisted Formation Interpretation](#ai-assisted-formation-interpretation)
- [Formation Evaluation Workflow](#formation-evaluation-workflow)
- [Automated Technical Reporting](#automated-technical-reporting)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Example Use Case](#example-use-case)
- [Design Philosophy](#design-philosophy)
- [Why This Project Matters](#why-this-project-matters)
- [Limitations](#limitations)
- [Future Development](#future-development)

---

## Core Features

### 1. LAS Well-Log Data Ingestion
Accepts LAS-format well-log files and extracts available well-log curves for downstream formation evaluation. Built to handle real-world datasets where curve availability and data quality vary.

### 2. Data Quality Assessment
Examines the supplied well-log data prior to evaluation. Beyond curve completeness it checks physical plausibility (null sentinels, unit errors), constant curves, and spikes, and caps the overall status when a required curve is missing or the data look wrong, so a complete-but-bad log is never rated excellent.

### 3. Petrophysical Evaluation
Processes calculated petrophysical parameters, including:
- Shale volume
- Porosity
- Water saturation
- Reservoir quality indicators
- Candidate pay criteria

These parameters are evaluated together rather than relying on any single measurement.

### 4. Reservoir Zonation
Divides the well into interpreted reservoir and non-reservoir intervals based on the available petrophysical data, providing a structured view of how properties vary with depth.

### 5. Reservoir Quality Assessment
Assesses the relative quality of interpreted reservoir intervals, identifying more favorable characteristics while preserving the distinction between calculated results and interpretation.

### 6. Candidate Pay-Zone Identification
Flags intervals satisfying the implemented petrophysical criteria for candidate pay. **A candidate pay interval does not constitute confirmation of hydrocarbons, commercial reserves, or economic productivity.**

### 7. Reservoir / Interval Scoring
Provides interval-level scoring so interpreted zones can be compared and ranked by their calculated characteristics.

---

## Net-Pay Uncertainty (Monte Carlo)

A single net-pay number hides how much it depends on inputs nobody knows exactly. GeoMind repeats the **same deterministic workflow** hundreds of times, drawing Rw, the Archie exponents (m, n), the GR clean and shale endpoints, and matrix density from triangular ranges around your base values. Cutoffs stay fixed because they are decisions, not measurements.

`POST /petrophysics/uncertainty/{well_id}` accepts the usual petrophysics settings plus `draws` (10 to 1000), `seed`, and optional `ranges`, and returns:

- Net-pay P10 / P50 / P90, mean, min, max, and the base case
- Per-interval net-pay spread and the probability each interval holds any pay
- Per-sample pay probability along depth (ready to plot beside the log)
- Rank-correlation sensitivity, showing which parameter moves the answer most
- A fixed seed, so every run is reproducible

Example on the bundled **synthetic** Demo01 well (illustrative, not field data): base net pay 6 m, P10 3 m, P50 6 m, P90 6 m. The second interval survives in about 88% of draws, and the Archie cementation exponent `m` dominates the spread. A single deterministic run would have reported only "6 m".

The spread reflects the declared ranges only. It does not capture model error, borehole effects, or geological heterogeneity, and a probability here refers to the candidate-pay criteria, never to hydrocarbon presence.

---

### Salt and coal

Salt and coal have low density, so simple cutoffs mistake them for porous, oil-bearing rock. GeoMind recognises them from density, sonic, neutron and gamma ray, leaves them out of pay, and says so. On well 17/11-1 this removed 77 m of salt from the evaluation. Possible pay that falls in a red trust zone stays in the table, marked "Looks like pay, but don't trust it".

## Lithology Trust Check

A lithology model always gives an answer, even when it is guessing. This check marks each part of a well:

- **Trust (green):** similar calls were usually right.
- **Check (yellow):** a geologist should review the call.
- **Don't trust (red):** the logs look unlike the training wells, too few logs are present, or the model is usually wrong on calls like this.

The model was trained on 118 Norwegian North Sea wells (FORCE 2020). Tested on wells kept out of training, its predictions were right 91% of the time in green, 70% in yellow and 49% in red. Halite was never taught to the model, and all of it came out red. Gamma ray is judged against each well's own shale level. When logs are missing, the app shows the accuracy measured with those logs hidden: without resistivity and photoelectric logs, green falls to 86%.

On 10 Dutch North Sea wells with matching rock labels and no resistivity log, green zones were right 97% of the time. Most of them were shale, and near-equivalent rock names such as chalk and limestone counted as correct. The gamma ray change was prompted by errors seen in these wells, so they are not a fully independent test of it.

Limits: it has not been tested outside the North Sea. Sandstone is often missed when its gamma ray is close to shale, and tuff is usually called shale. In testing, 5 of 116 wells had green zones that were right less than 70% of the time, and the whole-well warning caught 10 of the 15 worst wells. It needs gamma ray, and logs sampled every 0.31 m or finer.

`POST /petrophysics/trust/{well_id}` returns the intervals, reasons and warnings. The demo log `backend/tests/fixtures/FORCE_17_11-1_salt.las` is a slice of the FORCE 2020 dataset (Bormann et al., 2020, doi:10.5281/zenodo.4351156) and contains data under the Norwegian Licence for Open Government Data (NLOD) 2.0.

---

## AI-Assisted Formation Interpretation

Generative AI (Google Gemini) is integrated for **interpretation and communication**, not primary quantitative calculation. Quantitative results are always generated by the deterministic analytical workflow first.

```
Well-Log Data
      │
      ▼
Deterministic Calculations
      │
      ▼
Calculated Petrophysical Results
      │
      ▼
Structured Formation Summary
      │
      ▼
Gemini AI
      │
      ▼
Technical Interpretation
      │
      ▼
Automated Report
```

The AI layer is explicitly instructed to:
- Use only the supplied calculated information
- Avoid inventing measurements
- Avoid unsupported geological claims
- Avoid claiming hydrocarbon confirmation
- Distinguish calculated results from interpretation
- Communicate uncertainty and limitations

---

## Formation Evaluation Workflow

| Step | Description |
|------|-------------|
| 1. Upload | User uploads a LAS well-log file |
| 2. Data Processing | System reads and processes available well-log curves |
| 3. Data Quality | Application evaluates quality and availability of supplied data |
| 4. Petrophysical Analysis | Relevant petrophysical properties are calculated |
| 5. Reservoir Evaluation | Calculated properties used to evaluate reservoir intervals |
| 6. Pay Assessment | Intervals meeting criteria are flagged as candidate pay |
| 7. AI Interpretation | Calculated results passed to the AI layer for technical interpretation |
| 8. Reporting | Results compiled into a structured formation-evaluation report |

---

## Automated Technical Reporting

Generates structured formation-evaluation reports including:
- Data-quality assessment
- Reservoir evaluation
- Reservoir intervals
- Candidate pay intervals
- Petrophysical interpretation
- Key findings
- Uncertainties and limitations
- Recommended further evaluation

The goal is a concise technical document that supports further professional review.

---

## System Architecture

```
                         GEOMIND ENERGY
                              │
             ┌────────────────┴────────────────┐
             │                                  │
             ▼                                  ▼
        NEXT.JS FRONTEND                  FASTAPI BACKEND
             │                                  │
             │                                  ▼
             │                         LAS DATA PROCESSING
             │                                  │
             │                                  ▼
             │                       PETROPHYSICAL ENGINE
             │                                  │
             │                    ┌─────────────┼─────────────┐
             │                    │             │             │
             │                    ▼             ▼             ▼
             │               Reservoir       Pay Zone     Data Quality
             │                Zonation      Detection      Assessment
             │                    │             │             │
             │                    └─────────────┼─────────────┘
             │                                  │
             │                                  ▼
             │                         Reservoir Scoring
             │                                  │
             │                                  ▼
             │                             Gemini AI
             │                                  │
             │                                  ▼
             │                       Technical Interpretation
             │                                  │
             └──────────────────────────────────┤
                                                 ▼
                                           PDF Report
```

---

## Technology Stack

**Frontend**
- Next.js
- React
- TypeScript
- Tailwind CSS

**Backend**
- Python
- FastAPI

**Artificial Intelligence**
- Google Gemini API (Gemini Flash)

**Data Processing**
- LAS well-log data
- Python numerical processing
- Petrophysical calculations
- Reservoir interval analysis

**Vector Infrastructure**
- Qdrant

**Reporting**
- Automated PDF report generation

---

## Project Structure

```
GeoMind-AI/
│
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── services/
│   │   └── ...
│   │
│   ├── requirements.txt
│   └── ...
│
├── frontend/
│   ├── app/
│   ├── components/
│   ├── public/
│   ├── package.json
│   └── ...
│
├── .gitignore
└── README.md
```

---

## Installation

### Single-well workflow on CPU

Use Python 3.12 and Node.js 22. The offline calculations, charts and PDF export work without a Gemini key.

```sh
cd backend
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# On Linux or macOS use source .venv/bin/activate instead
python -m pip install -r requirements-core.txt
python -m uvicorn app.main:app --host 127.0.0.1
```

In a second terminal from the repository root, start the workspace.

```sh
cd frontend
npm ci
npm run dev
```

Open [the local workspace](http://localhost:3000/workspace) and follow the
[single-well walkthrough and verification guide](docs/single-well.md).
Start with the synthetic LAS fixtures. Uploaded logs persist on disk.

The larger backend/requirements.txt environment covers optional document and
AI features. AI interpretation requires explicit selection for each evaluation,
the provider SDK and GEMINI_API_KEY. External requests can incur charges.
Keep secrets out of version control.

---

## Example Use Case

1. Upload a LAS well-log file
2. Review data quality
3. Run formation evaluation
4. Examine petrophysical results
5. Review reservoir intervals
6. Review candidate pay zones
7. Request AI interpretation
8. Generate a technical report

---

## Design Philosophy

> Use deterministic computation for quantitative evaluation, and AI where it adds value through interpretation and communication.

The application does not depend on the language model to independently invent quantitative petrophysical results.

```
Calculation
     ↓
Evaluation
     ↓
Interpretation
     ↓
Communication
```

This provides a clear separation between computational analysis and generative AI.

---

## Why This Project Matters

Rather than building another general-purpose chatbot, GeoMind Energy explores how AI can be integrated into a specialized petroleum-geoscience application. It demonstrates skills across:

- Domain-specific data processing
- API development
- Frontend engineering
- Petrophysical analysis
- AI integration
- Technical reporting
- Software architecture
- Data validation
- Decision-support systems

---

## Limitations

GeoMind Energy is currently a **research and portfolio project**. Its output should **not** be interpreted as confirmation of:

- Hydrocarbon presence
- Commercial reserves
- Economic viability
- Formation productivity
- Field development potential

Professional formation evaluation may require additional information such as:

- Core analysis
- Formation pressure measurements
- Fluid samples
- Formation testing
- Additional well-log interpretation
- Geological and structural information
- Well-test data
- Production data

The quality of the final interpretation also depends on the quality, completeness, and suitability of the supplied well-log data.

---

## Future Development

- Expanded petrophysical workflows
- Additional well-log-derived parameters
- Interactive well-log visualization
- Multi-well analysis
- Cross-well reservoir comparison
- Improved candidate pay classification
- Integration of core data
- Integration of formation-pressure data
- Integration of production data
- Advanced machine-learning models for formation evaluation
- Improved AI-assisted technical interpretation
- Automated comparison of multiple wells
- Enhanced reservoir characterization

---

## Project Status

**Status:** Active Portfolio Project

The core formation-evaluation workflow, AI-assisted interpretation, and automated reporting pipeline have been implemented.

## Preview a production build

With the CPU backend running, use Node 22 in frontend. Run npm ci, npm run build and npm start. Choose **Try the demo → Run sample well**. The synthetic LAS uses the regular API with AI disabled. Expect two intervals and 6 m net pay.

Set NEXT_PUBLIC_API_URL before building the frontend (default http://localhost:8000). Set GEOMIND_FRONTEND_ORIGINS before starting FastAPI to a comma-separated list of exact browser origins (default http://localhost:3000). Use HTTPS for hosted services. These values are public configuration. Keep keys server-side.

Keep previews private until upload limits, access controls and data retention have been reviewed. CORS alone does not authenticate users.
