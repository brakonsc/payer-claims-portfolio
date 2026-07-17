"""
Loads DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv into the
beneficiary_summary table.

What this script does, step by step:
1. Read the raw CSV with pandas
2. Transform columns to match our Postgres schema:
   - CMS date columns (YYYYMMDD as a number) -> real dates
   - CMS's 1=yes/2=no condition flags -> True/False
3. Bulk-load the cleaned data using Postgres COPY (fast — this is how you'd
   load real claims volume too, not row-by-row INSERTs)
"""

import io
import os

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

RAW_CSV_PATH = "data/raw/DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv"

# Maps: raw CMS column name -> our cleaned Postgres column name
COLUMN_MAP = {
    "DESYNPUF_ID": "desynpuf_id",
    "BENE_BIRTH_DT": "birth_date",
    "BENE_DEATH_DT": "death_date",
    "BENE_SEX_IDENT_CD": "sex_code",
    "BENE_RACE_CD": "race_code",
    "SP_STATE_CODE": "state_code",
    "BENE_COUNTY_CD": "county_code",
    "BENE_ESRD_IND": "esrd_indicator",
    "BENE_HI_CVRAGE_TOT_MONS": "part_a_coverage_months",
    "BENE_SMI_CVRAGE_TOT_MONS": "part_b_coverage_months",
    "BENE_HMO_CVRAGE_TOT_MONS": "hmo_coverage_months",
    "PLAN_CVRG_MOS_NUM": "part_d_coverage_months",
    "SP_ALZHDMTA": "has_alzheimers",
    "SP_CHF": "has_chf",
    "SP_CHRNKIDN": "has_chronic_kidney",
    "SP_CNCR": "has_cancer",
    "SP_COPD": "has_copd",
    "SP_DEPRESSN": "has_depression",
    "SP_DIABETES": "has_diabetes",
    "SP_ISCHMCHT": "has_ischemic_heart",
    "SP_OSTEOPRS": "has_osteoporosis",
    "SP_RA_OA": "has_ra_oa",
    "SP_STRKETIA": "has_stroke_tia",
    "MEDREIMB_IP": "inpatient_medicare_reimb",
    "BENRES_IP": "inpatient_beneficiary_resp",
    "PPPYMT_IP": "inpatient_primary_payer_pmt",
    "MEDREIMB_OP": "outpatient_medicare_reimb",
    "BENRES_OP": "outpatient_beneficiary_resp",
    "PPPYMT_OP": "outpatient_primary_payer_pmt",
    "MEDREIMB_CAR": "carrier_medicare_reimb",
    "BENRES_CAR": "carrier_beneficiary_resp",
    "PPPYMT_CAR": "carrier_primary_payer_pmt",
}

# CMS's condition flag columns use 1 = yes, 2 = no. ESRD indicator uses Y/0.
CHRONIC_FLAG_COLUMNS = [
    "has_alzheimers", "has_chf", "has_chronic_kidney", "has_cancer",
    "has_copd", "has_depression", "has_diabetes", "has_ischemic_heart",
    "has_osteoporosis", "has_ra_oa", "has_stroke_tia",
]


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=COLUMN_MAP)

    # Dates: CMS ships these as e.g. 19230101 (an integer). pandas can parse
    # that directly with format="%Y%m%d". Missing death_date stays NaT (null).
    df["birth_date"] = pd.to_datetime(df["birth_date"], format="%Y%m%d")
    df["death_date"] = pd.to_datetime(df["death_date"], format="%Y%m%d", errors="coerce")

    # Chronic flags: 1 -> True, 2 -> False
    for col in CHRONIC_FLAG_COLUMNS:
        df[col] = df[col].map({1: True, 2: False})

    # ESRD indicator: 'Y' -> True, otherwise False
    df["esrd_indicator"] = df["esrd_indicator"].map(lambda v: v == "Y")

    # Keep only the columns our table actually has, in a consistent order
    return df[list(COLUMN_MAP.values())]


def load_to_postgres(df: pd.DataFrame) -> None:
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "synpuf_claims"),
        user=os.getenv("POSTGRES_USER", "synpuf_user"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )
    cur = conn.cursor()

    # Empty the table first so this script is safe to re-run while we're
    # still iterating (re-running should never create duplicate rows).
    cur.execute("TRUNCATE TABLE beneficiary_summary;")

    # COPY expects a CSV-like stream, not a DataFrame object directly —
    # write the cleaned data to an in-memory buffer instead of a real file.
    buffer = io.StringIO()
    df.to_csv(buffer, index=False, header=False, na_rep="")
    buffer.seek(0)

    cur.copy_expert(
        "COPY beneficiary_summary FROM STDIN WITH (FORMAT CSV, NULL '')",
        buffer,
    )

    conn.commit()
    cur.execute("SELECT COUNT(*) FROM beneficiary_summary;")
    row_count = cur.fetchone()[0]
    print(f"✅ Loaded {row_count} rows into beneficiary_summary.")

    cur.close()
    conn.close()


if __name__ == "__main__":
    raw_df = pd.read_csv(RAW_CSV_PATH)
    print(f"Read {len(raw_df)} rows from raw CSV.")

    cleaned_df = clean_data(raw_df)
    load_to_postgres(cleaned_df)