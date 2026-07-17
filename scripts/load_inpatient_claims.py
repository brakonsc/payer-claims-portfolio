"""
Loads DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv into four tables:
inpatient_claims, claim_diagnosis, claim_procedure, claim_hcpcs.

The tricky part vs. the Beneficiary Summary load: this source file stores
diagnosis/procedure/HCPCS codes as repeated numbered columns (wide format).
Our tables store them as one row per code (long format). pandas.melt()
does that wide -> long conversion for us.
"""

import io
import os

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

RAW_CSV_PATH = "data/raw/DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv"

CORE_COLUMN_MAP = {
    "CLM_ID": "clm_id",
    "DESYNPUF_ID": "desynpuf_id",
    "CLM_FROM_DT": "claim_from_date",
    "CLM_THRU_DT": "claim_thru_date",
    "CLM_ADMSN_DT": "admission_date",
    "NCH_BENE_DSCHRG_DT": "discharge_date",
    "PRVDR_NUM": "provider_number",
    "AT_PHYSN_NPI": "attending_physician_npi",
    "OP_PHYSN_NPI": "operating_physician_npi",
    "OT_PHYSN_NPI": "other_physician_npi",
    "ADMTNG_ICD9_DGNS_CD": "admitting_diagnosis_code",
    "CLM_DRG_CD": "drg_code",
    "CLM_UTLZTN_DAY_CNT": "utilization_day_count",
    "CLM_PMT_AMT": "claim_payment_amt",
    "NCH_PRMRY_PYR_CLM_PD_AMT": "primary_payer_paid_amt",
    "CLM_PASS_THRU_PER_DIEM_AMT": "pass_thru_per_diem_amt",
    "NCH_BENE_IP_DDCTBL_AMT": "beneficiary_deductible_amt",
    "NCH_BENE_PTA_COINSRNC_LBLTY_AM": "beneficiary_coinsurance_amt",
    "NCH_BENE_BLOOD_DDCTBL_LBLTY_AM": "beneficiary_blood_deductible_amt",
}

DATE_COLUMNS = ["claim_from_date", "claim_thru_date", "admission_date", "discharge_date"]

DIAGNOSIS_COLUMNS = [f"ICD9_DGNS_CD_{i}" for i in range(1, 11)]   # _1 through _10
PROCEDURE_COLUMNS = [f"ICD9_PRCDR_CD_{i}" for i in range(1, 7)]    # _1 through _6
HCPCS_COLUMNS = [f"HCPCS_CD_{i}" for i in range(1, 46)]            # _1 through _45


def build_core_claims(df: pd.DataFrame) -> pd.DataFrame:
    core = df[list(CORE_COLUMN_MAP.keys())].rename(columns=CORE_COLUMN_MAP)
    for col in DATE_COLUMNS:
        core[col] = pd.to_datetime(core[col], format="%Y%m%d", errors="coerce")
    return core


def melt_codes(df: pd.DataFrame, code_columns: list, seq_name: str, code_name: str) -> pd.DataFrame:
    """
    Turns N wide code columns (e.g. ICD9_DGNS_CD_1..10) into a long-format
    DataFrame: one row per (clm_id, sequence number, code) — but only for
    codes that actually exist (drops blank slots, since most claims don't
    use all 10 diagnosis slots).
    """
    subset = df[["CLM_ID"] + code_columns].melt(
        id_vars="CLM_ID", var_name="source_column", value_name=code_name
    )
    # Drop rows where the slot was empty (NaN) — most claims don't fill every slot
    subset = subset.dropna(subset=[code_name])

    # source_column looks like "ICD9_DGNS_CD_7" — pull the trailing number out
    # as the sequence, so we still know original ordering (primary vs. secondary dx)
    subset[seq_name] = subset["source_column"].str.extract(r"_(\d+)$").astype(int)

    return subset.rename(columns={"CLM_ID": "clm_id"})[["clm_id", seq_name, code_name]]


def load_table(cur, table_name: str, df: pd.DataFrame, columns: list) -> None:
    buffer = io.StringIO()
    df[columns].to_csv(buffer, index=False, header=False, na_rep="")
    buffer.seek(0)
    cols_sql = ", ".join(columns)
    cur.copy_expert(
        f"COPY {table_name} ({cols_sql}) FROM STDIN WITH (FORMAT CSV, NULL '')",
        buffer,
    )


def main():
    print("Reading raw CSV (this file is larger — may take a moment)...")
    raw_df = pd.read_csv(RAW_CSV_PATH, dtype=str)  # read as strings; we cast types ourselves
    print(f"Read {len(raw_df)} rows from raw CSV.")

    # CMS splits some long inpatient stays into multiple SEGMENT rows sharing
    # the same CLM_ID (billing-period mechanics), with identical diagnosis/
    # procedure codes repeated on each segment. We only need claim-level
    # detail, not segment-level, so we keep just the first segment per claim.
    before = len(raw_df)
    raw_df = raw_df.drop_duplicates(subset="CLM_ID", keep="first")
    print(f"Deduped {before - len(raw_df)} split-segment rows -> {len(raw_df)} unique claims.")

    core_claims = build_core_claims(raw_df)
    diagnosis_long = melt_codes(raw_df, DIAGNOSIS_COLUMNS, "diagnosis_seq", "diagnosis_code")
    procedure_long = melt_codes(raw_df, PROCEDURE_COLUMNS, "procedure_seq", "procedure_code")
    hcpcs_long = melt_codes(raw_df, HCPCS_COLUMNS, "hcpcs_seq", "hcpcs_code")

    print(f"Melted: {len(diagnosis_long)} diagnosis rows, "
          f"{len(procedure_long)} procedure rows, {len(hcpcs_long)} HCPCS rows.")

    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "synpuf_claims"),
        user=os.getenv("POSTGRES_USER", "synpuf_user"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )
    cur = conn.cursor()

    # Truncate all four tables together, resetting the auto-increment IDs on
    # the code tables — makes this script safe to re-run while we're iterating.
    cur.execute(
        "TRUNCATE TABLE claim_hcpcs, claim_procedure, claim_diagnosis, "
        "inpatient_claims RESTART IDENTITY CASCADE;"
    )

    load_table(cur, "inpatient_claims", core_claims, list(CORE_COLUMN_MAP.values()))
    load_table(cur, "claim_diagnosis", diagnosis_long, ["clm_id", "diagnosis_seq", "diagnosis_code"])
    load_table(cur, "claim_procedure", procedure_long, ["clm_id", "procedure_seq", "procedure_code"])
    load_table(cur, "claim_hcpcs", hcpcs_long, ["clm_id", "hcpcs_seq", "hcpcs_code"])

    conn.commit()

    for table in ["inpatient_claims", "claim_diagnosis", "claim_procedure", "claim_hcpcs"]:
        cur.execute(f"SELECT COUNT(*) FROM {table};")
        print(f"✅ {table}: {cur.fetchone()[0]} rows")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()