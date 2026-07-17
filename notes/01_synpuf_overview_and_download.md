# CMS DE-SynPUF: What It Is, What's In It, How to Get It

## What it is

The **CMS 2008-2010 Data Entrepreneurs' Synthetic Public Use File (DE-SynPUF)**
is CMS's synthetic version of real Medicare fee-for-service claims data. CMS
built it so developers and researchers could practice on data that has the
*exact same structure and variable names* as real CMS claims data, without
any beneficiary re-identification risk — because none of the "people" in it
are real.

Clinically useful framing for your notes: this is what you'd get if a payer
handed you a **claims warehouse extract**, not an EHR extract. No vitals, no
notes, no labs — just: who was billed, for what, by whom, how much, and when.

**Source:** derived from a 5% random sample of real 2008 Medicare beneficiaries,
then synthesized (values perturbed/resampled) so no real beneficiary's actual
record can be reconstructed. CMS is explicit that DE-SynPUF has *no inferential
research validity* — you cannot draw real epidemiological conclusions from it.
That's fine for us; we're building engineering/analytics muscle, not publishing
findings.

## What's inside — five file types (this is the key structural fact)

Unlike Project 3's single flat table (one row = one encounter), SynPUF is
**five separate file types that must be linked** on a common beneficiary key,
`DESYNPUF_ID`. This linking requirement *is the point* — it's why this project
needs a real relational database instead of a single pandas DataFrame.

| File type | Grain | What it represents |
|---|---|---|
| **Beneficiary Summary** | 1 row per beneficiary per year | Demographics, chronic condition flags (12 conditions — diabetes, CHF, COPD, etc.), Part A/B/D coverage months, reimbursement totals |
| **Inpatient Claims** | 1 row per inpatient claim | Hospital admissions — admit/discharge dates, diagnosis codes (up to 10), procedure codes, DRG, provider, reimbursement |
| **Outpatient Claims** | 1 row per outpatient claim | Outpatient facility visits — diagnosis/procedure codes, provider, reimbursement |
| **Carrier Claims** | 1 row per carrier claim | Physician/professional services — think office visits, procedures billed by an individual clinician (this is the messiest, widest file — many line-item columns) |
| **Prescription Drug Events (PDE)** | 1 row per drug fill | Part D pharmacy claims — drug code, days supply, cost |

This mirrors real payer claims warehouses almost exactly: **member summary
table + one fact table per claim type**, joined on a member key. That's a
star-schema-ish shape, which is exactly what you want to be able to talk
about in a payer analytics interview.

### Beneficiary Summary — the 12 chronic condition flags (important for later)

The Beneficiary Summary file includes binary flags for 12 CMS chronic
conditions (e.g., diabetes, CHF, COPD, cancer, depression, ischemic heart
disease, osteoporosis, RA/OA, stroke, chronic kidney disease, Alzheimer's).
**These flags are your starting point for risk stratification in Phase 6** —
they're a simplified stand-in for the HCC (Hierarchical Condition Category)
logic real risk adjustment models use. Flag this now so it doesn't feel like
a random detour later — the data was practically designed for this.

### Sampling structure

CMS didn't release one giant file. They split the ~2.3 million synthetic
beneficiaries into **20 samples** (each ~1/20th of the population), and for
each sample released all 5 file types, each spanning 2008-2010. Critically:
**all of a given beneficiary's claims live in the same sample number** — so
you never need to reassemble a person across samples.

**Practical implication for us:** we do not need all 20 samples. One sample
(Sample 1, ~115,000 beneficiaries) is already larger than Project 3's dataset
and plenty for schema design, member attribution, and measure construction.
Grabbing more later is trivial since the structure is identical.

## How to download it

1. Go to the CMS DE-SynPUF landing page:
   https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files/cms-2008-2010-data-entrepreneurs-synthetic-public-use-file-de-synpuf
2. This page links out to per-sample download pages (e.g., "DE1.0 Sample 1").
   Each sample page has separate ZIP downloads for each file type/year, e.g.:
   - `DE1_0_2008_Beneficiary_Summary_File_Sample_1.zip`
   - `DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.zip`
   - `DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.zip`
   - `DE1_0_2008_to_2010_Carrier_Claims_Sample_1A.zip` / `1B.zip` (carrier is
     split into parts because it's wide/large)
   - `DE1_0_2008_to_2010_Prescription_Drug_Events_Sample_1.zip`
   - There are also separate Beneficiary Summary files for 2009 and 2010 —
     grab all three years if you want to track condition changes over time.
3. No registration, license click-through, or DUA is required — these are
   public-domain synthetic files, unlike the real Limited Data Sets they mimic.
4. Extract into `data/raw/` in this project (already scaffolded).
5. Also grab the **Data User Guide (DUG)** and **Codebook** PDFs from the same
   page — you'll want the codebook open in a tab the entire time you write
   your DDL, since diagnosis/procedure code columns aren't self-explanatory.

**A note on file size:** Sample 1's Carrier Claims files alone run into the
hundreds of MB uncompressed. Don't `pd.read_csv()` the whole thing out of
habit — this is exactly the kind of volume where loading straight into
Postgres with `COPY` (rather than round-tripping through pandas) is the
right call, and being able to explain *why* you made that choice is itself
an interview-relevant signal.

## What I'd do next

Once you've pulled Sample 1 down, next session we design the PostgreSQL
schema — this is where we make real decisions (surrogate vs. natural keys,
how to handle the up-to-10 diagnosis code columns in Inpatient/Outpatient,
whether to normalize diagnosis codes into their own table). That decision
list is exactly the kind of thing a claims-side technical screen probes for,
so we'll go slow on it.
