-- Risk Stratification Score
-- See notes/05_risk_stratification.md for the full spec, clinical
-- rationale, and documented limitations behind every weight below.
--
-- v3 UPDATE: further clinical review of the cancer metastatic tier tested
-- five threshold options (see notes/05_risk_stratification.md for the full
-- comparison table). Settled on requiring 3+ DISTINCT claims (any
-- diagnosis position) — best balance of near-zero non-cancer false
-- positives (0.44%) and a clinically plausible metastatic rate among
-- cancer patients (20.31%, matching SEER's ~20-25% benchmark), without the
-- primary-diagnosis-position restriction, which risked excluding real
-- metastatic patients coded as a secondary diagnosis. Applied consistently
-- to all four diagnosis-code-based signals (metastatic cancer, chemo
-- treatment, metabolic syndrome, chronic pain/fibromyalgia).

CREATE OR REPLACE VIEW risk_score_detail AS
WITH all_metastatic_claims AS (
    SELECT ic.desynpuf_id, cd.clm_id FROM claim_diagnosis cd
        JOIN inpatient_claims ic ON ic.clm_id = cd.clm_id
        WHERE cd.diagnosis_code LIKE '196%' OR cd.diagnosis_code LIKE '197%' OR cd.diagnosis_code LIKE '198%'
    UNION
    SELECT oc.desynpuf_id, od.clm_id FROM outpatient_diagnosis od
        JOIN outpatient_claims oc ON oc.clm_id = od.clm_id
        WHERE od.diagnosis_code LIKE '196%' OR od.diagnosis_code LIKE '197%' OR od.diagnosis_code LIKE '198%'
    UNION
    SELECT cc.desynpuf_id, ccd.clm_id FROM carrier_claim_diagnosis ccd
        JOIN carrier_claims cc ON cc.clm_id = ccd.clm_id
        WHERE ccd.diagnosis_code LIKE '196%' OR ccd.diagnosis_code LIKE '197%' OR ccd.diagnosis_code LIKE '198%'
),
metastatic_ids AS (
    SELECT desynpuf_id FROM all_metastatic_claims
    GROUP BY desynpuf_id HAVING COUNT(DISTINCT clm_id) >= 3
),
all_chemo_claims AS (
    SELECT ic.desynpuf_id, cd.clm_id FROM claim_diagnosis cd
        JOIN inpatient_claims ic ON ic.clm_id = cd.clm_id WHERE cd.diagnosis_code IN ('V5811', 'V5812')
    UNION
    SELECT oc.desynpuf_id, od.clm_id FROM outpatient_diagnosis od
        JOIN outpatient_claims oc ON oc.clm_id = od.clm_id WHERE od.diagnosis_code IN ('V5811', 'V5812')
    UNION
    SELECT cc.desynpuf_id, ccd.clm_id FROM carrier_claim_diagnosis ccd
        JOIN carrier_claims cc ON cc.clm_id = ccd.clm_id WHERE ccd.diagnosis_code IN ('V5811', 'V5812')
),
chemo_ids AS (
    SELECT desynpuf_id FROM all_chemo_claims
    GROUP BY desynpuf_id HAVING COUNT(DISTINCT clm_id) >= 3
),
all_metabolic_claims AS (
    SELECT ic.desynpuf_id, cd.clm_id FROM claim_diagnosis cd
        JOIN inpatient_claims ic ON ic.clm_id = cd.clm_id WHERE cd.diagnosis_code = '2777'
    UNION
    SELECT oc.desynpuf_id, od.clm_id FROM outpatient_diagnosis od
        JOIN outpatient_claims oc ON oc.clm_id = od.clm_id WHERE od.diagnosis_code = '2777'
    UNION
    SELECT cc.desynpuf_id, ccd.clm_id FROM carrier_claim_diagnosis ccd
        JOIN carrier_claims cc ON cc.clm_id = ccd.clm_id WHERE ccd.diagnosis_code = '2777'
),
metabolic_syndrome_ids AS (
    SELECT desynpuf_id FROM all_metabolic_claims
    GROUP BY desynpuf_id HAVING COUNT(DISTINCT clm_id) >= 3
),
all_chronic_pain_claims AS (
    SELECT ic.desynpuf_id, cd.clm_id FROM claim_diagnosis cd
        JOIN inpatient_claims ic ON ic.clm_id = cd.clm_id
        WHERE cd.diagnosis_code LIKE '3380%' OR cd.diagnosis_code LIKE '3381%' OR cd.diagnosis_code LIKE '3382%'
           OR cd.diagnosis_code LIKE '3383%' OR cd.diagnosis_code LIKE '3384%' OR cd.diagnosis_code = '7291'
    UNION
    SELECT oc.desynpuf_id, od.clm_id FROM outpatient_diagnosis od
        JOIN outpatient_claims oc ON oc.clm_id = od.clm_id
        WHERE od.diagnosis_code LIKE '3380%' OR od.diagnosis_code LIKE '3381%' OR od.diagnosis_code LIKE '3382%'
           OR od.diagnosis_code LIKE '3383%' OR od.diagnosis_code LIKE '3384%' OR od.diagnosis_code = '7291'
    UNION
    SELECT cc.desynpuf_id, ccd.clm_id FROM carrier_claim_diagnosis ccd
        JOIN carrier_claims cc ON cc.clm_id = ccd.clm_id
        WHERE ccd.diagnosis_code LIKE '3380%' OR ccd.diagnosis_code LIKE '3381%' OR ccd.diagnosis_code LIKE '3382%'
           OR ccd.diagnosis_code LIKE '3383%' OR ccd.diagnosis_code LIKE '3384%' OR ccd.diagnosis_code = '7291'
),
chronic_pain_ids AS (
    SELECT desynpuf_id FROM all_chronic_pain_claims
    GROUP BY desynpuf_id HAVING COUNT(DISTINCT clm_id) >= 3
),
insulin_ids AS (
    -- Verified insulin products: Humalog, Lantus, NovoLog, Levemir, and
    -- Humulin R U-500. Single-occurrence match (no distinct-claims
    -- threshold) — a PDE record is an actual dispensing event, not a
    -- diagnosis mention, so it doesn't carry the same incidental-coding
    -- risk. KNOWN, INVESTIGATED LIMITATION: still only ~1.5% of diabetics
    -- match (vs. clinically expected 20-30%) — root-caused to the sheer
    -- scale of the NDC universe (261,366 distinct codes among diabetics
    -- alone), not a fixable matching-list gap. See
    -- notes/05_risk_stratification.md for the full investigation.
    SELECT DISTINCT desynpuf_id FROM prescription_drug_events
    WHERE ndc_code LIKE '00002751%' OR ndc_code LIKE '00088222%' OR ndc_code LIKE '00169633%'
       OR ndc_code LIKE '00169368%' OR ndc_code LIKE '00028501%'
)
SELECT
    b.desynpuf_id,

    CASE
        WHEN b.has_cancer AND m.desynpuf_id IS NOT NULL THEN 3.0
        WHEN b.has_cancer AND ch.desynpuf_id IS NOT NULL THEN 2.0
        WHEN b.has_cancer THEN 1.0
        ELSE 0
    END AS cancer_weight,

    CASE WHEN b.esrd_indicator THEN 3.0 ELSE 0 END AS esrd_weight,

    CASE
        WHEN b.has_diabetes AND ins.desynpuf_id IS NOT NULL THEN 3.0
        WHEN b.has_diabetes THEN 1.5
        ELSE 0
    END AS diabetes_weight,

    CASE WHEN b.has_chronic_kidney THEN 2.0 ELSE 0 END AS ckd_weight,
    CASE WHEN b.has_chf THEN 2.0 ELSE 0 END AS chf_weight,
    CASE WHEN b.has_stroke_tia THEN 2.0 ELSE 0 END AS stroke_weight,
    CASE WHEN b.has_alzheimers THEN 2.0 ELSE 0 END AS alzheimers_weight,
    CASE WHEN b.has_ischemic_heart THEN 2.0 ELSE 0 END AS ischemic_heart_weight,
    CASE WHEN b.has_copd THEN 1.5 ELSE 0 END AS copd_weight,
    CASE WHEN b.has_depression THEN 1.0 ELSE 0 END AS depression_weight,
    CASE WHEN b.has_ra_oa THEN 0.5 ELSE 0 END AS ra_oa_weight,
    CASE WHEN b.has_osteoporosis THEN 0.5 ELSE 0 END AS osteoporosis_weight,

    CASE
        WHEN EXTRACT(YEAR FROM AGE(DATE '2010-12-31', b.birth_date)) >= 85 THEN 1.5
        WHEN EXTRACT(YEAR FROM AGE(DATE '2010-12-31', b.birth_date)) >= 75 THEN 1.0
        WHEN EXTRACT(YEAR FROM AGE(DATE '2010-12-31', b.birth_date)) >= 65 THEN 0.5
        ELSE 0
    END AS age_band_weight,

    CASE WHEN ms.desynpuf_id IS NOT NULL THEN 1.0 ELSE 0 END AS metabolic_syndrome_addon,
    CASE WHEN cp.desynpuf_id IS NOT NULL THEN 0.5 ELSE 0 END AS chronic_pain_addon,

    (CASE
        WHEN b.has_cancer AND m.desynpuf_id IS NOT NULL THEN 3.0
        WHEN b.has_cancer AND ch.desynpuf_id IS NOT NULL THEN 2.0
        WHEN b.has_cancer THEN 1.0
        ELSE 0
    END)
    + (CASE WHEN b.esrd_indicator THEN 3.0 ELSE 0 END)
    + (CASE
        WHEN b.has_diabetes AND ins.desynpuf_id IS NOT NULL THEN 3.0
        WHEN b.has_diabetes THEN 1.5
        ELSE 0
    END)
    + (CASE WHEN b.has_chronic_kidney THEN 2.0 ELSE 0 END)
    + (CASE WHEN b.has_chf THEN 2.0 ELSE 0 END)
    + (CASE WHEN b.has_stroke_tia THEN 2.0 ELSE 0 END)
    + (CASE WHEN b.has_alzheimers THEN 2.0 ELSE 0 END)
    + (CASE WHEN b.has_ischemic_heart THEN 2.0 ELSE 0 END)
    + (CASE WHEN b.has_copd THEN 1.5 ELSE 0 END)
    + (CASE WHEN b.has_depression THEN 1.0 ELSE 0 END)
    + (CASE WHEN b.has_ra_oa THEN 0.5 ELSE 0 END)
    + (CASE WHEN b.has_osteoporosis THEN 0.5 ELSE 0 END)
    + (CASE
        WHEN EXTRACT(YEAR FROM AGE(DATE '2010-12-31', b.birth_date)) >= 85 THEN 1.5
        WHEN EXTRACT(YEAR FROM AGE(DATE '2010-12-31', b.birth_date)) >= 75 THEN 1.0
        WHEN EXTRACT(YEAR FROM AGE(DATE '2010-12-31', b.birth_date)) >= 65 THEN 0.5
        ELSE 0
    END)
    + (CASE WHEN ms.desynpuf_id IS NOT NULL THEN 1.0 ELSE 0 END)
    + (CASE WHEN cp.desynpuf_id IS NOT NULL THEN 0.5 ELSE 0 END)
    AS total_risk_score

FROM beneficiary_summary b
LEFT JOIN metastatic_ids m ON m.desynpuf_id = b.desynpuf_id
LEFT JOIN chemo_ids ch ON ch.desynpuf_id = b.desynpuf_id
LEFT JOIN insulin_ids ins ON ins.desynpuf_id = b.desynpuf_id
LEFT JOIN metabolic_syndrome_ids ms ON ms.desynpuf_id = b.desynpuf_id
LEFT JOIN chronic_pain_ids cp ON cp.desynpuf_id = b.desynpuf_id;

COMMENT ON VIEW risk_score_detail IS
    'Simplified HCC-style risk score per beneficiary, clinician-designed. v3: diagnosis-based signals require 3+ distinct claims (tuned via 5-way comparison against SEER metastatic-rate benchmarks). See notes/05_risk_stratification.md for full spec, weight rationale, and investigation history.';