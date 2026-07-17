# Payer Claims Analytics Portfolio Project

Claims → PostgreSQL → SQL → HEDIS → Risk Stratification

Built as Project 4 in a three-project portfolio spanning EHR/provider data
(Project 3), payer/claims data (this project), and credentialed real clinical
data (Project 5, MIMIC-IV).

See `notes/00_project_overview.md` to start.

## Setup (Part 1)

```bash
cp .env.example .env          # fill in a local password
docker compose up -d          # start Postgres
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python scripts/test_connection.py   # should print "✅ Connected successfully."
```

Then download SynPUF Sample 1 into `data/raw/` — see
`notes/01_synpuf_overview_and_download.md` for exact files, and
`notes/02_environment_setup.md` for the reasoning behind these setup choices.

## Structure

```
payer-claims-portfolio/
├── notes/          # Day-by-day teaching notes — the "why," not just the "what"
├── data/
│   ├── raw/        # Downloaded SynPUF CSVs (not tracked in git — see data/raw/README)
│   └── processed/  # Any cleaned/derived extracts
├── sql/            # DDL, HEDIS measure queries, risk stratification queries
├── scripts/        # Python ETL/loading scripts only — analysis stays in SQL
└── docs/           # Final write-up, ERD, business case doc
```
