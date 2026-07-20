"""
Loads beneficiary_enrollment_yearly from all three Beneficiary Summary
files (2008, 2009, 2010) — just the coverage-month columns, one row per
(beneficiary, year). Used to investigate whether partial-year enrollment
explains the low Breast Cancer Screening rate.
"""

import io
import os

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

FILES_BY_YEAR = {
    2008: "data/raw/DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv",
    2009: "data/raw/DE1_0_2009_Beneficiary_Summary_File_Sample_1.csv",
    2010: "data/raw/DE1_0_2010_Beneficiary_Summary_File_Sample_1.csv",
}

COLUMN_MAP = {
    "DESYNPUF_ID": "desynpuf_id",
    "BENE_HI_CVRAGE_TOT_MONS": "part_a_coverage_months",
    "BENE_SMI_CVRAGE_TOT_MONS": "part_b_coverage_months",
    "BENE_HMO_CVRAGE_TOT_MONS": "hmo_coverage_months",
    "PLAN_CVRG_MOS_NUM": "part_d_coverage_months",
}


def load_year(path: str, year: int) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=str)
    df = df[list(COLUMN_MAP.keys())].rename(columns=COLUMN_MAP)
    df["coverage_year"] = year
    return df[["desynpuf_id", "coverage_year"] + list(COLUMN_MAP.values())[1:]]


def main():
    all_years = []
    for year, path in FILES_BY_YEAR.items():
        print(f"Reading {year}: {path}...")
        df = load_year(path, year)
        print(f"  {len(df)} rows.")
        all_years.append(df)

    combined = pd.concat(all_years, ignore_index=True)
    print(f"Total: {len(combined)} beneficiary-year rows.")

    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "synpuf_claims"),
        user=os.getenv("POSTGRES_USER", "synpuf_user"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )
    cur = conn.cursor()

    # 2009/2010 files may include beneficiaries not present in the 2008 file
    # (new enrollees) — beneficiary_summary is 2008-only and this table has
    # a foreign key back to it, so filter those out rather than let the
    # load crash on a constraint violation.
    cur.execute("SELECT desynpuf_id FROM beneficiary_summary;")
    valid_ids = {row[0] for row in cur.fetchall()}
    before = len(combined)
    combined = combined[combined["desynpuf_id"].isin(valid_ids)]
    excluded = before - len(combined)
    if excluded:
        print(f"Excluded {excluded} rows for beneficiaries not present in the 2008 file "
              f"(likely new 2009/2010 enrollees) -> {len(combined)} rows remain.")

    cur.execute("TRUNCATE TABLE beneficiary_enrollment_yearly RESTART IDENTITY;")

    buffer = io.StringIO()
    combined.to_csv(buffer, index=False, header=False, na_rep="")
    buffer.seek(0)

    columns = ["desynpuf_id", "coverage_year"] + list(COLUMN_MAP.values())[1:]
    cols_sql = ", ".join(columns)
    cur.copy_expert(
        f"COPY beneficiary_enrollment_yearly ({cols_sql}) FROM STDIN WITH (FORMAT CSV, NULL '')",
        buffer,
    )

    conn.commit()
    cur.execute("SELECT COUNT(*) FROM beneficiary_enrollment_yearly;")
    print(f"✅ Loaded {cur.fetchone()[0]} rows into beneficiary_enrollment_yearly.")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()