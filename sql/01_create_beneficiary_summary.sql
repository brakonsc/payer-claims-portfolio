-- Beneficiary Summary table
-- Source: DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv
-- Grain: one row per beneficiary per year (2008 only, for now)

CREATE TABLE beneficiary_summary (
    desynpuf_id             VARCHAR(16) PRIMARY KEY,

    -- Demographics
    birth_date              DATE,
    death_date              DATE,              -- NULL = still alive at file cutoff
    sex_code                SMALLINT,          -- 1 = male, 2 = female
    race_code               SMALLINT,          -- see CMS codebook for category mapping
    state_code              SMALLINT,
    county_code             SMALLINT,

    -- Coverage (months of coverage in the year)
    esrd_indicator          BOOLEAN,
    part_a_coverage_months  SMALLINT,
    part_b_coverage_months  SMALLINT,
    hmo_coverage_months     SMALLINT,
    part_d_coverage_months  SMALLINT,

    -- Chronic condition flags (converted from CMS's 1=yes/2=no to true boolean on load)
    has_alzheimers           BOOLEAN,
    has_chf                  BOOLEAN,
    has_chronic_kidney       BOOLEAN,
    has_cancer                BOOLEAN,
    has_copd                  BOOLEAN,
    has_depression             BOOLEAN,
    has_diabetes                BOOLEAN,
    has_ischemic_heart          BOOLEAN,
    has_osteoporosis             BOOLEAN,
    has_ra_oa                     BOOLEAN,
    has_stroke_tia                 BOOLEAN,

    -- Reimbursement totals, current year
    inpatient_medicare_reimb  NUMERIC(10, 2),
    inpatient_beneficiary_resp NUMERIC(10, 2),
    inpatient_primary_payer_pmt NUMERIC(10, 2),
    outpatient_medicare_reimb  NUMERIC(10, 2),
    outpatient_beneficiary_resp NUMERIC(10, 2),
    outpatient_primary_payer_pmt NUMERIC(10, 2),
    carrier_medicare_reimb      NUMERIC(10, 2),
    carrier_beneficiary_resp    NUMERIC(10, 2),
    carrier_primary_payer_pmt   NUMERIC(10, 2)
);

COMMENT ON TABLE beneficiary_summary IS
    'CMS DE-SynPUF Beneficiary Summary, Sample 1, 2008. One row per beneficiary.';