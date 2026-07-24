# Payer Claims Analytics Portfolio Project

Claims → PostgreSQL → SQL → HEDIS → Risk Stratification

Built as Project 4 in a three-project portfolio spanning EHR/provider data
(Project 3), payer/claims data (this project), and credentialed real clinical
data (Project 5, MIMIC-IV).

**📄 Start here: [`docs/business_case.md`](docs/business_case.md)** — the
full write-up: what was built, the results, and — most importantly — the
real data issues found and fixed along the way (right-censoring bugs,
a cancer-severity miscalibration caught by clinical review, and a
quantified NDC-matching limitation).

**🗺️ Schema diagram: [`docs/erd.md`](docs/erd.md)** — entity relationship
diagram of all 13 tables (renders inline on GitHub).

## What's in this repo

- **Full ETL pipeline**: 5 CMS DE-SynPUF claims file types (Beneficiary
  Summary, Inpatient, Outpatient, Carrier, Prescription Drug Events)
  normalized into 13 PostgreSQL tables, ~36 million rows total
- **Two HEDIS-family measures**: 30-Day All-Cause Readmission and Breast
  Cancer Screening, each with documented investigation/debugging history
- **A clinician-designed risk stratification score**: an HCC/RAF-style
  claims-based risk score, built collaboratively around clinical judgment
  and validated against an independent outcome measure
- **A running technical journal** (`notes/`) written throughout the build,
  not reconstructed afterward — every design decision, bug, and fix is
  documented with its actual reasoning

## Setup

```bash
cp .env.example .env          # fill in a local password
docker compose up -d          # start Postgres
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python scripts/test_connection.py   # should print "✅ Connected successfully."
```

Then download SynPUF Sample 1 (all 5 file types, plus the 2009/2010
Beneficiary Summary files) into `data/raw/` — see
`notes/01_synpuf_overview_and_download.md` for exact files, and
`notes/02_environment_setup.md` for the reasoning behind these setup
choices.

Build order: run the DDL and load scripts in `sql/`/`scripts/` in numeric
order (01 through 09) to reproduce the full database from scratch.

## Structure

```
payer-claims-portfolio/
├── docs/
│   ├── business_case.md   # START HERE — full write-up and results
│   └── figures/           # Validation charts referenced in the write-up
├── notes/          # Running technical journal — the "why," not just the "what"
├── data/
│   ├── raw/        # Downloaded SynPUF CSVs (not tracked in git — see data/raw/README)
│   └── processed/  # Any cleaned/derived extracts
├── sql/            # DDL, HEDIS measure queries, risk stratification queries
└── scripts/        # Python ETL/loading and validation-chart scripts
```

## Notes index

| File | Covers |
|---|---|
| `00_project_overview.md` | Why this project, the three analytics lenses |
| `01_synpuf_overview_and_download.md` | SynPUF data structure and download instructions |
| `02_environment_setup.md` | Docker/Postgres/Python setup reasoning |
| `03_study_reference.md` | General SQL/Python techniques and lessons, transferable across projects |
| `04_hedis_measures.md` | Both HEDIS measures — full spec, investigations, results |
| `05_risk_stratification.md` | Risk score — full spec, clinical design process, recalibration history, validation |