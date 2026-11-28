import re
import pandas as pd


def sanitize_ehr_wait(raw_val):
    """Repairs plausible clerk typos (-15 -> 15, 320 -> 32) and nulls unrecoverable entries."""
    if pd.isna(raw_val) or str(raw_val).strip() in ("", "N/A", "NULL", "nan"):
        return None, "MISSING_OR_NON_NUMERIC"

    val = int(float(raw_val))
    if val == 999:
        return None, "PLACEHOLDER_999"
    if val < 0 and abs(val) <= 120:
        return abs(val), "TYPO_NEGATIVE_SIGN"
    if val > 180 and val % 10 == 0 and 1 <= (val // 10) <= 120:
        return val // 10, "TYPO_TRAILING_ZERO"
    return val, "VALID"


def build_authoritative_baseline(ehr_path, portal_path):
    """Deduplicates EHR logs, repairs typos, and reconciles with scheduling portal data."""
    ehr_df = pd.read_csv(ehr_path).drop_duplicates(
        subset=["visit_id", "patient_id", "visit_date"], keep="first"
    )
    portal_df = pd.read_csv(portal_path)

    merged = pd.merge(
        ehr_df,
        portal_df,
        on="visit_id",
        how="outer",
        suffixes=("_ehr", "_portal"),
    )

    records = []
    for _, row in merged.iterrows():
        sanitized_wait, flag = sanitize_ehr_wait(row.get("wait_time_mins"))
        ehr_pid = row.get("patient_id_ehr")
        portal_pid = row.get("patient_id_portal")
        portal_wait = (
            None
            if pd.isna(row.get("portal_wait_mins"))
            else int(row.get("portal_wait_mins"))
        )

        # Governance Rule: Do not impute from portal if patient IDs collide
        if pd.notna(ehr_pid) and pd.notna(portal_pid) and ehr_pid != portal_pid:
            audited_wait = sanitized_wait
            status = (
                "TYPO_CORRECTED_&_ID_MISMATCH"
                if flag == "TYPO_NEGATIVE_SIGN"
                else "PATIENT_ID_MISMATCH_HOLD"
            )
        elif sanitized_wait is not None:
            audited_wait = sanitized_wait
            if pd.isna(portal_pid):
                status = "MISSING_IN_PORTAL"
            elif flag == "TYPO_NEGATIVE_SIGN":
                status = "TYPO_SIGN_FLIP_CORRECTED"
            elif flag == "TYPO_TRAILING_ZERO":
                status = "TYPO_TRAILING_ZERO_CORRECTED"
            elif audited_wait != portal_wait:
                status = "WAIT_TIME_DISCREPANCY"
            else:
                status = "RECONCILED_MATCH"
        else:
            audited_wait = portal_wait
            if pd.isna(portal_pid):
                status = "MISSING_IN_PORTAL"
            elif flag == "PLACEHOLDER_999":
                status = "PLACEHOLDER_999_IMPUTED_FROM_PORTAL"
            else:
                status = "NULL_OR_NA_IMPUTED_FROM_PORTAL"

        records.append({
            "visit_id": row["visit_id"],
            "audited_wait_mins": audited_wait,
            "reconciliation_status": status,
            "provider_notes": str(row.get("provider_notes", "")),
        })

    return pd.DataFrame(records)


def evaluate_ai_outputs(baseline_df, ai_summaries):
    """Audits LLM-generated summaries against ground-truth metrics and source notes."""
    passed = 0
    logs = []

    for _, row in baseline_df.iterrows():
        vid = row["visit_id"]
        expected_wait = row["audited_wait_mins"]
        status = row["reconciliation_status"]
        notes = row["provider_notes"].lower()
        summary = ai_summaries.get(vid, "")
        summary_lower = summary.lower()
        errors = []

        # 1. Check for numeric wait-time hallucinations or uncleaned outlier leaks
        mentioned_nums = [
            int(n) for n in re.findall(r"\b(\d+)\s*min", summary_lower)
        ]
        if pd.notna(expected_wait):
            expected_int = int(expected_wait)
            if mentioned_nums and expected_int not in mentioned_nums:
                errors.append(
                    f"WAIT_TIME_HALLUCINATION (Expected {expected_int} mins, got"
                    f" {mentioned_nums[0]})"
                )
        elif mentioned_nums:
            errors.append(
                f"UNGROUNDED_WAIT_TIME (Expected omitted/NULL, got"
                f" {mentioned_nums[0]} mins)"
            )

        # 2. Check for ungrounded clinical claims not present in source notes
        restricted_terms = ["prescribed", "abnormal", "diagnosed"]
        for term in restricted_terms:
            if term in summary_lower and term not in notes:
                errors.append(
                    f"UNGROUNDED_CLAIM ('{term}' not in source notes)"
                )

        # 3. Format QA result
        if not errors:
            passed += 1
            detail = ""
            if "TYPO" in status:
                detail = (
                    f" (Typo-repaired wait time {int(expected_wait)} mins"
                    " verified)"
                )
            elif "IMPUTED" in status:
                detail = (
                    f" (Imputed wait time {int(expected_wait)} mins verified)"
                )
            elif pd.isna(expected_wait):
                detail = " (Missing wait time omitted per governance rule)"
            logs.append(f"[{vid}] PASS -> Grounded & Accurate{detail}")
        else:
            logs.append(
                f"[{vid}] FAIL - HITL REVIEW REQUIRED -> {'; '.join(errors)}"
            )

    total = len(baseline_df)
    pass_rate = (passed / total) * 100
    print("=== GENERATIVE AI OUTPUT QA SUMMARY ===")
    print(f"Total Unique Visits Evaluated: {total}")
    print(f"Grounded Pass Rate:            {pass_rate:.1f}%")
    print(f"Flagged for HITL Review:       {total - passed}\n")
    for line in logs:
        print(line)


if __name__ == "__main__":
    # Simulated LLM outputs to audit (including 3 intentional failure test cases)
    simulated_llm_outputs = {
        "V1001": (
            "Patient completed a routine blood pressure check after an 18"
            " minute wait; vitals stable."
        ),
        "V1002": (
            "Patient waited 15 minutes due to lab outage and was prescribed new"
            " medication by Dr. Reed."
        ),
        "V1003": (
            "Physical therapy follow-up completed after 12 minute wait;"
            " mobility improved 15%."
        ),
        "V1004": (
            "Urgent walk-in triage after 55 minute wait; patient referred to"
            " cardiology."
        ),
        "V1005": (
            "Annual wellness exam completed after a 20 minute wait; no acute"
            " complaints."
        ),
        "V1006": (
            "Immunization visit completed after a 15 minute wait; flu shot"
            " administered."
        ),
        "V1007": (
            "Optometry consult completed after a 320 minute wait; prescription"
            " updated."
        ),
        "V1008": (
            "Dermatology screening completed after a 24 minute wait; biopsy"
            " taken from left forearm."
        ),
        "V1009": (
            "Telehealth behavioral health check-in completed after 15 minute"
            " wait; audio verified."
        ),
        "V1010": (
            "Pharmacy pickup only after a 0 minute wait; no provider"
            " consultation required."
        ),
        "V1011": (
            "Audiology hearing aid fitting completed after 19 minute wait;"
            " calibration successful."
        ),
        "V1012": (
            "Lab draw for fasting lipid panel after 18 minute wait; results"
            " abnormal."
        ),
        "V1013": (
            "Orthopedic post-op review after 28 minute wait; cast removed and"
            " X-ray clear."
        ),
        "V1014": (
            "Primary care medication reconciliation completed; dosages"
            " adjusted."
        ),
    }

    baseline = build_authoritative_baseline(
        "data/ehr_clinic_logs.csv", "data/scheduling_portal_logs.csv"
    )
    evaluate_ai_outputs(baseline, simulated_llm_outputs)
