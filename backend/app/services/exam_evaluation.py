"""Reusable result calculation driven by a tenant's saved criteria."""

def calculate_student_result(student_marks, result_criteria, compulsory_subjects=()):
    """Calculate a result from [{name,total,obtained,pass}] and saved criteria."""
    subjects = student_marks
    total_marks = sum(s["total"] for s in subjects)

    if not subjects or total_marks <= 0:
        raise ValueError("Valid exam marks are required")

    # Preserve existing complete-result calculations; missing marks have no
    # confirmed percentage and must never count as a passing zero.
    if any(s["obtained"] is None for s in subjects):
        failed = sum(s["obtained"] is not None and s["obtained"] < s["pass"] for s in subjects)
        return {"percentage": None, "overallPercentage": None, "failed_count": failed, "failedSubjects": failed,
                "failed_compulsory_subjects": [], "failedCompulsorySubjects": [], "result": "INCOMPLETE", "status": "INCOMPLETE", "remarks": "Incomplete results"}

    obtained_marks = sum(s["obtained"] for s in subjects)

    percentage = (obtained_marks / total_marks) * 100

    failed_count = sum(
        1 for subject in subjects
        if subject["obtained"] < subject["pass"]
    )

    compulsory = {s if isinstance(s, str) else s.get("name") for s in compulsory_subjects}
    failed_compulsory = [s.get("name", "") for s in subjects
                         if s.get("name") in compulsory and s["obtained"] < s["pass"]]
    criteria = result_criteria
    get = criteria.get if isinstance(criteria, dict) else lambda key, default=None: getattr(criteria, key, default)
    passed = percentage >= float(get("pass_percentage", 50)) and failed_count <= int(get("allowed_failed_subjects", 0))
    if get("require_compulsory_subjects_pass", True) and failed_compulsory:
        passed = False
    remarks = (f"Failed compulsory subject ({', '.join(failed_compulsory)})" if failed_compulsory and get("require_compulsory_subjects_pass", True)
               else "Passed" if passed else "Failed overall percentage" if percentage < float(get("pass_percentage", 50))
               else "Too many failed subjects")
    return {
        "percentage": round(percentage, 2),
        "failed_count": failed_count,
        "result": "PASSED" if passed else "FAILED",
        "overallPercentage": round(percentage, 2), "failedSubjects": failed_count,
        "failed_compulsory_subjects": failed_compulsory, "failedCompulsorySubjects": failed_compulsory,
        "status": "PASS" if passed else "FAIL", "remarks": remarks,
    }


def evaluate_result(subjects, result_criteria=None, compulsory_subjects=()):
    """Compatibility name retained for existing report callers."""
    return calculate_student_result(subjects, result_criteria or {"pass_percentage": 50,
        "allowed_failed_subjects": 0, "require_compulsory_subjects_pass": True}, compulsory_subjects)
