-- Measure: Breast Cancer Screening (HEDIS BCS family)
-- See notes/04_hedis_measures.md for the full spec/definition.
--
-- Different technique than the readmission measure: age/gender eligibility
-- for the denominator, then a service-presence lookup (does a qualifying
-- claim exist at all in the window) across TWO claim types via UNION,
-- rather than a time-gap window function.

CREATE OR REPLACE VIEW mammography_screening_detail AS
WITH mammography_claims AS (
    SELECT oc.desynpuf_id, oc.claim_from_date AS service_date
    FROM outpatient_hcpcs oh
    JOIN outpatient_claims oc ON oc.clm_id = oh.clm_id
    WHERE oh.hcpcs_code = 'G0202'

    UNION ALL

    SELECT cc.desynpuf_id, cc.claim_from_date AS service_date
    FROM carrier_claim_line cl
    JOIN carrier_claims cc ON cc.clm_id = cl.clm_id
    WHERE cl.hcpcs_code = 'G0202'
),
eligible_women AS (
    -- Denominator: women aged 40-74 as of end of measurement year, alive
    -- through the measurement year. Uses 40 instead of NCQA's standard 52
    -- as the lower bound — deliberate clinical deviation reflecting rising
    -- early-onset breast cancer incidence and updated screening guidance
    -- (see notes/04_hedis_measures.md for full rationale).
    --
    -- ALSO requires near-continuous Part B enrollment (>=33 of 36 possible
    -- months across 2008-2010) — implements the continuous-enrollment
    -- requirement real HEDIS BCS uses, after investigation showed a real
    -- coverage gap between screened and unscreened groups.
    SELECT b.desynpuf_id, b.birth_date
    FROM beneficiary_summary b
    JOIN (
        SELECT desynpuf_id, SUM(part_b_coverage_months) AS total_part_b_months
        FROM beneficiary_enrollment_yearly
        GROUP BY desynpuf_id
    ) enr ON enr.desynpuf_id = b.desynpuf_id
    WHERE b.sex_code = 2
      AND EXTRACT(YEAR FROM AGE(DATE '2010-12-31', b.birth_date)) BETWEEN 40 AND 74
      AND (b.death_date IS NULL OR b.death_date > DATE '2010-12-31')
      AND enr.total_part_b_months >= 33
)
SELECT
    e.desynpuf_id,
    EXTRACT(YEAR FROM AGE(DATE '2010-12-31', e.birth_date)) AS age_at_measurement_year_end,
    EXISTS (
        -- Lookback widened to the FULL 2008-2010 study period, not the
        -- standard HEDIS 2-year window — investigation found the 2-year
        -- window undercounted (11,752 women screened in 2008 alone were
        -- being excluded). See notes/04_hedis_measures.md for the full
        -- investigation and rationale for this deliberate deviation.
        SELECT 1 FROM mammography_claims m
        WHERE m.desynpuf_id = e.desynpuf_id
          AND m.service_date BETWEEN DATE '2008-01-01' AND DATE '2010-12-31'
    ) AS was_screened
FROM eligible_women e;

COMMENT ON VIEW mammography_screening_detail IS
    'One row per eligible woman (40-74, alive through measurement year 2010, Part B coverage >=33/36 months 2008-2010), flagged for whether she had a qualifying mammogram claim in the FULL 2008-2010 study window. Age band deviates from NCQA standard (52-74) per clinical judgment on early-onset incidence. See notes/04_hedis_measures.md for full investigation history.';