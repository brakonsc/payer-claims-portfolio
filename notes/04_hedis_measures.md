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