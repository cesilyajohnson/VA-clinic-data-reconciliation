# VA Clinic Data Reconciliation & Generative AI Output QA

## Project Overview
VA Clinic Data Reconciliation & AI Output QA
This project focuses on cleaning, validating, and aligning clinic‑level operational data while applying quality assurance to generative AI outputs that assist in summarizing or interpreting that data. The objective is simple—ensure numerical accuracy, eliminate data drift, and maintain operational integrity across VA clinic datasets.

Data Reconciliation:
The repository demonstrates a workflow for comparing multiple data sources—clinic rosters, schedules, provider lists, and operational metrics—to identify mismatches. Think of it like solving a system of equations: each dataset is a variable, and reconciliation is the process of ensuring all variables satisfy the same constraints.

Generative AI Output QA:
AI tools can summarize or transform data, but they sometimes hallucinate or misinterpret values. The project outlines a method for verifying AI‑generated text against ground‑truth numerical data, much like checking a student’s work by recalculating each step.
Operational Context 
From an intelligence standpoint, the workflow resembles a data validation cycle used in field reporting:

Collect raw inputs from multiple sources.
Cross‑verify each data point.
Flag anomalies—anything that deviates from expected patterns.
Assess AI outputs for accuracy, bias, or missing information.
Produce a final, verified report suitable for leadership decision‑making.
This mirrors the discipline of reconciling HUMINT, SIGINT, and GEOINT streams—each source must be checked against the others to avoid operational blind spots.

Why This Matters
Clinic operations depend on accurate rosters and schedules.
AI tools can accelerate analysis, but only if their outputs are checked with mathematical rigor.
Quality assurance protects against incorrect summaries, which could misinform staffing, patient flow, or resource allocation.
In short: the project strengthens the reliability of both human and machine‑generated information, ensuring the VA’s operational picture remains clear and trustworthy.

This project demonstrates an end-to-end analytical and quality assurance workflow designed for federal healthcare operations:
1. **Multi-Source Data Reconciliation (SQL):** Deduplicates electronic health record (EHR) logs, reconciles wait-time metrics and patient identifiers against scheduling portal data, repairs invalid/outlier entries via portal imputation, flags cross-system exceptions, and establishes an authoritative baseline.
2. **Human-in-the-Loop (HITL) AI Output Evaluation (Python):** Audits LLM-generated visit summaries against the authoritative SQL baseline to detect numerical hallucinations, ungrounded clinical claims, and unverified records before release.

## Repository Structure
* `data/ehr_clinic_logs.csv` – Simulated raw EHR visit records containing duplicate entries, null/non-numeric values, negative timestamps, and placeholder outliers.
* `data/scheduling_portal_logs.csv` – Simulated scheduling portal logs used as secondary ground truth for wait-time imputation and cross-system validation.
* `sql/reconcile_clinic_data.sql` – SQL script using CTEs, `ROW_NUMBER()`, `FULL OUTER JOIN`, and `CASE` logic for identity validation, outlier imputation, and exception reporting.
* `python/evaluate_ai_outputs.py` – Python (`pandas`) script validating AI-generated text against ground-truth metrics and generating a HITL audit log.

## Key Analytical Findings
* **Data Quality & Traceability:** Identified and resolved a **12.5% duplicate rate** (2 duplicate rows across 16 raw EHR records) and a **57.1% anomaly/exception rate** across 14 unique visits—automatically repairing **4 invalid EHR wait times** (`NULL`, `320`, `N/A`, `999`) via portal imputation, reconciling **1 wait-time discrepancy** (`V1002`), and isolating **3 high-risk cross-system exceptions** (**2 patient ID collisions** and **1 unlogged portal visit**) for governance review.
* **AI Grounding QA:** Automated validation caught a **21.4% failure rate** (3 of 14 unique visits flagged) in simulated AI summaries—catching an uncleaned outlier leak (`320` mins), a numerical wait-time hallucination (`15` vs. `42` mins), and an identity collision hold—routing affected records for human-in-the-loop correction before release.

## Sample Outputs (Before & After QA)

### 1. SQL Reconciled Output Table
After removing duplicate EHR rows (`V1002`, `V1008`), repairing clerk data-entry typos (`-15` -> `15`, `320` -> `32`), and joining both systems, the SQL query produces this authoritative audit table:

| reconciled_visit_id | clinic_name | ehr_patient_id | portal_patient_id | raw_ehr_wait | portal_wait_mins | audited_wait_mins | reconciliation_status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| V1001 | Temple VA Outpatient | P901 | P901 | 18 | 18 | 18 | RECONCILED_MATCH |
| V1002 | Temple VA Outpatient | P902 | P902 | 42 | 25 | 42 | WAIT_TIME_DISCREPANCY |
| V1003 | Waco VA Clinic | P903 | P903 | 12 | 12 | 12 | RECONCILED_MATCH |
| V1004 | Waco VA Clinic | P904 | P904 | 55 | 55 | 55 | RECONCILED_MATCH |
| V1005 | Killeen VA Annex | P905 | P905 | NULL | 20 | 20 | NULL_OR_NA_IMPUTED_FROM_PORTAL |
| V1006 | Killeen VA Annex | P906 | P999 | -15 | 30 | 15 | TYPO_CORRECTED_&_ID_MISMATCH |
| V1007 | Temple VA Outpatient | P907 | P907 | 320 | 35 | 32 | TYPO_TRAILING_ZERO_CORRECTED |
| V1008 | Temple VA Outpatient | P908 | P908 | 24 | 24 | 24 | RECONCILED_MATCH |
| V1009 | Waco VA Clinic | P909 | P909 | N/A | 15 | 15 | NULL_OR_NA_IMPUTED_FROM_PORTAL |
| V1010 | Waco VA Clinic | P910 | P910 | 0 | 0 | 0 | RECONCILED_MATCH |
| V1011 | Killeen VA Annex | P911 | P988 | 19 | 22 | 19 | PATIENT_ID_MISMATCH_HOLD |
| V1012 | Killeen VA Annex | P912 | P912 | 999 | 18 | 18 | PLACEHOLDER_999_IMPUTED_FROM_PORTAL |
| V1013 | Temple VA Outpatient | P913 | P913 | 28 | 28 | 28 | RECONCILED_MATCH |
| V1014 | Waco VA Clinic | P914 | NULL | NULL | NULL | NULL | MISSING_IN_PORTAL |

### 2. Python AI Output Evaluation Log
When `python/evaluate_ai_outputs.py` audits the AI-generated summaries against the authoritative table above, it outputs this QA report:

```text
=== GENERATIVE AI OUTPUT QA SUMMARY ===
Total Unique Visits Evaluated: 14
Grounded Pass Rate:            78.6%
Flagged for HITL Review:       3

[V1001] PASS -> Grounded & Accurate
[V1002] FAIL - HITL REVIEW REQUIRED -> WAIT_TIME_HALLUCINATION (Expected 42 mins, got 15); UNGROUNDED_CLAIM ('prescribed' not in source notes)
[V1003] PASS -> Grounded & Accurate
[V1004] PASS -> Grounded & Accurate
[V1005] PASS -> Grounded & Accurate (Imputed wait time 20 mins verified)
[V1006] PASS -> Grounded & Accurate (Typo-repaired wait time 15 mins verified)
[V1007] FAIL - HITL REVIEW REQUIRED -> WAIT_TIME_HALLUCINATION (Expected 32 mins, got 320)
[V1008] PASS -> Grounded & Accurate
[V1009] PASS -> Grounded & Accurate (Imputed wait time 15 mins verified)
[V1010] PASS -> Grounded & Accurate (Zero-minute pharmacy pickup verified)
[V1011] PASS -> Grounded & Accurate
[V1012] FAIL - HITL REVIEW REQUIRED -> UNGROUNDED_CLAIM ('abnormal' not in source notes)
[V1013] PASS -> Grounded & Accurate
[V1014] PASS -> Grounded & Accurate (Missing wait time omitted per governance rule)
```
