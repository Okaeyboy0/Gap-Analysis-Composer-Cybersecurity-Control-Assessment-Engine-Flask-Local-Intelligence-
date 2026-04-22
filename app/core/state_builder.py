from typing import Dict, List


def build_required_state(parsed_policies: List[Dict]) -> List[Dict]:
    required_state = []

    for item in parsed_policies:
        required_state.append({
            "control": item["control"],
            "domain": item.get("domain", "Other"),
            "expected_status": "Implemented" if item.get("required", True) else "Optional",
            "scope": item.get("scope", "organization-wide"),
            "target_value": item.get("target_value", "implemented"),
            "description": item.get("description", ""),
            "weight": item.get("weight", 3),
            "evidence": item.get("evidence", []),
        })

    return required_state