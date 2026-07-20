# Phase 2: HEDIS Measures & Risk Stratification

## Why this phase, and the three lenses (from our discussion)

Before building anything, we drew a distinction between three related but
different things a payer analytics team might ask for:

1. **HEDIS / quality measures** — did the right care happen? Connects to
   payment indirectly, via NCQA accreditation and Medicare Advantage Star
   Ratings (which affect CMS bonus payments to the plan).
2. **Risk adjustment (HCC/RAF)** — directly determines payout. CMS pays
   Medicare Advantage plans based on a member's coded chronic conditions.
   This is what Phase 2b (risk stratification) will build, using the
   chronic condition flags already in `beneficiary_summary`.
3. **Cost/utilization driver analysis** — who's expensive and why. Uses
   the reimbursement columns directly, no HEDIS logic required.

**Order for this project:** 30-Day Readmissions first (touches all three
lenses at once — it's a real quality measure, a major cost driver, and
directly tied to payment via HRRP penalties), then broader HEDIS quality
measures, then risk stratification.

---

## Measure 1: 30-Day All-Cause Readmission (Plan All-Cause Readmissions family)

### Definition (write this BEFORE writing SQL — this is the actual skill being demonstrated)

**Denominator:** every inpatient discharge ("index admission"), EXCEPT:
- Discharges where the patient died during that stay (can't be readmitted
  after death — real CMS methodology excludes these too)

**Numerator:** of those index admissions, how many were followed by another
inpatient admission for that same patient within 30 days of discharge —
for ANY reason (all-cause, not same-diagnosis).

**Unit of analysis:** admissions, not patients. One patient with 3
admissions in a year can generate multiple index-admission/readmission
pairs.

**Rate = numerator / denominator**, typically expressed as a percentage,
and usually reported at the plan or facility level (we'll compute overall
first, then can slice by state/provider if useful).

### Key SQL technique this will require
Self-join (or window function) on `inpatient_claims`, matching each
discharge to the *next* admission date for the same `desynpuf_id`, then
filtering to admissions within 30 days of the prior discharge.

### What we're NOT doing yet
- Not excluding planned readmissions (e.g. staged surgeries) — real HEDIS
  PCR methodology has a whole exclusion list for these; we'll note this
  as a known simplification rather than pretend our first pass is
  production-complete
- Not restricting to specific plan types — SynPUF Sample 1 is our full
  population for this pass

### Result — first pass
**9.62% readmission rate** (6,420 readmissions / 66,704 index admissions)

### Known issue found after first pass: right-censoring at the end of the study window
SynPUF only contains 2008–2010. A patient discharged in, say, December
2010 could have a real readmission in January 2011 that we simply cannot
see — the data stops. Our `LEAD()` window function returns `next_admission
_date = NULL` for these cases (no later admission *exists in the file*),
which we currently score as "not readmitted." This artificially deflates
the rate. Standard fix: exclude index admissions falling in the last 30
days of the study window from the denominator entirely, since they can
never be fairly evaluated either way.
**Decision:** Fixed — excluded index admissions discharged within 30 days
of the study's last available discharge date.

**Result after fix:** 9.67% readmission rate (6,420 readmissions / 66,392
index admissions). Denominator dropped by exactly 312 admissions (the
ones falling in the excluded window); numerator (readmission count)
unchanged, since none of those excluded discharges had a captured
readmission in the first place. The rate moved only slightly (9.62% ->
9.67%) because the censored window is small relative to the full 3-year
dataset — worth being able to explain *why* the correction was small,
not just that a fix was applied.

### Visual validation
Built `scripts/explore_readmissions.py` to sanity-check the measure with
4 panels: admissions/month, days-to-readmission distribution, readmission
rate by age band, readmission rate by chronic condition count. All four
looked clinically reasonable on inspection — no unexpected gaps, dropout,
or flat/noisy patterns that would signal a logic bug.

**Strongest validation signal: dose-response by condition count.**
Readmission rate rose nearly monotonically with chronic condition burden:

| Condition count | Readmission rate |
|---|---|
| 0 | 3.4% |
| 1 | 3.1% |
| 3 | 6.0% |
| 5 | 9.3% |
| 8 | 15.4% |
| 11 | 23.4% |

This is exactly the pattern real clinical/claims literature shows, and a
near-perfect monotonic trend across the whole range is strong evidence the
full pipeline (raw CSV -> normalization -> readmission logic) is behaving
correctly — a flat or noisy result here would have meant going back to
hunt for a bug instead of moving forward. This also directly previews risk
stratification: condition count alone is already a meaningful risk signal
before building anything more sophisticated.

---

## Next up (this phase)
1. Write the SQL for this measure
2. Once validated, write up the result in business terms (what does the
   rate mean, why does it matter for HRRP/payment)
3. Move to a second HEDIS-family measure (likely a preventive screening —
   easier denominator logic, different SQL pattern: age/gender eligibility
   + presence/absence of a service)
4. Then risk stratification (HCC-style chronic condition scoring)

---

## Measure 2: Breast Cancer Screening (HEDIS BCS family)

### Definition
**Denominator:** women aged 40-74 as of the end of the measurement year
(Dec 31, 2010), alive through the measurement year.

**Note on age band — deviation from standard NCQA HEDIS BCS spec:**
NCQA's official BCS measure uses ages 52-74. We're using 40-74 instead,
per clinical judgment: rising early-onset breast cancer incidence has
shifted screening guidance (e.g. USPSTF's 2024 update lowering its
recommended starting age to 40). This is a deliberate, documented
deviation from the standard spec, not an error — worth stating explicitly
in any write-up, since a reviewer familiar with HEDIS will notice the age
band doesn't match NCQA's and should see the reasoning, not wonder if it's
a mistake.

**Population note:** this is Medicare data — most beneficiaries are 65+.
Anyone in the 40-64 slice is enrolled via disability or ESRD, not age, so
that portion of the denominator represents a smaller, clinically distinct
subgroup rather than a general population of women in their 40s-50s.
Worth keeping in mind when interpreting results by age band.

**Numerator:** at least one screening mammogram claim. **Updated after
investigation (see below): using the full 2008-2010 study period instead
of a strict 2-year window.**

**Service identification:** HCPCS `G0202` (Medicare's screening
mammography code), checked across BOTH `outpatient_hcpcs` and
`carrier_claim_line` — a mammogram could be billed through either claim
type, so the numerator needs to look in both places, not just one.

**Measurement year:** 2010 (data's last full year) for denominator age
calculation. Numerator lookback widened to the full 2008-2010 window.

### Investigation: initial 2-year window undercounted
First pass used the standard HEDIS 2-year lookback (2009-2010) and
returned an 18.14% screening rate — far below real-world HEDIS BCS
benchmarks (typically 60-75%+). Investigated rather than accepted this:

1. **Checked for missing code coverage** — searched for film-based
   mammography (CPT `76092`) alongside digital `G0202`, in case older,
   non-digital equipment was under-coded. Found ZERO `76092` claims in
   the data. Ruled out: this dataset uses digital coding exclusively.
2. **Checked distinct women screened by year** — found 11,752 distinct
   women had a `G0202` claim in **2008 alone**, which the 2009-2010
   window was excluding entirely. This is the actual cause: real
   right-censoring-style undercounting, same category of issue as the
   readmission measure's edge-of-data-window bug.

**Decision:** widened the numerator lookback to the full 2008-2010 study
period. This is a deliberate departure from strict HEDIS methodology
(which defines a single 2-year measurement window) — justified here
because our dataset only spans 3 years total, so using the full window is
the most honest way to capture biennial screening behavior without
artificially excluding real screenings that happened to fall in the
"wrong" year. A production HEDIS build against a live data warehouse
(with many years of history) would use the standard 2-year window instead.

### Known data limitation: no Medicaid dual-eligibility field
Considered checking whether dual-eligible (Medicare + Medicaid) status
explained any of the screening gap, since it's a well-documented driver of
screening disparities in real-world data. CMS's public DE-SynPUF
Beneficiary Summary file does not include a dual-eligibility indicator —
that data lives in CMS's Master Beneficiary Summary File or Medicaid
MAX/T-MSIS datasets, which are separate, more restricted products, not
part of the public SynPUF release. Documenting this as a known blind spot
rather than silently skipping the question.

### Different technique than Measure 1
Measure 1 used a time-gap window function (LEAD). This measure uses:
- Age/gender eligibility filtering for the denominator
- A service-presence lookup (does ANY claim of the right type/code exist
  in the window) rather than a sequence comparison
- A UNION across two different claim-type tables to build one combined
  "did they get screened" signal

### What we're NOT doing yet (same honesty as Measure 1)
- Using only `G0202` — a real production build would use NCQA's full BCS
  value set (multiple CPT/HCPCS codes across mammography types), not one
  code. (Checked for the film-based equivalent, CPT `76092` — zero claims
  found, so this data uses digital coding exclusively; not a gap here.)

### Continuous enrollment — implemented, not skipped
Originally deferred, then implemented after the Part B coverage
investigation (below) showed a real gap between screened and unscreened
groups. Added `beneficiary_enrollment_yearly` (separate table, 2008-2010
coverage months by year) and required **total Part B coverage >= 33 of 36
possible months** across 2008-2010 as a denominator eligibility
criterion — allows a small real-world gap (~3 months) rather than
demanding literal 100% enrollment, while excluding beneficiaries who were
only partially covered for a meaningful stretch of the study period.

### Result after continuous enrollment fix
27.77% (6,454 / 23,245). Denominator shrank from 29,051 to 23,245
(low-Part-B-coverage women excluded); numerator shrank correspondingly,
since some previously-counted screened women were also excluded on the
enrollment criterion. Net rate still rose.

### Final synthesis
| Step | Screening rate |
|---|---|
| Initial (2-year window, no enrollment filter) | 18.14% |
| + widened numerator lookback to full 2008-2010 window | 24.36% |
| + continuous Part B enrollment requirement (>=33/36 months) | 27.77% |

Still well below the real-world HEDIS BCS benchmark (~60-75%+). Every
defensible, engineerable fix has now been applied and investigated:
right-censoring, code-coverage completeness (ruled out), enrollment
continuity, and a documented Medicaid/dual-eligibility data gap. The
remaining distance to real-world benchmarks most likely traces back to
something no further SQL can fix: **CMS states DE-SynPUF "has no
inferential research validity"** — the synthesis process preserves
realistic file structure and coding patterns, not true population-level
clinical behavior rates. Concluding the investigation here as a documented
data-source limitation rather than continuing to chase a number the
underlying data was never designed to reproduce.

**For the eventual write-up:** this three-step debugging narrative (right-
censoring caught and fixed -> enrollment continuity investigated and
implemented -> remaining gap correctly attributed to synthetic data
limitations rather than over-fit further) is a stronger artifact than a
single clean number would have been — demonstrates the actual analytical
skill of knowing when a result is explainable vs. when to stop chasing it.