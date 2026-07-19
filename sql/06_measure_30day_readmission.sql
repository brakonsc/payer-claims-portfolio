-- Measure: 30-Day All-Cause Readmission
-- See notes/04_hedis_measures.md for the full spec/definition.
--
-- Technique: LEAD() window function, partitioned by patient, ordered by
-- admission date. For each admission, this looks ahead to that same
-- patient's NEXT admission date — no self-join needed.

CREATE OR REPLACE VIEW admission_readmission_detail AS
WITH study_bounds AS (
    -- The last date we have ANY visibility into for readmissions. An index
    -- admission discharged within 30 days of this date can't be fairly
    -- evaluated — a real readmission might exist just past the edge of
    -- our data, and we'd wrongly score it as "not readmitted."
    SELECT MAX(discharge_date) AS study_end_date FROM inpatient_claims
),
admissions AS (
    SELECT
        ic.clm_id,
        ic.desynpuf_id,
        ic.admission_date,
        ic.discharge_date,
        bs.death_date,
        LEAD(ic.admission_date) OVER (
            PARTITION BY ic.desynpuf_id ORDER BY ic.admission_date
        ) AS next_admission_date
    FROM inpatient_claims ic
    JOIN beneficiary_summary bs ON bs.desynpuf_id = ic.desynpuf_id
    WHERE ic.admission_date IS NOT NULL AND ic.discharge_date IS NOT NULL
),
denominator AS (
    -- Exclude index admissions where the patient died during that stay —
    -- can't be "readmitted" after death. Known simplification: real HEDIS
    -- PCR methodology also excludes planned readmissions (e.g. staged
    -- surgeries), which we are not attempting to identify in this pass.
    --
    -- ALSO exclude discharges within 30 days of the end of the study
    -- window (right-censoring fix — see comment above).
    SELECT a.*
    FROM admissions a, study_bounds sb
    WHERE (a.death_date IS NULL OR a.death_date > a.discharge_date)
      AND a.discharge_date <= (sb.study_end_date - 30)
)
SELECT
    clm_id,
    desynpuf_id,
    admission_date,
    discharge_date,
    next_admission_date,
    (next_admission_date - discharge_date) AS days_to_next_admission,
    CASE
        WHEN next_admission_date IS NOT NULL
             AND (next_admission_date - discharge_date) BETWEEN 1 AND 30
        THEN TRUE ELSE FALSE
    END AS is_30day_readmission
FROM denominator;

COMMENT ON VIEW admission_readmission_detail IS
    'One row per index inpatient admission, flagged for whether it was followed by another admission within 30 days. Excludes discharges within 30 days of the end of the study window (right-censoring fix) and index stays ending in death. See notes/04_hedis_measures.md for full measure definition.';