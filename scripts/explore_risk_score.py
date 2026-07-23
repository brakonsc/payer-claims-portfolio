"""
Clinical validation charts for the risk stratification score. Six panels
covering population characteristics, condition prevalence, and the score's
relationship to readmission — everything needed to sanity-check the score
against clinical intuition before treating it as final.
"""

import os

import matplotlib.pyplot as plt
import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

OUTPUT_PATH = "docs/figures/risk_score_validation.png"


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

    # --- Panel 1: risk score distribution ---
    scores = pd.read_sql("SELECT total_risk_score FROM risk_score_detail;", conn)

    # --- Panel 2: readmission rate by risk score decile ---
    by_score = pd.read_sql("""
        SELECT WIDTH_BUCKET(r.total_risk_score, 0, 20, 10) AS bucket,
               COUNT(*) AS admissions,
               SUM(CASE WHEN a.is_30day_readmission THEN 1 ELSE 0 END) AS readmissions
        FROM admission_readmission_detail a
        JOIN risk_score_detail r ON r.desynpuf_id = a.desynpuf_id
        GROUP BY 1 ORDER BY 1;
    """, conn)
    by_score["rate_pct"] = 100 * by_score["readmissions"] / by_score["admissions"]

    # --- Panel 3: age distribution of the population ---
    ages = pd.read_sql("""
        SELECT EXTRACT(YEAR FROM AGE(DATE '2010-12-31', birth_date)) AS age
        FROM beneficiary_summary;
    """, conn)

    # --- Panel 4: condition prevalence (% of population with each condition) ---
    prevalence = pd.read_sql("""
        SELECT
            ROUND(100.0 * SUM(has_cancer::int) / COUNT(*), 1) AS "Cancer",
            ROUND(100.0 * SUM(esrd_indicator::int) / COUNT(*), 1) AS "ESRD",
            ROUND(100.0 * SUM(has_diabetes::int) / COUNT(*), 1) AS "Diabetes",
            ROUND(100.0 * SUM(has_chronic_kidney::int) / COUNT(*), 1) AS "CKD",
            ROUND(100.0 * SUM(has_chf::int) / COUNT(*), 1) AS "CHF",
            ROUND(100.0 * SUM(has_stroke_tia::int) / COUNT(*), 1) AS "Stroke/TIA",
            ROUND(100.0 * SUM(has_alzheimers::int) / COUNT(*), 1) AS "Alzheimer's",
            ROUND(100.0 * SUM(has_ischemic_heart::int) / COUNT(*), 1) AS "Ischemic Heart",
            ROUND(100.0 * SUM(has_copd::int) / COUNT(*), 1) AS "COPD",
            ROUND(100.0 * SUM(has_depression::int) / COUNT(*), 1) AS "Depression",
            ROUND(100.0 * SUM(has_ra_oa::int) / COUNT(*), 1) AS "RA/OA",
            ROUND(100.0 * SUM(has_osteoporosis::int) / COUNT(*), 1) AS "Osteoporosis"
        FROM beneficiary_summary;
    """, conn).T.reset_index()
    prevalence.columns = ["condition", "pct"]
    prevalence = prevalence.sort_values("pct")

    # --- Panel 5: cancer severity tier breakdown (among those with cancer) ---
    cancer_tiers = pd.read_sql("""
        SELECT
            CASE
                WHEN cancer_weight = 3.0 THEN 'Tier 1: Metastatic'
                WHEN cancer_weight = 2.0 THEN 'Tier 2: Actively treated'
                WHEN cancer_weight = 1.0 THEN 'Tier 3: Unspecified'
            END AS tier,
            COUNT(*) AS count
        FROM risk_score_detail
        WHERE cancer_weight > 0
        GROUP BY 1 ORDER BY 1;
    """, conn)

    # --- Panel 6: diabetes insulin vs. non-insulin breakdown ---
    diabetes_tiers = pd.read_sql("""
        SELECT
            CASE WHEN diabetes_weight = 3.0 THEN 'Insulin-treated' WHEN diabetes_weight = 1.5 THEN 'No insulin evidence' END AS tier,
            COUNT(*) AS count
        FROM risk_score_detail
        WHERE diabetes_weight > 0
        GROUP BY 1 ORDER BY 1;
    """, conn)

    conn.close()

    # --- Plot all six panels ---
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))

    axes[0, 0].hist(scores["total_risk_score"], bins=25, edgecolor="white")
    axes[0, 0].set_title("Risk Score Distribution")
    axes[0, 0].set_xlabel("Total risk score")
    axes[0, 0].set_ylabel("Beneficiary count")

    axes[0, 1].bar(by_score["bucket"], by_score["rate_pct"])
    axes[0, 1].set_title("Readmission Rate by Risk Score Decile")
    axes[0, 1].set_xlabel("Risk score decile (low -> high)")
    axes[0, 1].set_ylabel("Readmission rate (%)")

    axes[0, 2].hist(ages["age"], bins=30, edgecolor="white")
    axes[0, 2].set_title("Population Age Distribution")
    axes[0, 2].set_xlabel("Age (as of 12/31/2010)")
    axes[0, 2].set_ylabel("Beneficiary count")

    axes[1, 0].barh(prevalence["condition"], prevalence["pct"])
    axes[1, 0].set_title("Chronic Condition Prevalence")
    axes[1, 0].set_xlabel("% of population")

    axes[1, 1].bar(cancer_tiers["tier"], cancer_tiers["count"])
    axes[1, 1].set_title("Cancer Severity Tier Breakdown\n(among beneficiaries with cancer)")
    axes[1, 1].set_ylabel("Beneficiary count")
    axes[1, 1].tick_params(axis="x", rotation=15)

    axes[1, 2].bar(diabetes_tiers["tier"], diabetes_tiers["count"])
    axes[1, 2].set_title("Diabetes: Insulin vs. No Insulin Evidence\n(among beneficiaries with diabetes)")
    axes[1, 2].set_ylabel("Beneficiary count")

    plt.tight_layout()
    os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
    plt.savefig(OUTPUT_PATH, dpi=150)
    print(f"✅ Saved chart to {OUTPUT_PATH}")

    print("\nCondition prevalence (%):")
    print(prevalence.sort_values("pct", ascending=False).to_string(index=False))
    print("\nCancer tier breakdown:")
    print(cancer_tiers.to_string(index=False))
    print("\nDiabetes tier breakdown:")
    print(diabetes_tiers.to_string(index=False))


if __name__ == "__main__":
    main()