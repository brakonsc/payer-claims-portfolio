"""
Validation charts for the 30-Day Readmission measure. This isn't the final
polished analysis — it's a sanity check: do the patterns in this data look
like real clinical/claims patterns, or is something wrong with our logic?

Produces one PNG with 4 panels:
1. Admissions per month (checks for unexpected dropout/gaps over time)
2. Days-to-readmission distribution (should cluster early, taper off)
3. Readmission rate by age band (expect: older = higher rate)
4. Readmission rate by chronic condition count (expect: more conditions = higher rate)
"""

import os

import matplotlib.pyplot as plt
import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

OUTPUT_PATH = "docs/figures/readmission_validation.png"


def get_connection():
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB", "synpuf_claims"),
        user=os.getenv("POSTGRES_USER", "synpuf_user"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )


def main():
    conn = get_connection()

    # --- Panel 1: admissions per month ---
    monthly = pd.read_sql("""
        SELECT DATE_TRUNC('month', admission_date) AS month, COUNT(*) AS admissions
        FROM admission_readmission_detail
        GROUP BY 1 ORDER BY 1;
    """, conn)

    # --- Panel 2: days-to-readmission distribution (actual readmissions only) ---
    days_to_readmit = pd.read_sql("""
        SELECT days_to_next_admission
        FROM admission_readmission_detail
        WHERE is_30day_readmission = TRUE;
    """, conn)

    # --- Panel 3: readmission rate by age band at time of admission ---
    by_age = pd.read_sql("""
        SELECT
            WIDTH_BUCKET(
                EXTRACT(YEAR FROM AGE(a.admission_date, b.birth_date)), 60, 100, 8
            ) AS age_bucket,
            COUNT(*) AS admissions,
            SUM(CASE WHEN a.is_30day_readmission THEN 1 ELSE 0 END) AS readmissions
        FROM admission_readmission_detail a
        JOIN beneficiary_summary b ON b.desynpuf_id = a.desynpuf_id
        GROUP BY 1 ORDER BY 1;
    """, conn)
    by_age["age_label"] = by_age["age_bucket"].apply(lambda b: f"{60 + (b-1)*5}-{64 + (b-1)*5}")
    by_age["rate_pct"] = 100 * by_age["readmissions"] / by_age["admissions"]

    # --- Panel 4: readmission rate by chronic condition count ---
    by_condition_count = pd.read_sql("""
        SELECT
            (has_alzheimers::int + has_chf::int + has_chronic_kidney::int + has_cancer::int +
             has_copd::int + has_depression::int + has_diabetes::int + has_ischemic_heart::int +
             has_osteoporosis::int + has_ra_oa::int + has_stroke_tia::int) AS condition_count,
            COUNT(*) AS admissions,
            SUM(CASE WHEN a.is_30day_readmission THEN 1 ELSE 0 END) AS readmissions
        FROM admission_readmission_detail a
        JOIN beneficiary_summary b ON b.desynpuf_id = a.desynpuf_id
        GROUP BY 1 ORDER BY 1;
    """, conn)
    by_condition_count["rate_pct"] = 100 * by_condition_count["readmissions"] / by_condition_count["admissions"]

    conn.close()

    # --- Plot all four panels ---
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))

    axes[0, 0].plot(monthly["month"], monthly["admissions"], marker="o", markersize=3)
    axes[0, 0].set_title("Admissions per Month")
    axes[0, 0].set_ylabel("Admission count")
    axes[0, 0].tick_params(axis="x", rotation=45)

    axes[0, 1].hist(days_to_readmit["days_to_next_admission"], bins=30, edgecolor="white")
    axes[0, 1].set_title("Days to Readmission (readmitted cases only)")
    axes[0, 1].set_xlabel("Days after discharge")
    axes[0, 1].set_ylabel("Count")

    axes[1, 0].bar(by_age["age_label"], by_age["rate_pct"])
    axes[1, 0].set_title("Readmission Rate by Age Band")
    axes[1, 0].set_ylabel("Readmission rate (%)")
    axes[1, 0].tick_params(axis="x", rotation=45)

    axes[1, 1].bar(by_condition_count["condition_count"], by_condition_count["rate_pct"])
    axes[1, 1].set_title("Readmission Rate by Chronic Condition Count")
    axes[1, 1].set_xlabel("Number of chronic conditions")
    axes[1, 1].set_ylabel("Readmission rate (%)")

    plt.tight_layout()
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    plt.savefig(OUTPUT_PATH, dpi=150)
    print(f"✅ Saved chart to {OUTPUT_PATH}")

    # Print the condition-count table too — the clearest clinical validation check
    print("\nReadmission rate by chronic condition count:")
    print(by_condition_count[["condition_count", "admissions", "readmissions", "rate_pct"]].to_string(index=False))


if __name__ == "__main__":
    main()