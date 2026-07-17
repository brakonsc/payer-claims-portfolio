# Project 4: Claims Analytics & Risk Stratification (Payer-Side)

## Why this project exists (the narrative you'll tell in interviews)

Project 3 proved you can work with **EHR-style clinical data** (encounter-level,
one row per hospital stay) and build an ML model a care manager could act on.

This project proves the other half of the industry: **claims data**. Payers
(Optum, Humana, Elevance) don't see clinical notes or vitals — they see a
longitudinal stream of billed events per member, across inpatient, outpatient,
carrier (professional/physician), and pharmacy claims. That's a fundamentally
different data shape, and it's the shape HEDIS, risk adjustment (HCC/RAF),
and value-based contracts run on.

**The pitch you're building toward:** "I can model a single admission for a
care manager (Project 3), and I can also model a *member's* full claims
history over time to flag risk and construct the quality measures a payer's
actuarial and quality teams live inside (Project 4)."

## What this project demonstrates

| Skill | Where it shows up |
|---|---|
| Claims data fluency (837/835-adjacent structures) | Inpatient/Outpatient/Carrier/Part D claim tables |
| Relational database design | Normalized PostgreSQL schema, not flat CSVs |
| Production SQL | Window functions, CTEs, joins across claim types |
| Member attribution | Assigning members to a PCP/plan based on claims patterns |
| HEDIS measure construction | Building 1-2 measures from raw claims (numerator/denominator logic) |
| Risk stratification | HCC-style chronic condition flagging + a simple risk score |

## Tech stack for this project

- **PostgreSQL** (not SQLite — payer-side roles expect Postgres/Snowflake/Redshift fluency)
- **Python** only for ETL/loading, not for the analytical logic — the analysis
  itself lives in SQL, because that's the artifact a SQL screen expects to see.
- **CMS DE-SynPUF** as the source data (synthetic Medicare claims, 2008-2010)

## Project phases

1. **Data acquisition & understanding** ← you are here
2. Database design (ERD, DDL, normalization decisions)
3. ETL — load raw SynPUF CSVs into PostgreSQL
4. Member attribution logic
5. HEDIS measure construction (pick 1-2, build correctly rather than 5 shallowly)
6. Risk stratification (chronic condition flags → simple risk score)
7. Write-up: business case framed for a VBC (value-based care) audience

## A note on why SynPUF specifically (not the diabetes EHR data again)

SynPUF is **CMS's own synthetic claims data**, built explicitly so people can
practice on realistic Medicare claims structures before ever touching real
data under a Data Use Agreement. That's actually a good talking point: it
shows you understand *why* synthetic/DUA-gated data exists in this industry
(re-identification risk under HIPAA) and that you're building toward the
credentialed access (MIMIC-IV in Project 5, or a real payer DUA on the job)
the right way — starting with public synthetic data, not scraping something
you shouldn't.
