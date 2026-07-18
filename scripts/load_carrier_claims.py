"""
Loads Carrier Claims (both Sample_1A and Sample_1B files) into three tables:
carrier_claims (header), carrier_claim_diagnosis, carrier_claim_line.

The new technique here vs. previous load scripts: pd.wide_to_long(). Carrier
Claims has 10 different attributes (physician, tax number, HCPCS code, 5
payment fields, processing indicator, line-level diagnosis) that are each
repeated across up to 13 "line" columns (e.g. HCPCS_CD_1 .. HCPCS_CD_13).
wide_to_long melts all 10 groups together in one pass, matched by their
shared numeric suffix, instead of doing 10 separate melts and joining them
back together manually.
"""

import io
import os

import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

RAW_CSV_PATHS = [
    "data/raw/DE1_0_2008_to_2010_Carrier_Claims_Sample_1A.csv",
    "data/raw/DE1_0_2008_to_2010_Carrier_Claims_Sample_1B.csv",
]

HEADER_COLUMN_MAP = {
    "CLM_ID": "clm_id",
    "DESYNPUF_ID": "desynpuf_id",
    "CLM_FROM_DT": "claim_from_date",
    "CLM_THRU_DT": "claim_thru_date",
}

DIAGNOSIS_COLUMNS = [f"ICD9_DGNS_CD_{i}" for i in range(1, 9)]  # claim-level, 8 slots

# The 10 attribute groups that repeat per service line (1 through 13),
# mapped to the clean column names we want in carrier_claim_line.
LINE_STUBS = {
    "PRF_PHYSN_NPI": "performing_physician_npi",
    "TAX_NUM": "tax_number",
    "HCPCS_CD": "hcpcs_code",
    "LINE_NCH_PMT_AMT": "payment_amt",
    "LINE_BENE_PTB_DDCTBL_AMT": "beneficiary_deductible_amt",
    "LINE_BENE_PRMRY_PYR_PD_AMT": "primary_payer_paid_amt",
    "LINE_COINSRNC_AMT": "coinsurance_amt",
    "LINE_ALOWD_CHRG_AMT": "allowed_charge_amt",
    "LINE_PRCSG_IND_CD": "processing_indicator_code",
    "LINE_ICD9_DGNS_CD": "line_diagnosis_code",
}


def build_header(df: pd.DataFrame) -> pd.DataFrame:
    header = df[list(HEADER_COLUMN_MAP.keys())].rename(columns=HEADER_COLUMN_MAP)
    for col in ["claim_from_date", "claim_thru_date"]:
        header[col] = pd.to_datetime(header[col], format="%Y%m%d", errors="coerce")
    return header


def melt_diagnosis(df: pd.DataFrame) -> pd.DataFrame:
    subset = df[["CLM_ID"] + DIAGNOSIS_COLUMNS].melt(
        id_vars="CLM_ID", var_name="source_column", value_name="diagnosis_code"
    )
    subset = subset.dropna(subset=["diagnosis_code"])
    subset["diagnosis_seq"] = subset["source_column"].str.extract(r"_(\d+)$").astype(int)
    return subset.rename(columns={"CLM_ID": "clm_id"})[["clm_id", "diagnosis_seq", "diagnosis_code"]]


def melt_lines(df: pd.DataFrame) -> pd.DataFrame:
    """
    Same goal as before (melt 10 line-level attribute groups into long
    format), but built as an explicit loop over line numbers 1-13 instead
    of one big pd.wide_to_long() call. This keeps peak memory much lower —
    wide_to_long builds one huge intermediate structure for all 13 lines at
    once; looping builds one line's worth at a time and immediately drops
    unused rows before moving to the next, so memory never spikes as high.
    """
    line_frames = []
    for i in range(1, 14):
        cols = {f"{stub}_{i}": clean_name for stub, clean_name in LINE_STUBS.items()}
        line_df = df[["CLM_ID"] + list(cols.keys())].rename(columns=cols)
        line_df = line_df.rename(columns={"CLM_ID": "clm_id"})
        line_df["line_num"] = i
        # Drop unused line slots immediately, before accumulating — this is
        # the key memory saving vs. melting everything then filtering once.
        line_df = line_df.dropna(subset=["hcpcs_code"])
        line_frames.append(line_df)
        print(f"    line {i}/13 done ({len(line_df)} used rows)")

    return pd.concat(line_frames, ignore_index=True)[
        ["clm_id", "line_num"] + list(LINE_STUBS.values())
    ]


def process_file(path: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Reads one Carrier Claims file and returns (header, diagnosis, lines)."""
    print(f"Reading {path}...")
    raw_df = pd.read_csv(path, dtype=str)
    print(f"  Read {len(raw_df)} rows.")

    header = build_header(raw_df)
    print("  Header built.")

    diagnosis_long = melt_diagnosis(raw_df)
    print(f"  Diagnosis melted: {len(diagnosis_long)} rows.")

    print("  Melting service lines (this is the slow part)...")
    lines_long = melt_lines(raw_df)
    print(f"  Lines melted: {len(lines_long)} rows.")

    return header, diagnosis_long, lines_long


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
    all_headers, all_diagnosis, all_lines = [], [], []

    for path in RAW_CSV_PATHS:
        header, diagnosis_long, lines_long = process_file(path)
        all_headers.append(header)
        all_diagnosis.append(diagnosis_long)
        all_lines.append(lines_long)

    header = pd.concat(all_headers, ignore_index=True)
    diagnosis_long = pd.concat(all_diagnosis, ignore_index=True)
    lines_long = pd.concat(all_lines, ignore_index=True)

    # Defensive dedupe check, same as previous files — verify rather than
    # assume CLM_ID is unique across both 1A and 1B.
    before = len(header)
    header = header.drop_duplicates(subset="clm_id", keep="first")
    deduped_count = before - len(header)
    if deduped_count:
        print(f"Deduped {deduped_count} duplicate CLM_ID rows -> {len(header)} unique claims.")
    else:
        print(f"No duplicate CLM_IDs found across files — {len(header)} unique claims.")

    print(f"Totals: {len(header)} claims, {len(diagnosis_long)} diagnosis rows, "
          f"{len(lines_long)} service line rows.")

    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "synpuf_claims"),
        user=os.getenv("POSTGRES_USER", "synpuf_user"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )
    cur = conn.cursor()

    cur.execute(
        "TRUNCATE TABLE carrier_claim_line, carrier_claim_diagnosis, "
        "carrier_claims RESTART IDENTITY CASCADE;"
    )

    load_table(cur, "carrier_claims", header, list(HEADER_COLUMN_MAP.values()))
    load_table(cur, "carrier_claim_diagnosis", diagnosis_long, ["clm_id", "diagnosis_seq", "diagnosis_code"])
    load_table(cur, "carrier_claim_line", lines_long, ["clm_id", "line_num"] + list(LINE_STUBS.values()))

    conn.commit()

    for table in ["carrier_claims", "carrier_claim_diagnosis", "carrier_claim_line"]:
        cur.execute(f"SELECT COUNT(*) FROM {table};")
        print(f"✅ {table}: {cur.fetchone()[0]} rows")

    cur.close()
    conn.close()


if __name__ == "__main__":
    main()