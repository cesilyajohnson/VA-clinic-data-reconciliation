-- ============================================================================
-- Project: VA Clinic Wait-Time Reconciliation & Authoritative Baseline
-- Author: Cesilya A. Johnson
-- Purpose: Deduplicate EHR logs, reconcile wait times against scheduling portal
--          records, flag anomalies, and produce an authoritative dataset for AI QA.
-- ============================================================================

-- Step 1: Deduplicate EHR clinic records using ROW_NUMBER()
WITH deduplicated_ehr AS (
    SELECT 
        visit_id,
        clinic_name,
        patient_id,
        visit_date,
        wait_time_mins,
        provider_notes,
        ROW_NUMBER() OVER (
            PARTITION BY visit_id, patient_id, visit_date 
            ORDER BY visit_id
        ) AS row_num
    FROM ehr_clinic_logs
),

clean_ehr AS (
    SELECT 
        visit_id,
        clinic_name,
        patient_id,
        visit_date,
        wait_time_mins,
        provider_notes
    FROM deduplicated_ehr
    WHERE row_num = 1
)

-- Step 2: Full Outer Join to reconcile EHR logs with Scheduling Portal records
SELECT 
    COALESCE(e.visit_id, s.visit_id) AS reconciled_visit_id,
    COALESCE(e.clinic_name, s.clinic_name) AS clinic_name,
    COALESCE(e.patient_id, s.patient_id) AS patient_id,
    COALESCE(e.visit_date, s.visit_date) AS visit_date,
    e.wait_time_mins AS ehr_wait_mins,
    s.portal_wait_mins AS portal_wait_mins,
    COALESCE(e.wait_time_mins, s.portal_wait_mins) AS authoritative_wait_mins,
    e.provider_notes,
    -- Step 3: Exception & Data-Quality Flagging
    CASE 
        WHEN e.visit_id IS NULL THEN 'MISSING_IN_EHR'
        WHEN s.visit_id IS NULL THEN 'MISSING_IN_PORTAL'
        WHEN e.wait_time_mins IS NULL THEN 'NULL_EHR_WAIT_TIME_IMPUTED'
        WHEN e.wait_time_mins <> s.portal_wait_mins THEN 'WAIT_TIME_DISCREPANCY'
        ELSE 'RECONCILED_MATCH'
    END AS reconciliation_status
FROM clean_ehr e
FULL OUTER JOIN scheduling_portal_logs s
    ON e.patient_id = s.patient_id 
    AND e.visit_date = s.visit_date
ORDER BY visit_date, reconciled_visit_id;
