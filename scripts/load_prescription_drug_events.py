"""
Loads DE1_0_2008_to_2010_Prescription_Drug_Events_Sample_1.csv into
prescription_drug_events. Flat file — no melting needed, simplest load
script in the project so far.
"""

import io
import os

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

RAW_CSV_PATH = "data/raw/DE1_0_2008_to_2010_Prescription_Drug_Events_Sample_1.csv"

COLUMN_MAP = {
    "PDE_ID": "pde_id",
    "DESYNPUF_ID": "desynpuf_id",
    "SRVC_DT": "service_date",
    "PROD_SRVC_ID": "ndc_code",
    "QTY_DSPNSD_NUM": "quantity_dispensed",
    "DAYS_SUPLY_NUM": "days_supply",
    "PTNT_PAY_AMT": "patient_pay_amt",
    "TOT_RX_CST_AMT": "total_drug_cost_amt",
}


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=COLUMN_MAP)
    df["service_date"] = pd.to_datetime(df["service_date"], format="%Y%m%d", errors="coerce")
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

    cur.execute("TRUNCATE TABLE prescription_drug_events RESTART IDENTITY;")

    buffer = io.StringIO()
    df.to_csv(buffer, index=False, header=False, na_rep="")
    buffer.seek(0)

    cur.copy_expert(
        "COPY prescription_drug_events FROM STDIN WITH (FORMAT CSV, NULL '')",
        buffer,
    )

    conn.commit()
    cur.execute("SELECT COUNT(*) FROM prescription_drug_events;")
    print(f"✅ Loaded {cur.fetchone()[0]} rows into prescription_drug_events.")

    cur.close()
    conn.close()


if __name__ == "__main__":
    raw_df = pd.read_csv(RAW_CSV_PATH, dtype=str)
    print(f"Read {len(raw_df)} rows from raw CSV.")

    # Same defensive dedupe check as every other claim file — takes one line,
    # costs nothing, and has caught a real issue twice already.
    before = len(raw_df)
    raw_df = raw_df.drop_duplicates(subset="PDE_ID", keep="first")
    if len(raw_df) < before:
        print(f"Deduped {before - len(raw_df)} rows -> {len(raw_df)} unique events.")

    cleaned_df = clean_data(raw_df)
    load_to_postgres(cleaned_df)