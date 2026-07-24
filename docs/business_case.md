# Payer Claims Analytics: From Raw CMS Claims to Risk-Adjusted Payment Insight

**A PostgreSQL/SQL portfolio project built on CMS DE-SynPUF synthetic Medicare claims data**

---

## Executive Summary

This project builds the payer-side counterpart to an earlier EHR-based
readmission model, working from raw CMS claims data through to the kind
of quality and risk-adjustment logic that determines what a Medicare
Advantage plan actually gets paid.

Starting from five separate CMS synthetic claims files, this project:

1. Designed and built a **normalized PostgreSQL schema** (13 tables, ~36
   million rows) modeling Beneficiary, Inpatient, Outpatient, Carrier
   (physician/professional), and Part D pharmacy claims
2. Constructed **two HEDIS-family quality measures** — 30-Day All-Cause
   Readmission and Breast Cancer Screening — with the numerator/
   denominator logic built and validated from first principles
3. Built a **clinician-designed, claims-based risk stratification score**
   analogous to CMS's HCC/RAF methodology, the mechanism that directly
   determines Medicare Advantage plan payout per member

Every result in this project was investigated, not just computed —
several genuine data issues were found and corrected along the way
(detailed below), and the remaining gaps to real-world benchmarks are
documented and explained rather than hidden.

---

## Why These Three Things, Together

Payer analytics work generally touches three related but distinct
questions:

| Lens | What it answers | Payment connection |
|---|---|---|
| **HEDIS / quality measures** | Did the right care happen? | Indirect — NCQA accreditation, Medicare Advantage Star Ratings, which drive CMS bonus payments |
| **Risk adjustment (HCC/RAF)** | How sick is this population? | Direct — CMS pays Medicare Advantage plans a risk-adjusted amount per member based on coded chronic conditions |
| **Cost/utilization analysis** | Who's expensive, and why? | Indirect — informs care management targeting, network strategy |

This project deliberately builds one artifact from each of the first two
lenses, using 30-Day Readmission as a bridge between them — it's a real
quality measure, one of the costliest events in the system, and directly
tied to payment via the Hospital Readmissions Reduction Program (HRRP).

---

## Data & Methodology

**Source:** CMS 2008-2010 Data Entrepreneurs' Synthetic Public Use File
(DE-SynPUF), Sample 1 — synthetic Medicare fee-for-service claims built to
mirror real claims structure without any re-identification risk.

**Schema design:** rather than loading CMS's wide, flat source files
as-is, every claim type with repeated columns (diagnosis codes, procedure
codes, HCPCS codes) was normalized into proper relational tables — one row
per code, not one row per claim with 10+ code columns. Carrier Claims in
particular required a genuine header-plus-line-item model (up to 13
distinct billed services per claim), the same shape real professional
(837P) claims take in production.

**Scale:** ~36 million rows across 13 tables, including a 4.7-million-row
Carrier Claims load that required diagnosing and fixing a real memory
bottleneck (`pandas.wide_to_long()` didn't scale — replaced with an
incremental per-line loop).

Full technical detail, including every data-quality issue found and every
design decision's rationale, lives in this repository's `notes/` folder —
written as a running technical journal throughout the build, not
reconstructed after the fact. See [`docs/erd.md`](erd.md) for the full
entity relationship diagram.

---

## Measure 1: 30-Day All-Cause Readmission

**What it measures:** of all inpatient discharges, what percentage were
followed by another inpatient admission — for any reason — within 30 days.

**Why it matters financially:** this measure sits directly inside CMS's
Hospital Readmissions Reduction Program. Hospitals with excess readmission
rates face direct Medicare payment penalties. It's simultaneously a
quality signal, a major cost driver, and a payment mechanism — which is
why it was chosen as the project's first measure.

**Result: 9.67%** readmission rate across 66,392 qualifying index
admissions.

**A real bug caught and fixed:** the first pass returned 9.62% before a
right-censoring bias was identified — discharges near the end of the
dataset's date range could have a real readmission that simply falls
outside the data window, and would be wrongly scored as "not readmitted."
Fixed by excluding discharges within 30 days of the study's last available
date from the denominator entirely.

**Validated clinically:** cross-checked the measure against chronic
condition burden. Readmission rate rose in a clean, near-monotonic
progression from **3.4% at zero chronic conditions to 23.4% at eleven** —
exactly the dose-response pattern real clinical literature shows, and
strong evidence the underlying pipeline is sound.

![Readmission validation charts](figures/readmission_validation.png)

**Illustrative financial framing:** published Medicare cost studies place
average per-hospitalization spend for a readmission-prone population in
the **$15,000-$16,000 range** (e.g. a Medicare heart-failure cohort study
published in PMC), and CMS-focused analyses put the *national* annual cost
of Medicare 30-day readmissions at roughly **$26 billion**. Applying the
lower end of that per-event range to this dataset's 6,420 captured
readmissions gives an illustrative **~$96 million** in associated
readmission spend within this 5% sample cohort.

**This figure is explicitly illustrative, not a real cost estimate** —
SynPUF is a synthetic 5% sample with no inferential research validity per
CMS's own documentation, and no cost-scaling assumptions here should be
read as representing true Medicare-wide spending. The point is
demonstrating the kind of quantification a payer's actuarial team would
pair with this measure, using externally-sourced, cited cost benchmarks
rather than an invented number.

---

## Measure 2: Breast Cancer Screening

**What it measures:** of eligible women, what percentage had a qualifying
screening mammogram in the lookback window.

**Clinical judgment applied to the spec:** built using an age band of
**40-74**, not NCQA's standard 52-74 — a deliberate deviation reflecting
rising early-onset breast cancer incidence and updated screening guidance,
made and documented explicitly rather than silently defaulting to the
textbook value.

**Why it matters financially:** HEDIS preventive-care measures like this
one feed directly into Medicare Advantage Star Ratings, which determine
CMS quality bonus payments to the plan.

**Result: 27.77%** — and getting to a trustworthy number here required
real investigative work, not just running a query once:

1. **Initial result (18.14%)** was investigated rather than accepted —
   found and fixed a right-censoring issue (same category of bug as
   Measure 1), widening the lookback to the full 3-year study window ->
   **24.36%**
2. **Checked whether HMO enrollment explained the gap** — ruled out (no
   meaningful difference between screened/unscreened groups)
3. **Checked continuous enrollment** — found a real signal (screened women
   averaged 34.9 of 36 possible Part B months vs. 31.3 for unscreened),
   implemented a continuous-enrollment eligibility requirement -> **27.77%**
4. **Investigated Medicaid dual-eligibility** as a possible factor —
   found the public SynPUF dataset simply doesn't include this field,
   documented as a known data limitation rather than skipped silently

**Honest conclusion:** the remaining gap to real-world HEDIS BCS
benchmarks (typically 60-75%+) most likely traces to CMS's own stated
caveat that DE-SynPUF "has no inferential research validity" — the
synthesis process preserves realistic file structure, not true
population-level clinical behavior. Recognizing when a result has been
fully explained versus when to stop chasing a number the data can't
honestly support was treated as its own analytical skill, not a failure
to reach a target.

---

## Risk Stratification: A Clinician-Designed HCC-Style Score

This is the piece that maps most directly to what determines Medicare
Advantage payout, and it was built collaboratively — starting from a
draft weighting scheme, then revised entirely around clinical judgment on
which conditions were under- or over-weighted, and where claims data
could (or honestly couldn't) support the level of clinical detail
initially requested.

**Structure:**
- **12 base chronic condition tiers** (weights 0.5-3.0), sourced from
  claims-derived condition flags
- **Cancer severity, 3-tier claims-based proxy** (not true AJCC staging,
  which claims data cannot reconstruct) — metastatic disease, active
  chemotherapy treatment, or unspecified, built from diagnosis-code
  patterns
- **Diabetes, insulin-treated vs. not** — insulin use as a claims-available
  proxy for more advanced/harder-to-control disease, verified against real
  NDC codes for five specific insulin products rather than guessed
- **Age band** (demographic component, mirroring real HCC models)
- **Metabolic syndrome and chronic pain/fibromyalgia** as modest additive
  signals, deliberately weighted low since both frequently co-occur with
  conditions already counted, avoiding double-counting the same
  underlying risk

**A real methodological correction, caught by clinical review:** the
first version of the cancer severity tiers produced an implausible
result — 59% of cancer patients flagged as metastatic, when metastatic
disease should be the smallest group in any real population. Investigation
found the root cause (a single incidental diagnosis code was too weak a
signal — 11.67% of beneficiaries *without* a cancer diagnosis at all still
had a "metastatic" code somewhere in 3 years of claims). Fixed by applying
a standard claims-phenotyping technique — requiring a diagnosis to appear
on 3+ distinct claims, not just once — then calibrated against SEER's
published real-world metastatic-rate benchmark (~20-25%) before locking in
the final threshold. Applied consistently across all diagnosis-based
signals in the score, not as a one-off patch.

**Validated twice:** the score was cross-checked against the independent
readmission measure both before and after this recalibration. Both times,
readmission rate rose cleanly and monotonically with risk score — from
**3.34% at the lowest decile to 25.00% at the highest** in the final
version — confirming the recalibration improved individual condition
plausibility without weakening the score's actual predictive relationship
to a real outcome.

![Risk score validation charts](figures/risk_score_validation.png)

**Illustrative payment-differential framing:** in this population, the
lowest risk decile averages a raw score of **0.74**, while the highest
robust decile (n=468) averages **18.54** — roughly a **25x** difference in
raw risk weight between a plan's lowest- and highest-risk members. Real
CMS HCC/RAF scoring converts a risk score into an actual per-member-per-month
capitated payment multiplier through a far more detailed, annually
recalibrated formula than reproduced here — but the underlying mechanism
this project demonstrates is the same one that drives it: a member's coded
condition burden translates directly into what a plan is paid to cover
their care. This 25x spread is offered as an illustration of that
mechanism's scale, not a claim about actual CMS payment multipliers.

**Documented limitation, quantified rather than hand-waved:** the insulin
match rate remained low (~1.5% of diabetics) even after adding verified
products. Rather than keep guessing individual drug names, the actual
scope of the problem was measured directly — 261,366 distinct NDC codes
appear among diabetics in this dataset alone. This reframed the issue from
"missing a few drugs" to "manual verification cannot scale to this,"
correctly pointing to the real fix (a proper NDC-to-therapeutic-class
crosswalk) as a separate, larger data-engineering task rather than
something fixable by iterating further on the same approach.

---

## What This Project Demonstrates

- **Claims data fluency** — genuine header/line-item structures, wide-to-
  long normalization, and the specific quirks of Inpatient, Outpatient,
  Carrier, and Part D claims
- **Production-grade SQL** — window functions, multi-table CTEs, indexed
  bulk lookups at multi-million-row scale
- **HEDIS measure construction** — correct numerator/denominator logic,
  built and defended from first principles rather than copied
- **Risk adjustment methodology** — a working, clinically-grounded analog
  to HCC/RAF scoring, the actual mechanism behind Medicare Advantage
  payment
- **The debugging instinct that separates an analyst from a query-writer**
  — every questionable result in this project was investigated with a
  specific, testable hypothesis, not adjusted by feel; several real issues
  were found, root-caused, fixed, and validated; and the honest limits of
  what a synthetic, 3-year, claims-only dataset can support were
  recognized and documented rather than papered over

---

## Known Limitations (Consolidated)

- Educational/portfolio scope — not a certified HEDIS or HCC
  implementation; NCQA's actual measure specs and CMS's actual HCC
  coefficients are far more detailed than reproduced here
- No Medicaid/dual-eligibility data available in the public SynPUF release
- Insulin identification covers 5 verified products; true drug-class
  coverage would require an external NDC-to-therapeutic-class crosswalk
- CMS states DE-SynPUF itself "has no inferential research validity" —
  absolute rates in this project should be read as demonstrating
  methodology, not as real-world Medicare population statistics