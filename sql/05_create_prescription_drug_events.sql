-- Prescription Drug Events (Part D pharmacy fills)
-- Source: DE1_0_2008_to_2010_Prescription_Drug_Events_Sample_1.csv
-- Grain: one row per drug fill event. Flat file, no repeated/wide columns —
-- simplest table in the project so far.

CREATE TABLE prescription_drug_events (
    pde_id                BIGINT PRIMARY KEY,
    desynpuf_id           VARCHAR(16) NOT NULL REFERENCES beneficiary_summary(desynpuf_id),

    service_date          DATE,
    ndc_code               VARCHAR(20),   -- PROD_SRVC_ID: National Drug Code, an identifier not a quantity
    quantity_dispensed     NUMERIC(10, 3),   -- fractional values possible (e.g. partial liquid doses)
    days_supply             SMALLINT,
    patient_pay_amt          NUMERIC(10, 2),
    total_drug_cost_amt       NUMERIC(10, 2)
);

CREATE INDEX idx_pde_desynpuf_id ON prescription_drug_events(desynpuf_id);
CREATE INDEX idx_pde_ndc_code ON prescription_drug_events(ndc_code);

COMMENT ON TABLE prescription_drug_events IS
    'CMS DE-SynPUF Prescription Drug Events, Sample 1. One row per drug fill.';