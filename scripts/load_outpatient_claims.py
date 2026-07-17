"""
Loads DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.csv into four tables:
outpatient_claims, outpatient_diagnosis, outpatient_procedure, outpatient_hcpcs.

Same wide -> long melt pattern as load_inpatient_claims.py. Also dedupes on
CLM_ID upfront this time, since we already learned from Inpatient Claims
that CMS can split a claim across multiple SEGMENT rows.
"""

import io
import os

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

RAW_CSV_PATH = "data/raw/DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.csv"

CORE_COLUMN_MAP = {
    "CLM_ID": "clm_id",
    "DESYNPUF_ID": "desynpuf_id",
    "CLM_FROM_DT": "claim_from_date",
    "CLM_THRU_DT": "claim_thru_date",
    "PRVDR_NUM": "provider_number",
    "AT_PHYSN_NPI": "attending_physician_npi",
    "OP_PHYSN_NPI": "operating_physician_npi",
    "OT_PHYSN_NPI": "other_physician_npi",
    "ADMTNG_ICD9_DGNS_CD": "admitting_diagnosis_code",
    "CLM_PMT_AMT": "claim_payment_amt",
    "NCH_PRMRY_PYR_CLM_PD_AMT": "primary_payer_paid_amt",
    "NCH_BENE_BLOOD_DDCTBL_LBLTY_AM": "beneficiary_blood_deductible_amt",
    "NCH_BENE_PTB_DDCTBL_AMT": "beneficiary_part_b_deductible_amt",
    "NCH_BENE_PTB_COINSRNC_AMT": "beneficiary_part_b_coinsurance_amt",
}

DATE_COLUMNS = ["claim_from_date", "claim_thru_date"]

DIAGNOSIS_COLUMNS = [f"ICD9_DGNS_CD_{i}" for i in range(1, 11)]
PROCEDURE_COLUMNS = [f"ICD9_PRCDR_CD_{i}" for i in range(1, 7)]
HCPCS_COLUMNS = [f"HCPCS_CD_{i}" for i in range(1, 46)]


def build_core_claims(df: pd.DataFrame) -> pd.DataFrame:
    core = df[list(CORE_COLUMN_MAP.keys())].rename(columns=CORE_COLUMN_MAP)
    for col in DATE_COLUMNS:
        core[col] = pd.to_datetime(core[col], format="%Y%m%d", errors="coerce")
    return core


def melt_codes(df: pd.DataFrame, code_columns: list, seq_name: str, code_name: str) -> pd.DataFrame:
    subset = df[["CLM_ID"] + code_columns].melt(
        id_vars="CLM_ID", var_name="source_column", value_name=code_name
    )
    subset = subset.dropna(subset=[code_name])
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
    print("Reading raw CSV...")
    raw_df = pd.read_csv(RAW_CSV_PATH, dtype=str)
    print(f"Read {len(raw_df)} rows from raw CSV.")

    # Same segment-split check as Inpatient Claims — dedupe on CLM_ID upfront.
    before = len(raw_df)
    raw_df = raw_df.drop_duplicates(subset="CLM_ID", keep="first")
    deduped_count = before - len(raw_df)
    if deduped_count:
        print(f"Deduped {deduped_count} split-segment rows -> {len(raw_df)} unique claims.")
    else:
        print(f"No split-segment duplicates found — {len(raw_df)} unique claims.")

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

    cur.execute(
        "TRUNCATE TABLE outpatient_hcpcs, outpatient_procedure, outpatient_diagnosis, "
        "outpatient_claims RESTART IDENTITY CASCADE;"
    )

    load_table(cur, "outpatient_claims", core_claims, list(CORE_COLUMN_MAP.values()))
    load_table(cur, "outpatient_diagnosis", diagnosis_long, ["clm_id", "diagnosis_seq", "diagnosis_code"])
    load_table(cur, "outpatient_procedure", procedure_long, ["clm_id", "procedure_seq", "procedure_code"])
    load_table(cur, "outpatient_hcpcs", hcpcs_long, ["clm_id", "hcpcs_seq", "hcpcs_code"])

    conn.commit()

    for table in ["outpatient_claims", "outpatient_diagnosis", "outpatient_procedure", "outpatient_hcpcs"]:
        cur.execute(f"SELECT COUNT(*) FROM {table};")
        print(f"✅ {table}: {cur.fetchone()[0]} rows")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()