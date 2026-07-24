# Schema Entity Relationship Diagram

13 tables across 5 source claim types, all keyed off `beneficiary_summary`.
Diagnosis/procedure/HCPCS code tables are normalized (one row per code,
not wide columns) — see `notes/03_study_reference.md` for the rationale.

```mermaid
erDiagram
    beneficiary_summary ||--o{ beneficiary_enrollment_yearly : "enrollment by year"
    beneficiary_summary ||--o{ inpatient_claims : "has"
    beneficiary_summary ||--o{ outpatient_claims : "has"
    beneficiary_summary ||--o{ carrier_claims : "has"
    beneficiary_summary ||--o{ prescription_drug_events : "has"

    inpatient_claims ||--o{ claim_diagnosis : "diagnosis codes"
    inpatient_claims ||--o{ claim_procedure : "procedure codes"
    inpatient_claims ||--o{ claim_hcpcs : "HCPCS codes (unused for inpatient)"

    outpatient_claims ||--o{ outpatient_diagnosis : "diagnosis codes"
    outpatient_claims ||--o{ outpatient_procedure : "procedure codes"
    outpatient_claims ||--o{ outpatient_hcpcs : "HCPCS codes"

    carrier_claims ||--o{ carrier_claim_diagnosis : "diagnosis codes (up to 8)"
    carrier_claims ||--o{ carrier_claim_line : "service lines (up to 13)"

    beneficiary_summary {
        varchar desynpuf_id PK
        date birth_date
        date death_date
        smallint sex_code
        boolean has_diabetes
        boolean has_cancer
        boolean esrd_indicator
        numeric inpatient_medicare_reimb
    }

    beneficiary_enrollment_yearly {
        int id PK
        varchar desynpuf_id FK
        smallint coverage_year
        smallint part_b_coverage_months
    }

    inpatient_claims {
        bigint clm_id PK
        varchar desynpuf_id FK
        date admission_date
        date discharge_date
        varchar drg_code
        numeric claim_payment_amt
    }

    claim_diagnosis {
        int id PK
        bigint clm_id FK
        smallint diagnosis_seq
        varchar diagnosis_code
    }

    claim_procedure {
        int id PK
        bigint clm_id FK
        varchar procedure_code
    }

    claim_hcpcs {
        int id PK
        bigint clm_id FK
        varchar hcpcs_code
    }

    outpatient_claims {
        bigint clm_id PK
        varchar desynpuf_id FK
        date claim_from_date
        numeric claim_payment_amt
    }

    outpatient_diagnosis {
        int id PK
        bigint clm_id FK
        varchar diagnosis_code
    }

    outpatient_procedure {
        int id PK
        bigint clm_id FK
        varchar procedure_code
    }

    outpatient_hcpcs {
        int id PK
        bigint clm_id FK
        varchar hcpcs_code
    }

    carrier_claims {
        bigint clm_id PK
        varchar desynpuf_id FK
        date claim_from_date
    }

    carrier_claim_diagnosis {
        int id PK
        bigint clm_id FK
        varchar diagnosis_code
    }

    carrier_claim_line {
        int id PK
        bigint clm_id FK
        smallint line_num
        varchar hcpcs_code
        varchar line_diagnosis_code
        numeric payment_amt
    }

    prescription_drug_events {
        bigint pde_id PK
        varchar desynpuf_id FK
        date service_date
        varchar ndc_code
        numeric total_drug_cost_amt
    }
```

## Derived views (not shown above — built on top of these tables)

| View | Built from |
|---|---|
| `admission_readmission_detail` | `inpatient_claims` + `beneficiary_summary` (window function) |
| `mammography_screening_detail` | `beneficiary_summary` + `outpatient_hcpcs`/`carrier_claim_line` + `beneficiary_enrollment_yearly` |
| `risk_score_detail` | `beneficiary_summary` + all three diagnosis tables + `prescription_drug_events` |

See `sql/` for the full DDL and view definitions.