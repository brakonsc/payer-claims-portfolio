-- Year-by-year enrollment/coverage months, one row per (beneficiary, year).
-- Kept SEPARATE from beneficiary_summary (which stays 2008-only and is
-- referenced by every other table's foreign keys) — this table exists
-- specifically to answer multi-year enrollment questions like "was low
-- screening driven by partial-year coverage" without touching anything
-- already working.

CREATE TABLE beneficiary_enrollment_yearly (
    id                       SERIAL PRIMARY KEY,
    desynpuf_id              VARCHAR(16) NOT NULL REFERENCES beneficiary_summary(desynpuf_id),
    coverage_year            SMALLINT NOT NULL,
    part_a_coverage_months   SMALLINT,
    part_b_coverage_months   SMALLINT,
    hmo_coverage_months      SMALLINT,
    part_d_coverage_months   SMALLINT
);

CREATE INDEX idx_enrollment_yearly_desynpuf_id ON beneficiary_enrollment_yearly(desynpuf_id);
CREATE INDEX idx_enrollment_yearly_year ON beneficiary_enrollment_yearly(coverage_year);

COMMENT ON TABLE beneficiary_enrollment_yearly IS
    'Year-by-year (2008-2010) enrollment months per beneficiary, from the 2008/2009/2010 Beneficiary Summary files. Used to check multi-year coverage patterns; beneficiary_summary itself stays 2008-only.';