import csv
import io
import json
from typing import Dict, List


def export_json_payload(summary: Dict, results: List[Dict], extracted_controls: List[Dict]) -> str:
    payload = {
        "summary": summary,
        "extracted_controls": extracted_controls,
        "results": results,
    }
    return json.dumps(payload, indent=2)


def export_csv_payload(results: List[Dict]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Control",
        "Domain",
        "Required",
        "Current",
        "Gap",
        "Risk",
        "Score",
        "Scope",
        "Target Value",
        "Recommendation",
    ])

    for item in results:
        writer.writerow([
            item.get("control", ""),
            item.get("domain", ""),
            item.get("required_status", ""),
            item.get("current_status", ""),
            item.get("gap_status", ""),
            item.get("risk_label", ""),
            item.get("risk_score", ""),
            item.get("scope", ""),
            item.get("target_value", ""),
            item.get("recommendation", ""),
        ])

    return output.getvalue()