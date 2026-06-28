# Data Quality & Reconciliation Report

## 1. Dataset Profile (Before Cleaning)

- Total rows: **2040**
- Total columns: **11**

### Missing Values by Column
- `Age`: 40 missing (1.96%)
- `Specialty`: 60 missing (2.94%)
- `Phone`: 101 missing (4.95%)
- `Billing_Amount`: 81 missing (3.97%)

## 2. Duplicate Records
- Found **80** rows sharing a Provider_ID with at least one other row.

## 3. Outlier Detection
- Age outside plausible range (18-100): **15** rows
- Negative billing amounts (impossible): **10** rows

## 4. Format Inconsistencies
- `Gender` column has **8** distinct raw values representing only 2 real categories: ['Male', 'Female', 'M', 'female', 'F', 'male', 'FEMALE', 'MALE']
- `State` column has **19** raw distinct values due to inconsistent casing (should be 10 unique states)

## 5. Remediation Actions Taken
- Standardized `Gender` to 2 consistent values (M/F)
- Standardized `State` to consistent uppercase format
- Standardized `Enrollment_Date` to ISO format (YYYY-MM-DD)
- Standardized `Phone` to a single consistent format
- Flagged 15 rows with implausible age for manual review (not silently dropped)
- Flagged 10 rows with negative billing amounts for manual review
- Removed 40 duplicate Provider_ID records (kept first occurrence)

## 6. Before / After Summary

| Metric | Before | After |
|---|---|---|
| Total rows | 2040 | 2000 |
| Distinct Gender values | 8 | 2 |
| Distinct State formats | 19 | 10 |
| Duplicate Provider_IDs | 80 | 0 |
| Rows flagged for manual review | 0 | 25 |