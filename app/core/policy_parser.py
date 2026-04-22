from typing import Dict, List
from app.core.control_library import CONTROL_LIBRARY


def parse_policies(policy_data: List[Dict]) -> List[Dict]:
    parsed = []

    for item in policy_data:
        control = item["control"]
        meta = CONTROL_LIBRARY.get(control, {})

        parsed.append({
            "control": control,
            "domain": item.get("domain", meta.get("domain", "Other")),
            "required": item.get("required", True),
            "description": item.get("description", meta.get("description", "")),
            "scope": item.get("scope", meta.get("default_scope", "organization-wide")),
            "target_value": item.get("target_value", meta.get("target_value", "implemented")),
            "weight": item.get("weight", meta.get("weight", 3)),
            "evidence": item.get("evidence", []),
        })

    return parsed