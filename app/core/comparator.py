from typing import Dict, List

VALID_MATURITY = {"missing", "partial", "weak", "compliant"}

def compare_states(required_state: List[Dict], current_state: List[Dict]) -> List[Dict]:
    current_lookup = {item["control"]: item for item in current_state}
    results = []

    for required in required_state:
        control_name = required["control"]
        current = current_lookup.get(control_name)

        if current is None:
            gap_status = "Missing"
            current_status = "Not Present"
            maturity = "missing"
        else:
            implemented = current.get("implemented", False)
            maturity = str(current.get("maturity", "missing")).strip().lower()

            if maturity not in VALID_MATURITY:
                maturity = "missing"

            if not implemented or maturity == "missing":
                gap_status = "Missing"
                current_status = "Not Implemented"
            elif maturity == "partial":
                gap_status = "Partial"
                current_status = "Partial"
            elif maturity == "weak":
                gap_status = "Weak"
                current_status = "Weak"
            else:
                gap_status = "Compliant"
                current_status = "Implemented"

        results.append({
            "control": control_name,
            "required_status": required["expected_status"],
            "current_status": current_status,
            "gap_status": gap_status,
            "scope": required["scope"],
            "target_value": required["target_value"],
            "description": required["description"],
            "weight": required["weight"],
            "evidence": required.get("evidence", [])
        })

    return results