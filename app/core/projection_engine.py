from typing import Dict, List

STATUS_POINTS = {
    "Compliant": 10,
    "Partial": 6,
    "Weak": 3,
    "Missing": 0,
}


def calculate_current_posture(results: List[Dict]) -> int:
    if not results:
        return 0

    total_possible = len(results) * 10
    current_points = sum(STATUS_POINTS.get(item["gap_status"], 0) for item in results)
    return round((current_points / total_possible) * 100)


def calculate_projected_posture(results: List[Dict]) -> int:
    if not results:
        return 0

    total_possible = len(results) * 10
    projected_points = len(results) * 10
    return round((projected_points / total_possible) * 100)


def summarize_projection(results: List[Dict]) -> Dict:
    current_posture = calculate_current_posture(results)
    projected_posture = calculate_projected_posture(results)
    improvement = projected_posture - current_posture

    risk_counts = {"Low": 0, "Medium": 0, "High": 0, "Critical": 0}
    gap_counts = {"Compliant": 0, "Partial": 0, "Weak": 0, "Missing": 0}

    for item in results:
        risk_counts[item["risk_label"]] = risk_counts.get(item["risk_label"], 0) + 1
        gap_counts[item["gap_status"]] = gap_counts.get(item["gap_status"], 0) + 1

    compliant_count = gap_counts["Compliant"]
    compliance_percentage = round((compliant_count / len(results)) * 100) if results else 0

    return {
        "current_posture": current_posture,
        "projected_posture": projected_posture,
        "improvement": improvement,
        "risk_counts": risk_counts,
        "gap_counts": gap_counts,
        "total_controls": len(results),
        "compliance_percentage": compliance_percentage,
    }