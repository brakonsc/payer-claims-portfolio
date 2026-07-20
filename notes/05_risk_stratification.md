# Phase 2b: Risk Stratification

## Purpose
Builds a simplified, claims-based analog to CMS's HCC/RAF risk adjustment
methodology — the mechanism that actually determines Medicare Advantage
plan payout per member (see notes/04_hedis_measures.md's "three lenses"
discussion for how this differs from HEDIS quality measures and cost/
utilization analysis).

**This is a simplified educational proxy, not a certified HCC model.**
Real CMS HCC scoring uses hundreds of diagnosis-to-category crosswalks,
disease interaction terms, and is recalibrated annually. This spec is
designed to demonstrate the *reasoning process* behind risk scoring —
clinically justified weights, defensible use of claims-based proxies where
direct data doesn't exist, and honesty about where the data runs out —
not to reproduce CMS's actual coefficients.

## Design process
Weights were developed collaboratively, clinician-led: starting from a
draft scheme, then revised based on clinical judgment on which conditions
were under- or over-weighted, which additional conditions were missing
entirely, and where claims data could (or couldn't) support the level of
detail requested (e.g. cancer AJCC staging — see below).

---

## FINAL SCORING SPECIFICATION

### 1. Base Condition Tiers
Source: `beneficiary_summary`'s 12 chronic condition flags, with the
Diabetes and Cancer rows further split using claims-based severity proxies
(see sections 2 and 3 below).

| # | Condition | Source | Weight |
|---|---|---|---|
| 1 | Cancer — see Section 2 for sub-tiers | `has_cancer` + diagnosis/procedure lookups | 1.0 – 3.0 |
| 2 | End-Stage Renal Disease | `esrd_indicator` | 3.0 |
| 3 | Diabetes — see Section 3 for sub-tiers | `has_diabetes` + insulin NDC lookup | 1.5 or 3.0 |
| 4 | Chronic Kidney Disease | `has_chronic_kidney` | 2.0 |
| 5 | Congestive Heart Failure | `has_chf` | 2.0 |
| 6 | Stroke / TIA | `has_stroke_tia` | 2.0 |
| 7 | Alzheimer's / Dementia | `has_alzheimers` | 2.0 |
| 8 | Ischemic Heart Disease | `has_ischemic_heart` | 2.0 |
| 9 | COPD | `has_copd` | 1.5 |
| 10 | Depression | `has_depression` | 1.0 |
| 11 | Rheumatoid Arthritis / Osteoarthritis | `has_ra_oa` | 0.5 |
| 12 | Osteoporosis | `has_osteoporosis` | 0.5 |

### 2. Cancer Severity Sub-Tiers (claims-based proxy, NOT true AJCC staging)
**Important caveat, stated explicitly for the eventual write-up:** true
cancer staging (0-4) requires pathology/registry data that does not exist
in claims. This is a 3-tier *severity proxy* built from what claims data
CAN honestly support — explicitly not called "staging" in any output or
report.

| Tier | Identifying signal | Weight |
|---|---|---|
| Tier 1 — Metastatic/advanced | `has_cancer = TRUE` AND a secondary/metastatic malignant neoplasm diagnosis present (ICD-9 `196.xx`-`198.xx`) | 3.0 |
| Tier 2 — Actively treated | `has_cancer = TRUE` AND evidence of chemo/radiation (HCPCS chemo administration codes, or ICD-9 encounter-for-chemo codes `V58.11`/`V58.12`) AND NOT Tier 1 | 2.0 |
| Tier 3 — Unspecified/other | `has_cancer = TRUE`, neither of the above found | 1.0 |
| (No cancer) | `has_cancer = FALSE` | 0 |

### 3. Diabetes Sub-Tiers (insulin as a control/severity proxy)
Rationale: SynPUF's diabetes flag has no severity/control indicator.
Insulin-treated diabetes is a defensible clinical proxy for more advanced
or harder-to-control disease.

| Tier | Identifying signal | Weight |
|---|---|---|
| Insulin-treated | `has_diabetes = TRUE` AND insulin NDC found in `prescription_drug_events` | 3.0 |
| No insulin evidence | `has_diabetes = TRUE`, no insulin fill found | 1.5 |
| (No diabetes) | `has_diabetes = FALSE` | 0 |

**Every beneficiary with diabetes gets exactly ONE of these two tiers,
never both** — mutually exclusive split of the same underlying flag, not
an additive combination.

### 4. Age Band (demographic component)
As of December 31, 2010 (end of study period) — mirrors real HCC models
including demographic factors as a separate additive term, not folded
into condition weights.

| Age band | Weight |
|---|---|
| Under 65 | 0 |
| 65-74 | 0.5 |
| 75-84 | 1.0 |
| 85 and older | 1.5 |

### 5. Additive Risk Add-Ons
Not standalone tiers — added on top of whatever base score a person
already has. Sourced from diagnosis codes searched across ALL THREE
diagnosis tables (`claim_diagnosis` [inpatient], `outpatient_diagnosis`,
`carrier_claim_diagnosis`), since a diagnosis could appear on any claim
type. Weighted modestly (not as standalone tiers) because both conditions
frequently co-occur with / are downstream consequences of conditions
already counted elsewhere in the score — full tier-level weighting would
risk double-counting the same underlying risk.

| Add-on | Identifying code(s) | Weight |
|---|---|---|
| Metabolic Syndrome | ICD-9 `277.7` (Dysmetabolic Syndrome X) | +1.0 |
| Chronic Pain / Fibromyalgia | ICD-9 `338.0`-`338.4` (chronic pain, various subtypes) and `729.1` (myalgia/myositis, unspecified — pre-ICD-10 fibromyalgia code) | +0.5 |

### FINAL FORMULA
```
Total Risk Score =
    Cancer Tier Weight (0, 1.0, 2.0, or 3.0)
  + ESRD Weight (0 or 3.0)
  + Diabetes Tier Weight (0, 1.5, or 3.0)
  + [other 8 base condition weights, each 0 or their fixed weight]
  + Age Band Weight (0 to 1.5)
  + Metabolic Syndrome Add-on (0 or 1.0)
  + Chronic Pain/Fibromyalgia Add-on (0 or 0.5)
```

---

## Known limitations (documented up front, same honesty as the HEDIS measures)
- Not a certified/validated HCC model — educational proxy demonstrating
  methodology and reasoning, not CMS's actual coefficients
- Cancer sub-tiers are a claims-based SEVERITY proxy, not true AJCC staging
- Diabetes insulin split is a CONTROL/severity proxy, not an HbA1c-based
  measure — insulin use correlates with but doesn't equal poor control
- No dual-eligibility (Medicaid) data available in this dataset — flagged
  previously in notes/04_hedis_measures.md, applies here too
- Metabolic syndrome and chronic pain/fibromyalgia rely on providers
  actually coding these diagnoses on a claim — under-coding is a known
  real-world phenomenon this measure can't correct for

## Insulin NDC matching — verification process (documented for integrity)
NDC codes are long, vary by manufacturer AND package size, and guessing
them from memory risks fabricating codes. Before building this, verified:
1. Confirmed the data's `ndc_code` values are real-format 11-digit NDCs
   with valid labeler prefixes (not synthetic placeholders)
2. Searched the web for verified NDC codes of three well-known insulin
   products: Humalog (labeler-product `0002-7510`), Lantus (`0088-2220`),
   NovoLog (`0169-6339`)
3. Queried the actual data for those specific prefixes — confirmed real
   matches across multiple package-size variants (pens, vials, cartridges)
   of all three products

**Documented as REPRESENTATIVE, not exhaustive** — matches only these
three verified products. Other real insulin products (Humulin, Levemir,
generic insulins, other manufacturers/repackagers) are NOT included,
since their specific NDC codes weren't verified. This means the
insulin-treated tier will UNDERCOUNT true insulin use, not overcount it —
a defensible direction to be wrong in, and stated explicitly rather than
presented as complete.

## Next up
1. ~~Build the diagnosis-code-search logic~~ — DONE (see `sql/09_risk_stratification_score.sql`)
2. ~~Build the full scoring view~~ — DONE
3. Run the score, sanity-check the distribution, then validate: does the
   score correlate with the readmission measure already built? (Expect:
   higher risk score -> higher readmission rate — same dose-response
   validation approach as Measure 1)

## Validation result
Score distribution: min 0, max 24.0, average 4.64, across all 116,352
beneficiaries.

Cross-validated against the readmission measure (joining risk_score_detail
to admission_readmission_detail): near-perfect monotonic dose-response.

| Risk score bucket | Readmission rate |
|---|---|
| Lowest | 3.33% |
| Mid-low | 7.53% |
| Mid-high | 14.06% |
| Highest | 21.18% |

Same validation pattern as Measure 1's chronic-condition-count check, now
against a more sophisticated, clinician-designed composite score rather
than a raw condition count. Strong evidence the full scoring pipeline
(five diagnosis-code lookups, insulin NDC matching, cancer sub-tiers, age
bands, add-ons) is behaving correctly as a whole, not just in isolated
pieces.

**Phase 2b complete.** Risk stratification score built, validated, and
documented — ready to move to write-up/business framing.