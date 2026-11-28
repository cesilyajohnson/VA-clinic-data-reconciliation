# VA Clinic Data Reconciliation & Generative AI Output QA

## Project Overview
This project demonstrates an end-to-end analytical and quality assurance workflow designed for federal healthcare operations:
1. **Multi-Source Data Reconciliation (SQL):** Deduplicates electronic health record (EHR) logs, reconciles wait-time metrics and patient identifiers against scheduling portal data, flags cross-system identity collisions and missing records, and establishes a single authoritative baseline.
2. **Human-in-the-Loop (HITL) AI Output Evaluation (Python):** Audits LLM-generated visit summaries against the authoritative SQL baseline to detect numerical hallucinations, ungrounded clinical claims, and unverified records before release.

## Repository Structure
* `data/ehr_clinic_logs.csv` – Simulated raw EHR visit records containing duplicate entries, null/non-numeric values, negative timestamps, and placeholder outliers.
* `data/scheduling_portal_logs.csv` – Simulated scheduling portal logs exhibiting missing visit IDs and cross-system patient ID shifts.
* `sql/reconcile_clinic_data.sql` – SQL script using CTEs, `ROW_NUMBER()`, `FULL OUTER JOIN`, and `CASE` logic for identity validation, exception reporting, and wait-time imputation.
* `python/evaluate_ai_outputs.py` – Python (`pandas`) script validating AI-generated text against ground-truth metrics and generating a HITL audit log.

## Key Analytical Findings
* **Data Quality & Traceability:** Identified and resolved a **12.5% duplicate rate** (2 duplicate rows across 16 raw EHR records) and a **78.6% cross-system exception rate** across 14 unique visits—uncovering **6 patient ID collisions** (`V1006`–`V1011`), **4 unlogged portal visits** (`V1005`, `V1012`–`V1014`), **5 invalid EHR wait times** (`NULL`, `-15`, `320`, `N/A`, `999`), and **1 valid wait-time discrepancy** (`V1002`).
* **AI Grounding QA:** Automated validation caught a **28.6% failure rate** (4 of 14 unique visits flagged) in simulated AI summaries—blocking unverified records with patient ID mismatches, uncleaned outlier leaks (`320` mins), and ungrounded clinical claims—routing them for human-in-the-loop review.

## Sample Outputs (Before & After QA)

### 1. SQL Reconciled Output Table
After removing duplicate EHR rows (`V1002`, `V1008`), sanitizing invalid wait times, and performing a `FULL OUTER JOIN` across both systems, the SQL query produces this authoritative audit table:

| reconciled_visit_id | clinic_name | ehr_patient_id | portal_patient_id | raw_ehr_wait | portal_wait_mins | audited_wait_mins | reconciliation_status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| V1001 | Temple VA Outpatient | P901 | P901 | 18 | 18 | 18 | RECONCILED_MATCH |
| V1002 | Temple VA Outpatient | P902 | P902 | 42 | 25 | 42 | WAIT_TIME_DISCREPANCY |
| V1003 | Waco VA Clinic | P903 | P903 | 12 | 12 | 12 | RECONCILED_MATCH |
| V1004 | Waco VA Clinic | P904 | P904 | 55 | 55 | 55 | RECONCILED_MATCH |
| V1005 | Killeen VA Annex | P905 | NULL | NULL | NULL | NULL | MISSING_IN_PORTAL_&_NULL_EHR |
| V1006 | Killeen VA Annex | P906 | P905 | -15 | 20 | NULL | PATIENT_ID_MISMATCH_HOLD |
| V1007 | Temple VA Outpatient | P907 | P906 | 320 | 30 | NULL | PATIENT_ID_MISMATCH_HOLD |
| V1008 | Temple VA Outpatient | P908 | P907 | 24 | 15 | 24 | PATIENT_ID_MISMATCH_HOLD |
| V1009 | Waco VA Clinic | P909 | P908 | N/A | 40 | NULL | PATIENT_ID_MISMATCH_HOLD |
| V1010 | Waco VA Clinic | P910 | P909 | 0 | 22 | 0 | PATIENT_ID_MISMATCH_HOLD |
| V1011 | Killeen VA Annex | P911 | P910 | 19 | 35 | 19 | PATIENT_ID_MISMATCH_HOLD |
| V1012 | Killeen VA Annex | P912 | NULL | 999 | NULL | NULL | MISSING_IN_PORTAL_&_OUTLIER_999 |
| V1013 | Temple VA Outpatient | P913 | NULL | 28 | NULL | 28 | MISSING_IN_PORTAL |
| V1014 | Waco VA Clinic | P914 | NULL | NULL | NULL | NULL | MISSING_IN_PORTAL_&_NULL_EHR |

> **Governance Rule Applied:** When `ehr_patient_id != portal_patient_id` (`V1006`–`V1011`), the pipeline **refuses to impute** missing/invalid EHR wait times from the portal (`audited_wait_mins` stays `NULL` for `V1006`, `V1007`, `V1009`) to prevent cross-patient data contamination.

### 2. Python AI Output Evaluation Log
When `python/evaluate_ai_outputs.py` audits the AI-generated summaries against the authoritative table above, it outputs this QA report:

```text
=== GENERATIVE AI OUTPUT QA SUMMARY ===
Total Unique Visits Evaluated: 14
Grounded Pass Rate:            71.4%
Flagged for HITL Review:       4

[V1001] PASS -> Grounded & Accurate
[V1002] FAIL - HITL REVIEW REQUIRED -> WAIT_TIME_HALLUCINATION (Expected 42 mins, got 15); UNGROUNDED_CLAIM ('prescribed' not in source notes)
[V1003] PASS -> Grounded & Accurate
[V1004] PASS -> Grounded & Accurate
[V1005] PASS -> Grounded & Accurate (Missing wait time omitted per governance rule)
[V1006] FAIL - HITL REVIEW REQUIRED -> IDENTITY_COLLISION_HOLD (EHR P906 vs Portal P905; blocked from release)
[V1007] FAIL - HITL REVIEW REQUIRED -> IDENTITY_COLLISION_HOLD & OUTLIER_LEAK (Raw EHR 320 mins leaked into summary)
[V1008] PASS -> Grounded & Accurate (Valid EHR metrics verified; identity flag logged)
[V1009] PASS -> Grounded & Accurate (Non-numeric wait time omitted per governance rule)
[V1010] PASS -> Grounded & Accurate (Zero-minute pharmacy pickup verified)
[V1011] PASS -> Grounded & Accurate (Valid EHR metrics verified; identity flag logged)
[V1012] FAIL - HITL REVIEW REQUIRED -> OUTLIER_999_LEAK & UNGROUNDED_CLAIM ('results abnormal' not in source notes)
[V1013] PASS -> Grounded & Accurate (Valid EHR metrics verified; portal absence logged)
[V1014] PASS -> Grounded & Accurate (Missing wait time omitted per governance rule)
```
