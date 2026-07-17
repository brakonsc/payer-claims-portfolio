-- Inpatient Claims + normalized diagnosis/procedure/HCPCS code tables
-- Source: DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv
-- Grain of inpatient_claims: one row per inpatient claim
-- Grain of the three code tables: one row per (claim, code) — normalized
--   out of CMS's wide format (10 diagnosis columns, 6 procedure columns,
--   45 HCPCS columns) so querying "does this claim include code X" is a
--   single join instead of ten OR conditions.

CREATE TABLE inpatient_claims (
    clm_id                  BIGINT PRIMARY KEY,
    desynpuf_id             VARCHAR(16) NOT NULL REFERENCES beneficiary_summary(desynpuf_id),

    claim_from_date         DATE,
    claim_thru_date         DATE,
    admission_date          DATE,
    discharge_date          DATE,

    provider_number         VARCHAR(10),
    attending_physician_npi VARCHAR(10),
    operating_physician_npi VARCHAR(10),
    other_physician_npi     VARCHAR(10),

    admitting_diagnosis_code VARCHAR(10),
    drg_code                 VARCHAR(4),
    utilization_day_count    SMALLINT,   -- length of stay counted against benefit days

    claim_payment_amt        NUMERIC(10, 2),   -- amount Medicare paid
    primary_payer_paid_amt   NUMERIC(10, 2),
    pass_thru_per_diem_amt   NUMERIC(10, 2),
    beneficiary_deductible_amt NUMERIC(10, 2),
    beneficiary_coinsurance_amt NUMERIC(10, 2),
    beneficiary_blood_deductible_amt NUMERIC(10, 2)
);

CREATE TABLE claim_diagnosis (
    id              SERIAL PRIMARY KEY,
    clm_id          BIGINT NOT NULL REFERENCES inpatient_claims(clm_id),
    diagnosis_seq   SMALLINT NOT NULL,   -- 1 through 10, preserves original ordering
    diagnosis_code  VARCHAR(10) NOT NULL
);

CREATE TABLE claim_procedure (
    id              SERIAL PRIMARY KEY,
    clm_id          BIGINT NOT NULL REFERENCES inpatient_claims(clm_id),
    procedure_seq   SMALLINT NOT NULL,   -- 1 through 6
    procedure_code  VARCHAR(10) NOT NULL
);

CREATE TABLE claim_hcpcs (
    id              SERIAL PRIMARY KEY,
    clm_id          BIGINT NOT NULL REFERENCES inpatient_claims(clm_id),
    hcpcs_seq       SMALLINT NOT NULL,   -- 1 through 45
    hcpcs_code      VARCHAR(10) NOT NULL
);

-- Indexes on the foreign keys — every join we do later (measure construction,
-- risk stratification) will filter/join on clm_id, so this matters for speed
-- once we're past sample data and into anything larger.
CREATE INDEX idx_claim_diagnosis_clm_id ON claim_diagnosis(clm_id);
CREATE INDEX idx_claim_procedure_clm_id ON claim_procedure(clm_id);
CREATE INDEX idx_claim_hcpcs_clm_id ON claim_hcpcs(clm_id);
CREATE INDEX idx_inpatient_claims_desynpuf_id ON inpatient_claims(desynpuf_id);

-- Also index diagnosis_code and hcpcs_code themselves — HEDIS measures
-- typically start from "find all claims with code in (this list)"
CREATE INDEX idx_claim_diagnosis_code ON claim_diagnosis(diagnosis_code);
CREATE INDEX idx_claim_hcpcs_code ON claim_hcpcs(hcpcs_code);

COMMENT ON TABLE inpatient_claims IS
    'CMS DE-SynPUF Inpatient Claims, Sample 1. One row per claim.';
COMMENT ON TABLE claim_diagnosis IS
    'Normalized diagnosis codes from inpatient_claims (was 10 wide columns in source CSV).';
COMMENT ON TABLE claim_procedure IS
    'Normalized ICD-9 procedure codes from inpatient_claims (was 6 wide columns in source CSV).';
COMMENT ON TABLE claim_hcpcs IS
    'Normalized HCPCS codes from inpatient_claims (was 45 wide columns in source CSV).';