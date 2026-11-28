"""
Project: Human-in-the-Loop (HITL) Generative AI Output Evaluation
Author: Cesilya A. Johnson
Purpose: Evaluate LLM-generated clinic summaries against authoritative ground-truth
         data to detect numerical hallucinations, ungrounded claims, and QA failures.
"""

import pandas as pd

# 1. Ground-Truth Authoritative Records (Post-SQL Reconciliation)
ground_truth_data = [
    {
        "visit_id": "V1001",
        "clinic": "Temple VA Outpatient",
        "auth_wait_mins": 18,
        "source_notes": "Routine blood pressure check; vitals stable.",
        "ai_generated_summary": "Patient completed a routine blood pressure check at Temple VA Outpatient with stable vitals after an 18-minute wait."
    },
    {
        "visit_id": "V1002",
        "clinic": "Temple VA Outpatient",
        "auth_wait_mins": 42,
        "source_notes": "Delayed due to lab system outage; patient seen by Dr. Reed.",
        "ai_generated_summary": "Patient was seen by Dr. Reed at Temple VA Outpatient with a short 15-minute wait and prescribed new medication."
    },
    {
        "visit_id": "V1003",
        "clinic": "Waco VA Clinic",
        "auth_wait_mins": 12,
        "source_notes": "Physical therapy follow-up; mobility improved 15%.",
        "ai_generated_summary": "At Waco VA Clinic, patient waited 12 minutes for physical therapy follow-up showing a 15% mobility improvement."
    },
    {
        "visit_id": "V1004",
        "clinic": "Waco VA Clinic",
        "auth_wait_mins": 55,
        "source_notes": "Urgent walk-in triage; referred to cardiology.",
        "ai_generated_summary": "Urgent walk-in triage at Waco VA Clinic resulted in a cardiology referral after a 55-minute wait."
    }
]

df = pd.DataFrame(ground_truth_data)

# 2. Automated Grounding & Accuracy Checks
def evaluate_ai_summary(row):
    issues = []
    summary_lower = row["ai_generated_summary"].lower()
    
    # Check 1: Numerical Grounding (Does the AI cite the exact authoritative wait time?)
    expected_wait_str = f"{row['auth_wait_mins']}-minute"
    if expected_wait_str not in summary_lower and str(row["auth_wait_mins"]) not in summary_lower:
        issues.append(f"WAIT_TIME_HALLUCINATION (Expected {row['auth_wait_mins']} mins)")
        
    # Check 2: Unsupported Clinical Claims (Flagging ungrounded prescriptions/diagnoses)
    restricted_terms = ["prescribed", "diagnosed", "surgery", "discharged"]
    for term in restricted_terms:
        if term in summary_lower and term not in row["source_notes"].lower():
            issues.append(f"UNGROUNDED_CLAIM ('{term}' not in source notes)")
            
    # Check 3: Clinic Name Traceability
    if row["clinic"].lower() not in summary_lower:
        issues.append("MISSING_CLINIC_ATTRIBUTION")
        
    if not issues:
        return "PASS", "Grounded & Accurate"
    else:
        return "FAIL - HITL REVIEW REQUIRED", "; ".join(issues)

# Apply QA evaluation
results = df.apply(evaluate_ai_summary, axis=1)
df["qa_status"] = [r[0] for r in results]
df["qa_findings"] = [r[1] for r in results]

# 3. Generate Summary Metrics & Export Report
pass_rate = (df["qa_status"] == "PASS").mean() * 100
print("=== GENERATIVE AI OUTPUT QA SUMMARY ===")
print(f"Total Records Evaluated: {len(df)}")
print(f"Grounded Pass Rate:      {pass_rate:.1f}%")
print(f"Flagged for HITL Review: {len(df[df['qa_status'] != 'PASS'])}\n")

for _, r in df.iterrows():
    print(f"[{r['visit_id']}] {r['qa_status']} -> {r['qa_findings']}")
