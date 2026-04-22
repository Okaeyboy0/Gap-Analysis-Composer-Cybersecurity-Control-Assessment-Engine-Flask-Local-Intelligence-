from typing import Dict, List

GAP_BASE_SCORES = {
    "Missing": {"likelihood": 4, "impact": 4},
    "Partial": {"likelihood": 3, "impact": 3},
    "Weak": {"likelihood": 3, "impact": 4},
    "Compliant": {"likelihood": 1, "impact": 1},
}


def clamp_score(value: int, min_value: int = 1, max_value: int = 25) -> int:
    return max(min_value, min(value, max_value))


def label_risk(score: int) -> str:
    if score >= 18:
        return "Critical"
    if score >= 12:
        return "High"
    if score >= 6:
        return "Medium"
    return "Low"


def score_risks(gap_results: List[Dict]) -> List[Dict]:
    scored = []

    for item in gap_results:
        base = GAP_BASE_SCORES.get(item["gap_status"], {"likelihood": 1, "impact": 1})
        weight = int(item.get("weight", 3))

        likelihood = base["likelihood"]
        impact = base["impact"]

        weighted_score = clamp_score((likelihood * impact) + (weight - 3))
        risk_label = label_risk(weighted_score)

        updated = item.copy()
        updated["likelihood"] = likelihood
        updated["impact"] = impact
        updated["risk_score"] = weighted_score
        updated["risk_label"] = risk_label
        scored.append(updated)

    return scored