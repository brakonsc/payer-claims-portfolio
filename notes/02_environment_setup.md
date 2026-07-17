# Part 1: Environment Setup

## What we're setting up and why

| File | Purpose |
|---|---|
| `docker-compose.yml` | Spins up local Postgres 16 — reproducible, disposable |
| `.env.example` | Template for DB credentials; copy to `.env` (gitignored) |
| `requirements.txt` | `psycopg2-binary`, `python-dotenv`, `pandas` — ETL only |
| `.gitignore` | Excludes `.env`, raw/processed data, venv, caches |
| `scripts/test_connection.py` | Confirms the whole chain works before we build on it |

## The design decision worth understanding: Docker vs. native Postgres

**Docker Compose** (what's set up here): one command (`docker compose up -d`)
gives you a clean, disposable Postgres instance. If you botch a schema
migration mid-project, `docker compose down -v && docker compose up -d`
gives you a blank database in seconds. It's also what most data teams
actually use for local dev, so it's a reasonable thing to have on your
resume implicitly (the repo shows it).

**Tradeoff:** requires Docker Desktop/Engine installed. If you don't have it
and don't want it, a native install (Postgres.app on Mac, or `apt install
postgresql` on Linux) works identically from the project's perspective —
you'd just point `.env` at whatever host/port your native instance runs on
and skip `docker-compose.yml` entirely. Say the word if that's the route
you want instead; the schema/SQL work in later phases doesn't care which
one you picked.

## Why credentials live in `.env`, not hardcoded in scripts

This is a synthetic dataset, so there's no real HIPAA exposure here. But
**the habit is the point.** Real claims/EHR data work always involves
credentials that must never be committed to source control — hardcoding
a connection string once in a "throwaway" script is exactly how real
incidents happen. Building the `.env` + `.gitignore` habit now on low-stakes
synthetic data means it's automatic by the time you're touching anything
that matters.

## Steps to run this on your machine (in VS Code)

1. Open the `payer-claims-portfolio/` folder in VS Code.
2. Install Docker Desktop if you don't have it: https://www.docker.com/products/docker-desktop/
3. Copy the env template and fill in a real (local-only) password:
   ```bash
   cp .env.example .env
   ```
4. Start Postgres:
   ```bash
   docker compose up -d
   ```
5. Create a virtual environment and install dependencies:
   ```bash
   python -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
6. Verify the connection:
   ```bash
   python scripts/test_connection.py
   ```
   You should see `✅ Connected successfully.` and a Postgres version string.
7. Download your SynPUF Sample 1 files (per `notes/01_synpuf_overview_and_download.md`)
   into `data/raw/`.

## What comes after this

Once you confirm the connection works and the raw CSVs are sitting in
`data/raw/`, we move to Part 2: schema design — writing the DDL that turns
those five CSV file types into a normalized set of Postgres tables. That's
where the actual claims-data-modeling thinking happens, so don't rush past
this setup step — a working, reproducible environment is what lets us move
fast once we get to the interesting part.
