-- Risk Stratification Score
-- See notes/05_risk_stratification.md for the full spec, clinical
-- rationale, and documented limitations behind every weight below.
--
-- Structure: precompute each diagnosis/prescription-based signal as its
-- own small "which beneficiaries have this" set FIRST (using the indexes
-- already on diagnosis_code/ndc_code), then LEFT JOIN those small sets
-- into one final scoring pass. This is much faster than checking each
-- condition with a per-row correlated subquery against the full claims
-- tables directly.

CREATE OR REPLACE VIEW risk_score_detail AS
WITH metastatic_ids AS (
    -- Cancer Tier 1 signal: secondary/metastatic malignant neoplasm codes
    -- (ICD-9 196.xx-198.xx), searched across all three claim types.
    SELECT DISTINCT ic.desynpuf_id FROM claim_diagnosis cd
        JOIN inpatient_claims ic ON ic.clm_id = cd.clm_id
        WHERE cd.diagnosis_code LIKE '196%' OR cd.diagnosis_code LIKE '197%' OR cd.diagnosis_code LIKE '198%'
    UNION
    SELECT DISTINCT oc.desynpuf_id FROM outpatient_diagnosis od
        JOIN outpatient_claims oc ON oc.clm_id = od.clm_id
        WHERE od.diagnosis_code LIKE '196%' OR od.diagnosis_code LIKE '197%' OR od.diagnosis_code LIKE '198%'
    UNION
    SELECT DISTINCT cc.desynpuf_id FROM carrier_claim_diagnosis ccd
        JOIN carrier_claims cc ON cc.clm_id = ccd.clm_id
        WHERE ccd.diagnosis_code LIKE '196%' OR ccd.diagnosis_code LIKE '197%' OR ccd.diagnosis_code LIKE '198%'
),
chemo_ids AS (
    -- Cancer Tier 2 signal: encounter-for-chemotherapy diagnosis codes
    -- (ICD-9 V58.11 / V58.12). Limited to diagnosis codes only (not HCPCS
    -- chemo administration codes) — documented simplification, see notes.
    SELECT DISTINCT ic.desynpuf_id FROM claim_diagnosis cd
        JOIN inpatient_claims ic ON ic.clm_id = cd.clm_id
        WHERE cd.diagnosis_code IN ('V5811', 'V5812')
    UNION
    SELECT DISTINCT oc.desynpuf_id FROM outpatient_diagnosis od
        JOIN outpatient_claims oc ON oc.clm_id = od.clm_id
        WHERE od.diagnosis_code IN ('V5811', 'V5812')
    UNION
    SELECT DISTINCT cc.desynpuf_id FROM carrier_claim_diagnosis ccd
        JOIN carrier_claims cc ON cc.clm_id = ccd.clm_id
        WHERE ccd.diagnosis_code IN ('V5811', 'V5812')
),
metabolic_syndrome_ids AS (
    -- ICD-9 277.7 (Dysmetabolic Syndrome X)
    SELECT DISTINCT ic.desynpuf_id FROM claim_diagnosis cd
        JOIN inpatient_claims ic ON ic.clm_id = cd.clm_id WHERE cd.diagnosis_code = '2777'
    UNION
    SELECT DISTINCT oc.desynpuf_id FROM outpatient_diagnosis od
        JOIN outpatient_claims oc ON oc.clm_id = od.clm_id WHERE od.diagnosis_code = '2777'
    UNION
    SELECT DISTINCT cc.desynpuf_id FROM carrier_claim_diagnosis ccd
        JOIN carrier_claims cc ON cc.clm_id = ccd.clm_id WHERE ccd.diagnosis_code = '2777'
),
chronic_pain_ids AS (
    -- ICD-9 338.0-338.4 (chronic pain) and 729.1 (fibromyalgia/myalgia, pre-ICD-10 code)
    SELECT DISTINCT ic.desynpuf_id FROM claim_diagnosis cd
        JOIN inpatient_claims ic ON ic.clm_id = cd.clm_id
        WHERE cd.diagnosis_code LIKE '3380%' OR cd.diagnosis_code LIKE '3381%' OR cd.diagnosis_code LIKE '3382%'
           OR cd.diagnosis_code LIKE '3383%' OR cd.diagnosis_code LIKE '3384%' OR cd.diagnosis_code = '7291'
    UNION
    SELECT DISTINCT oc.desynpuf_id FROM outpatient_diagnosis od
        JOIN outpatient_claims oc ON oc.clm_id = od.clm_id
        WHERE od.diagnosis_code LIKE '3380%' OR od.diagnosis_code LIKE '3381%' OR od.diagnosis_code LIKE '3382%'
           OR od.diagnosis_code LIKE '3383%' OR od.diagnosis_code LIKE '3384%' OR od.diagnosis_code = '7291'
    UNION
    SELECT DISTINCT cc.desynpuf_id FROM carrier_claim_diagnosis ccd
        JOIN carrier_claims cc ON cc.clm_id = ccd.clm_id
        WHERE ccd.diagnosis_code LIKE '3380%' OR ccd.diagnosis_code LIKE '3381%' OR ccd.diagnosis_code LIKE '3382%'
           OR ccd.diagnosis_code LIKE '3383%' OR ccd.diagnosis_code LIKE '3384%' OR ccd.diagnosis_code = '7291'
),
insulin_ids AS (
    -- Verified insulin products only (Humalog, Lantus, NovoLog) — matched
    -- on labeler+product NDC prefix, ignoring package-size suffix.
    -- Documented as a REPRESENTATIVE, not exhaustive, insulin list — see
    -- notes/05_risk_stratification.md for why (Humulin, Levemir, and other
    -- manufacturers/repackagers are not included; would undercount, not
    -- overcount, insulin use).
    SELECT DISTINCT desynpuf_id FROM prescription_drug_events
    WHERE ndc_code LIKE '00002751%' OR ndc_code LIKE '00088222%' OR ndc_code LIKE '00169633%'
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

    -- Total: sum of every component above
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
    'Simplified HCC-style risk score per beneficiary, clinician-designed. See notes/05_risk_stratification.md for the full spec, weight rationale, and documented limitations (educational proxy, not a certified HCC model).';