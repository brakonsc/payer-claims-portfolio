-- Carrier Claims (physician/professional claims)
-- Source: DE1_0_2008_to_2010_Carrier_Claims_Sample_1A.csv and _1B.csv
--   (both files share identical structure — different beneficiaries)
--
-- Different shape from Inpatient/Outpatient: this is a claim HEADER plus up
-- to 13 SERVICE LINES per claim, each with its own physician, HCPCS code,
-- and payment amounts. This mirrors how real professional/physician claims
-- (837P) actually work — one visit can bill several distinct services.

CREATE TABLE carrier_claims (
    clm_id           BIGINT PRIMARY KEY,
    desynpuf_id      VARCHAR(16) NOT NULL REFERENCES beneficiary_summary(desynpuf_id),
    claim_from_date  DATE,
    claim_thru_date  DATE
);

CREATE TABLE carrier_claim_diagnosis (
    id              SERIAL PRIMARY KEY,
    clm_id          BIGINT NOT NULL REFERENCES carrier_claims(clm_id),
    diagnosis_seq   SMALLINT NOT NULL,   -- 1 through 8
    diagnosis_code  VARCHAR(10) NOT NULL
);

CREATE TABLE carrier_claim_line (
    id                            SERIAL PRIMARY KEY,
    clm_id                        BIGINT NOT NULL REFERENCES carrier_claims(clm_id),
    line_num                      SMALLINT NOT NULL,   -- 1 through 13

    performing_physician_npi      VARCHAR(10),
    tax_number                    VARCHAR(20),
    hcpcs_code                    VARCHAR(10),

    -- Which of the claim's diagnoses this specific line was billed for —
    -- the medical-necessity link between a service and a reason for it.
    line_diagnosis_code           VARCHAR(10),

    payment_amt                   NUMERIC(10, 2),
    beneficiary_deductible_amt    NUMERIC(10, 2),
    primary_payer_paid_amt        NUMERIC(10, 2),
    coinsurance_amt               NUMERIC(10, 2),
    allowed_charge_amt            NUMERIC(10, 2),
    processing_indicator_code     VARCHAR(5)
);

CREATE INDEX idx_carrier_claims_desynpuf_id ON carrier_claims(desynpuf_id);
CREATE INDEX idx_carrier_claim_diagnosis_clm_id ON carrier_claim_diagnosis(clm_id);
CREATE INDEX idx_carrier_claim_diagnosis_code ON carrier_claim_diagnosis(diagnosis_code);
CREATE INDEX idx_carrier_claim_line_clm_id ON carrier_claim_line(clm_id);
CREATE INDEX idx_carrier_claim_line_hcpcs_code ON carrier_claim_line(hcpcs_code);

COMMENT ON TABLE carrier_claims IS
    'CMS DE-SynPUF Carrier Claims (physician/professional), Sample 1. One row per claim header.';
COMMENT ON TABLE carrier_claim_diagnosis IS
    'Claim-level diagnosis codes (up to 8 per claim) for carrier_claims.';
COMMENT ON TABLE carrier_claim_line IS
    'Service line detail (up to 13 per claim) — physician, HCPCS code, payment amounts, and the diagnosis each line was billed against.';