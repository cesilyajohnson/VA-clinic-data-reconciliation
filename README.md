# VA Clinic Data Reconciliation & Generative AI Output QA

## Project Overview
This project demonstrates an end-to-end analytical and quality assurance workflow designed for federal healthcare operations:
1. **Multi-Source Data Reconciliation (SQL):** Deduplicates electronic health record (EHR) logs, reconciles wait-time metrics against scheduling portal data, flags missing/mismatched records, and establishes a single authoritative baseline.
2. **Human-in-the-Loop (HITL) AI Output Evaluation (Python):** Audits LLM-generated visit summaries against the authoritative SQL baseline to detect numerical hallucinations, ungrounded clinical claims, and source-attribution errors.

## Repository Structure
* `data/ehr_clinic_logs.csv` – Simulated raw EHR visit records containing duplicates and null values.
* `data/scheduling_portal_logs.csv` – Simulated scheduling portal logs with mismatched wait times and IDs.
* `sql/reconcile_clinic_data.sql` – SQL script using CTEs, `ROW_NUMBER()`, `FULL OUTER JOIN`, and `CASE` logic for exception reporting.
* `python/evaluate_ai_outputs.py` – Python (`pandas`) script validating AI-generated text against ground-truth metrics and generating a HITL audit log.

## Key Analytical Findings
* **Data Quality & Traceability:** Identified and resolved a 16.7% duplicate rate and a 33.3% cross-system discrepancy rate (mismatched wait times and missing EHR values) prior to downstream reporting.
* **AI Grounding QA:** Automated validation caught a **25% hallucination rate** in simulated AI summaries (specifically an incorrect wait time of 15 vs. 42 minutes and an ungrounded claim of a medication prescription), routing the record for human-in-the-loop correction before release.
# VA-clinic-data-reconciliation
## Sample Outputs (Before & After QA)

### 1. SQL Reconciled Output Table
After removing duplicate EHR rows (`V1002`) and joining both systems, the SQL query produces this authoritative audit table:

| reconciled_visit_id | clinic_name | patient_id | ehr_wait_mins | portal_wait_mins | authoritative_wait_mins | reconciliation_status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| V1001 | Temple VA Outpatient | P901 | 18 | 18 | 18 | RECONCILED_MATCH |
| V1002 | Temple VA Outpatient | P902 | 42 | 25 | 42 | WAIT_TIME_DISCREPANCY |
| V1003 | Waco VA Clinic | P903 | 12 | 12 | 12 | RECONCILED_MATCH |
| V1004 | Waco VA Clinic | P904 | 55 | 55 | 55 | RECONCILED_MATCH |
| V1005 | Killeen VA Annex | P905 | NULL | 20 | 20 | NULL_EHR_WAIT_TIME_IMPUTED |

### 2. Python AI Output Evaluation Log
When `python/evaluate_ai_outputs.py` audits the AI-generated summaries against the table above, it outputs this QA report:

```text
=== GENERATIVE AI OUTPUT QA SUMMARY ===
Total Records Evaluated: 4
Grounded Pass Rate:      75.0%
Flagged for HITL Review: 1

[V1001] PASS -> Grounded & Accurate
[V1002] FAIL - HITL REVIEW REQUIRED -> WAIT_TIME_HALLUCINATION (Expected 42 mins); UNGROUNDED_CLAIM ('prescribed' not in source notes)
[V1003] PASS -> Grounded & Accurate
[V1004] PASS -> Grounded & Accurate
```
