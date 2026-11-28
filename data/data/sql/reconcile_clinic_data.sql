-- ============================================================================
-- Project: VA Clinic Wait-Time Reconciliation & Authoritative Baseline
-- Author: Cesilya A. Johnson
-- Purpose: Deduplicate EHR logs, reconcile wait times against scheduling portal
--          records, flag anomalies, and produce an authoritative dataset for AI QA.
-- ============================================================================
WITH deduplicated_ehr AS (
    SELECT 
        visit_id,
        clinic_name,
        patient_id,
        visit_date,
        wait_time_mins AS raw_ehr_wait,
        provider_notes,
        ROW_NUMBER() OVER (
            PARTITION BY visit_id, patient_id, visit_date 
            ORDER BY visit_id
        ) AS row_num
    FROM ehr_clinic_logs
),
cleaned_ehr AS (
    SELECT 
        visit_id,
        clinic_name,
        patient_id,
        visit_date,
        raw_ehr_wait,
        provider_notes,
        -- Identify and repair plausible clerk typos vs. unrecoverable placeholders
        CASE 
            WHEN raw_ehr_wait IS NULL OR TRIM(CAST(raw_ehr_wait AS VARCHAR)) IN ('', 'N/A', 'NULL') 
                THEN NULL
            WHEN CAST(raw_ehr_wait AS INTEGER) = 999 
                THEN NULL -- Unrecoverable placeholder code
            WHEN CAST(raw_ehr_wait AS INTEGER) < 0 AND ABS(CAST(raw_ehr_wait AS INTEGER)) <= 120 
                THEN ABS(CAST(raw_ehr_wait AS INTEGER)) -- Repairs sign-flip typo (e.g., -15 -> 15)
            WHEN CAST(raw_ehr_wait AS INTEGER) > 180 AND CAST(raw_ehr_wait AS INTEGER) % 10 = 0 
                 AND (CAST(raw_ehr_wait AS INTEGER) / 10) BETWEEN 1 AND 120 
                THEN CAST(raw_ehr_wait AS INTEGER) / 10 -- Repairs trailing-zero typo (e.g., 320 -> 32)
            ELSE CAST(raw_ehr_wait AS INTEGER)
        END AS sanitized_ehr_wait,
        CASE 
            WHEN raw_ehr_wait IS NULL OR TRIM(CAST(raw_ehr_wait AS VARCHAR)) IN ('', 'N/A', 'NULL') 
                THEN 'MISSING_OR_NON_NUMERIC'
            WHEN CAST(raw_ehr_wait AS INTEGER) = 999 
                THEN 'PLACEHOLDER_999'
            WHEN CAST(raw_ehr_wait AS INTEGER) < 0 AND ABS(CAST(raw_ehr_wait AS INTEGER)) <= 120 
                THEN 'TYPO_NEGATIVE_SIGN'
            WHEN CAST(raw_ehr_wait AS INTEGER) > 180 AND CAST(raw_ehr_wait AS INTEGER) % 10 = 0 
                 AND (CAST(raw_ehr_wait AS INTEGER) / 10) BETWEEN 1 AND 120 
                THEN 'TYPO_TRAILING_ZERO'
            ELSE 'VALID'
        END AS ehr_quality_flag
    FROM deduplicated_ehr
    WHERE row_num = 1
)
SELECT 
    COALESCE(e.visit_id, p.visit_id) AS reconciled_visit_id,
    COALESCE(e.clinic_name, p.clinic_name) AS clinic_name,
    e.patient_id AS ehr_patient_id,
    p.patient_id AS portal_patient_id,
    e.raw_ehr_wait,
    p.portal_wait_mins,
    -- Authoritative Wait Time Logic
    CASE 
        -- 1. Block portal imputation if patient IDs collide, unless EHR typo was self-repaired
        WHEN e.patient_id IS NOT NULL AND p.patient_id IS NOT NULL AND e.patient_id <> p.patient_id
            THEN e.sanitized_ehr_wait
        -- 2. Use sanitized/self-repaired EHR value when available
        WHEN e.sanitized_ehr_wait IS NOT NULL 
            THEN e.sanitized_ehr_wait
        -- 3. Impute from portal when EHR is unrecoverable (NULL, N/A, 999) and IDs match
        ELSE p.portal_wait_mins
    END AS audited_wait_mins,
    -- Exception & Reconciliation Status
    CASE 
        WHEN e.visit_id IS NULL THEN 'MISSING_IN_EHR'
        WHEN p.visit_id IS NULL THEN 'MISSING_IN_PORTAL'
        WHEN e.patient_id <> p.patient_id AND e.ehr_quality_flag = 'TYPO_NEGATIVE_SIGN' 
            THEN 'TYPO_CORRECTED_&_ID_MISMATCH'
        WHEN e.patient_id <> p.patient_id 
            THEN 'PATIENT_ID_MISMATCH_HOLD'
        WHEN e.ehr_quality_flag = 'TYPO_NEGATIVE_SIGN' 
            THEN 'TYPO_SIGN_FLIP_CORRECTED'
        WHEN e.ehr_quality_flag = 'TYPO_TRAILING_ZERO' 
            THEN 'TYPO_TRAILING_ZERO_CORRECTED'
        WHEN e.ehr_quality_flag = 'MISSING_OR_NON_NUMERIC' 
            THEN 'NULL_OR_NA_IMPUTED_FROM_PORTAL'
        WHEN e.ehr_quality_flag = 'PLACEHOLDER_999' 
            THEN 'PLACEHOLDER_999_IMPUTED_FROM_PORTAL'
        WHEN e.sanitized_ehr_wait <> p.portal_wait_mins 
            THEN 'WAIT_TIME_DISCREPANCY'
        ELSE 'RECONCILED_MATCH'
    END AS reconciliation_status
FROM cleaned_ehr e
FULL OUTER JOIN scheduling_portal_logs p
    ON e.visit_id = p.visit_id
ORDER BY reconciled_visit_id;
