-- Outpatient Claims + normalized diagnosis/procedure/HCPCS code tables
-- Source: DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.csv
-- Grain of outpatient_claims: one row per outpatient claim
-- Same wide->long normalization approach as inpatient_claims.
--
-- Kept as a SEPARATE table set from inpatient_claims (not unified into one
-- polymorphic "claims" table) — simpler to reason about for now. Outpatient
-- has no DRG/admission/discharge/length-of-stay concepts, so a shared table
-- would need a lot of always-NULL columns depending on claim type.

CREATE TABLE outpatient_claims (
    clm_id                  BIGINT PRIMARY KEY,
    desynpuf_id             VARCHAR(16) NOT NULL REFERENCES beneficiary_summary(desynpuf_id),

    claim_from_date         DATE,
    claim_thru_date         DATE,

    provider_number         VARCHAR(10),
    attending_physician_npi VARCHAR(10),
    operating_physician_npi VARCHAR(10),
    other_physician_npi     VARCHAR(10),

    admitting_diagnosis_code VARCHAR(10),

    claim_payment_amt        NUMERIC(10, 2),
    primary_payer_paid_amt   NUMERIC(10, 2),
    beneficiary_blood_deductible_amt NUMERIC(10, 2),
    beneficiary_part_b_deductible_amt NUMERIC(10, 2),
    beneficiary_part_b_coinsurance_amt NUMERIC(10, 2)
);

CREATE TABLE outpatient_diagnosis (
    id              SERIAL PRIMARY KEY,
    clm_id          BIGINT NOT NULL REFERENCES outpatient_claims(clm_id),
    diagnosis_seq   SMALLINT NOT NULL,
    diagnosis_code  VARCHAR(10) NOT NULL
);

CREATE TABLE outpatient_procedure (
    id              SERIAL PRIMARY KEY,
    clm_id          BIGINT NOT NULL REFERENCES outpatient_claims(clm_id),
    procedure_seq   SMALLINT NOT NULL,
    procedure_code  VARCHAR(10) NOT NULL
);

CREATE TABLE outpatient_hcpcs (
    id              SERIAL PRIMARY KEY,
    clm_id          BIGINT NOT NULL REFERENCES outpatient_claims(clm_id),
    hcpcs_seq       SMALLINT NOT NULL,
    hcpcs_code      VARCHAR(10) NOT NULL
);

CREATE INDEX idx_outpatient_diagnosis_clm_id ON outpatient_diagnosis(clm_id);
CREATE INDEX idx_outpatient_procedure_clm_id ON outpatient_procedure(clm_id);
CREATE INDEX idx_outpatient_hcpcs_clm_id ON outpatient_hcpcs(clm_id);
CREATE INDEX idx_outpatient_claims_desynpuf_id ON outpatient_claims(desynpuf_id);

CREATE INDEX idx_outpatient_diagnosis_code ON outpatient_diagnosis(diagnosis_code);
CREATE INDEX idx_outpatient_hcpcs_code ON outpatient_hcpcs(hcpcs_code);

COMMENT ON TABLE outpatient_claims IS
    'CMS DE-SynPUF Outpatient Claims, Sample 1. One row per claim.';
COMMENT ON TABLE outpatient_diagnosis IS
    'Normalized diagnosis codes from outpatient_claims.';
COMMENT ON TABLE outpatient_procedure IS
    'Normalized ICD-9 procedure codes from outpatient_claims.';
COMMENT ON TABLE outpatient_hcpcs IS
    'Normalized HCPCS codes from outpatient_claims — expect these to actually be populated, unlike inpatient.';