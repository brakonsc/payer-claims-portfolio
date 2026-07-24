# Project Status & Resume Log

## Current status: COMPLETE (as of this entry)

Full pipeline built, validated, documented, and pushed to
https://github.com/brakonsc/payer-claims-portfolio

- ETL: 5 CMS SynPUF file types + 2009/2010 Beneficiary Summary supplements
  -> 14 tables, ~36M+ rows
- 2 HEDIS-family measures (30-Day Readmission, Breast Cancer Screening),
  each with a documented investigation/fix history
- 1 clinician-designed risk stratification score, recalibrated through 3
  versions, validated against readmission twice
- Write-up (`docs/business_case.md`), ERD (`docs/erd.md`), validation
  charts (`docs/figures/`)

## How to resume this project later

1. Open the repo folder in VS Code: `payer-claims-portfolio/`
2. Start Docker Desktop, then: `docker compose up -d`
3. Activate the venv: `source venv/Scripts/activate` (Windows/Git Bash)
4. Confirm DB connection still works: `python scripts/test_connection.py`
5. Read `notes/03_study_reference.md` first — it's the fastest way to
   re-load the technical context (commands, techniques, gotchas already
   solved) before making any change
6. For measure/score-specific context, read `notes/04_hedis_measures.md`
   or `notes/05_risk_stratification.md` depending on what you're touching

**If your local Postgres data volume was ever removed** (`docker compose
down -v`), the database will be empty on restart — re-run the DDL and load
scripts in `sql/`/`scripts/` in numeric order (01 through 09) to rebuild
everything from your already-downloaded `data/raw/` CSVs.

## Ideas for future additions (not started — log here as they occur to you)

- A third HEDIS measure with yet another SQL pattern (e.g. a medication
  adherence / PDC measure using `prescription_drug_events` — different
  shape again: ratio of days-covered over a period, not a simple flag)
- Real NDC-to-therapeutic-class crosswalk (would meaningfully fix the
  insulin undercount documented as a known limitation)
- Slice any existing measure by state/region as a first empirical look at
  geographic variation (the "location" idea raised during risk score
  design, deferred as a follow-up analysis)

## Changelog (append new entries here each time you return to this project)

| Date | What changed |
|---|---|
| (project build) | Initial build — see git log / commit history for full detail, this table starts from the first return visit |