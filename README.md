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
