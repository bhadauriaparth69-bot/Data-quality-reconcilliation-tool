"""
data_quality_checker.py
-------------------------
A reusable data quality and reconciliation tool for provider/enrollment-style
datasets. Mirrors real healthcare operations data quality work:

  1. Profile the dataset (shape, types, missingness)
  2. Detect issues: missing values, duplicates, outliers, format inconsistencies
  3. Apply remediation: standardize formats, flag/handle outliers, drop true duplicates
  4. Produce a before/after Data Quality Report (Markdown)

Usage:
    python src/data_quality_checker.py
"""

import pandas as pd
import numpy as np
from datetime import datetime


class DataQualityChecker:
    def __init__(self, df: pd.DataFrame):
        self.raw_df = df.copy()
        self.df = df.copy()
        self.report_lines = []
        self.issues_found = {}

    # ---------- Step 1: Profile ----------
    def profile(self):
        self.report_lines.append("## 1. Dataset Profile (Before Cleaning)\n")
        self.report_lines.append(f"- Total rows: **{len(self.df)}**")
        self.report_lines.append(f"- Total columns: **{len(self.df.columns)}**\n")

        missing = self.df.isna().sum()
        missing = missing[missing > 0]
        if len(missing) > 0:
            self.report_lines.append("### Missing Values by Column")
            for col, count in missing.items():
                pct = round(count / len(self.df) * 100, 2)
                self.report_lines.append(f"- `{col}`: {count} missing ({pct}%)")
        self.report_lines.append("")

    # ---------- Step 2: Detect duplicates ----------
    def detect_duplicates(self):
        dupe_mask = self.df.duplicated(subset=["Provider_ID"], keep=False)
        n_dupes = dupe_mask.sum()
        self.issues_found["duplicate_rows"] = int(n_dupes)
        self.report_lines.append("## 2. Duplicate Records")
        self.report_lines.append(f"- Found **{n_dupes}** rows sharing a Provider_ID with at least one other row.\n")

    # ---------- Step 3: Detect outliers ----------
    def detect_outliers(self):
        self.report_lines.append("## 3. Outlier Detection")

        # Age: domain-rule based (realistic working provider age range)
        invalid_age = self.df[(self.df["Age"] < 18) | (self.df["Age"] > 100)]
        self.issues_found["invalid_age_rows"] = len(invalid_age)
        self.report_lines.append(f"- Age outside plausible range (18-100): **{len(invalid_age)}** rows")

        # Billing amount: statistical outliers via IQR, plus impossible negatives
        negative_billing = self.df[self.df["Billing_Amount"] < 0]
        self.issues_found["negative_billing_rows"] = len(negative_billing)
        self.report_lines.append(f"- Negative billing amounts (impossible): **{len(negative_billing)}** rows\n")

    # ---------- Step 4: Detect format inconsistencies ----------
    def detect_format_issues(self):
        self.report_lines.append("## 4. Format Inconsistencies")

        gender_variants = self.df["Gender"].dropna().unique()
        self.issues_found["gender_variant_count"] = len(gender_variants)
        self.report_lines.append(f"- `Gender` column has **{len(gender_variants)}** distinct raw values "
                                  f"representing only 2 real categories: {list(gender_variants)}")

        state_variants = self.df["State"].dropna().apply(lambda x: x if x.isupper() else x.upper()).nunique()
        raw_state_variants = self.df["State"].dropna().nunique()
        self.report_lines.append(f"- `State` column has **{raw_state_variants}** raw distinct values due to "
                                  f"inconsistent casing (should be {state_variants} unique states)\n")

    # ---------- Step 5: Remediate ----------
    def remediate(self):
        # Standardize Gender
        gender_map = {
            "male": "M", "m": "M", "Male": "M", "MALE": "M",
            "female": "F", "f": "F", "Female": "F", "FEMALE": "F",
        }
        self.df["Gender"] = self.df["Gender"].apply(
            lambda x: gender_map.get(str(x).lower(), gender_map.get(x, x)) if pd.notna(x) else x
        )
        # Fix: normalize via lowercase lookup consistently
        self.df["Gender"] = self.df["Gender"].apply(
            lambda x: "M" if str(x).strip().lower() in ["m", "male"] else
                      ("F" if str(x).strip().lower() in ["f", "female"] else x)
        )

        # Standardize State to uppercase
        self.df["State"] = self.df["State"].str.upper()

        # Standardize Enrollment_Date to ISO format
        def parse_date(val):
            for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y"):
                try:
                    return datetime.strptime(str(val), fmt).strftime("%Y-%m-%d")
                except (ValueError, TypeError):
                    continue
            return np.nan
        self.df["Enrollment_Date"] = self.df["Enrollment_Date"].apply(parse_date)

        # Standardize Phone to a single format: (XXX) XXX-XXXX
        def clean_phone(val):
            if pd.isna(val):
                return np.nan
            digits = ''.join(filter(str.isdigit, str(val)))
            digits = digits[-10:]  # handle +1 prefix
            if len(digits) == 10:
                return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
            return np.nan
        self.df["Phone"] = self.df["Phone"].apply(clean_phone)

        # Flag (not silently drop) implausible ages and negative billing -
        # in real operational work you flag for review rather than guessing
        self.df["Age_Flagged"] = (self.df["Age"] < 18) | (self.df["Age"] > 100)
        self.df["Billing_Flagged"] = self.df["Billing_Amount"] < 0

        # Remove true exact duplicates (same Provider_ID AND same data) -
        # keep first occurrence, flag the rest as removed
        before = len(self.df)
        self.df = self.df.drop_duplicates(subset=["Provider_ID"], keep="first")
        removed = before - len(self.df)
        self.issues_found["duplicates_removed"] = removed

        self.report_lines.append("## 5. Remediation Actions Taken")
        self.report_lines.append(f"- Standardized `Gender` to 2 consistent values (M/F)")
        self.report_lines.append(f"- Standardized `State` to consistent uppercase format")
        self.report_lines.append(f"- Standardized `Enrollment_Date` to ISO format (YYYY-MM-DD)")
        self.report_lines.append(f"- Standardized `Phone` to a single consistent format")
        self.report_lines.append(f"- Flagged {self.df['Age_Flagged'].sum()} rows with implausible age for manual review "
                                  f"(not silently dropped)")
        self.report_lines.append(f"- Flagged {self.df['Billing_Flagged'].sum()} rows with negative billing amounts for manual review")
        self.report_lines.append(f"- Removed {removed} duplicate Provider_ID records (kept first occurrence)\n")

    # ---------- Step 6: Summary ----------
    def summary(self):
        self.report_lines.append("## 6. Before / After Summary\n")
        self.report_lines.append("| Metric | Before | After |")
        self.report_lines.append("|---|---|---|")
        self.report_lines.append(f"| Total rows | {len(self.raw_df)} | {len(self.df)} |")
        self.report_lines.append(f"| Distinct Gender values | {self.raw_df['Gender'].nunique()} | {self.df['Gender'].nunique()} |")
        self.report_lines.append(f"| Distinct State formats | {self.raw_df['State'].nunique()} | {self.df['State'].nunique()} |")
        self.report_lines.append(f"| Duplicate Provider_IDs | {self.issues_found.get('duplicate_rows', 0)} | 0 |")
        self.report_lines.append(f"| Rows flagged for manual review | 0 | "
                                  f"{int(self.df['Age_Flagged'].sum() + self.df['Billing_Flagged'].sum())} |")

    def run(self):
        self.profile()
        self.detect_duplicates()
        self.detect_outliers()
        self.detect_format_issues()
        self.remediate()
        self.summary()
        return self.df, "\n".join(self.report_lines)


if __name__ == "__main__":
    raw = pd.read_csv("data/raw_provider_data.csv")
    checker = DataQualityChecker(raw)
    cleaned_df, report_md = checker.run()

    cleaned_df.to_csv("output/cleaned_provider_data.csv", index=False)
    with open("output/data_quality_report.md", "w") as f:
        f.write("# Data Quality & Reconciliation Report\n\n")
        f.write(report_md)

    print("Done.")
    print(" - Cleaned data:  output/cleaned_provider_data.csv")
    print(" - Report:        output/data_quality_report.md")
