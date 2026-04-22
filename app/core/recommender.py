from typing import Dict, List


CONTROL_RECOMMENDATIONS = {
    "ISMS": "Formalize ownership, review cycles, and continuous improvement activities for the ISMS.",
    "Security Framework Alignment": "Map controls to the required frameworks and track alignment gaps with clear remediation owners.",
    "Risk Assessment": "Run structured risk assessments on schedule and document treatment plans and approvals.",
    "Information Classification": "Classify data consistently and enforce handling rules based on sensitivity.",
    "Policy Compliance Enforcement": "Define consequences, accountability, and review points for policy violations.",
    "Security Incident Reporting": "Make incident reporting simple, fast, and mandatory with clear escalation paths.",
    "Access Control": "Tighten access rights using least privilege and role-based review across systems and services.",
    "MFA": "Enable multi-factor authentication for all remote and privileged access paths first, then expand where necessary.",
    "Account Lifecycle Management": "Control provisioning, inactivity, and deprovisioning so stale accounts are removed promptly.",
    "Access Reviews": "Run formal access reviews on schedule and document approvals, removals, and exceptions.",
    "Shared Account Restriction": "Eliminate shared accounts unless explicitly approved and individually monitored.",
    "Logging": "Ensure critical systems generate useful, searchable, and reviewable security logs.",
    "Log Retention": "Retain audit and security logs in line with policy and regulatory needs.",
    "Incident Response": "Strengthen incident response with roles, procedures, investigation playbooks, and post-incident review.",
    "Incident Classification": "Apply severity classification consistently to prioritize response and escalation.",
    "Chain of Custody": "Protect evidentiary integrity through documented chain-of-custody handling.",
    "Vulnerability Management": "Run recurring scans, prioritize findings, and track remediation to closure.",
    "Patch Management": "Apply patches within defined service levels, especially for critical and high-risk vulnerabilities.",
    "Penetration Testing": "Schedule regular penetration testing and feed results into remediation planning.",
    "Asset Inventory": "Maintain an accurate asset inventory with ownership, criticality, and review cadence.",
    "Change Management": "Require testing, approval, logging, and post-change validation for system changes.",
    "System Hardening": "Reduce attack surface with secure baselines and stricter configuration control.",
    "Data Protection": "Apply privacy controls that support lawful processing, transparency, and responsible data handling.",
    "Encryption": "Protect sensitive data with encryption at rest and in transit using approved standards.",
    "Data Subject Rights": "Establish a repeatable process for access, correction, and deletion requests.",
    "Breach Notification": "Implement a breach notification workflow that meets legal reporting timelines.",
    "Data Retention": "Keep data only as long as justified, then dispose of it securely.",
    "Backups": "Automate backups and test restoration regularly so recovery is proven, not assumed.",
    "Business Continuity": "Support continuity planning with BIA, priorities, dependencies, and scenario testing.",
    "Disaster Recovery": "Define recovery objectives and test recovery plans for critical systems.",
    "Service Availability Planning": "Set clear availability and recovery objectives for important services.",
    "Cloud Security": "Apply a cloud security baseline covering provider assurance, access, configuration, and monitoring.",
    "Cloud Misconfiguration Monitoring": "Continuously detect and remediate cloud configuration drift and exposure.",
    "Cloud Backup Assurance": "Verify that cloud-hosted critical data is recoverable and protected.",
    "Acceptable Use": "Clarify acceptable use boundaries and enforce them consistently across staff and devices.",
    "Physical Security": "Improve physical access restrictions for sensitive areas and critical facilities.",
    "Visitor Management": "Track and escort visitors to reduce unauthorized access risk.",
    "CCTV Retention": "Keep CCTV operational and retain footage for the policy-defined period.",
    "Equipment Removal Control": "Require approval and tracking before equipment leaves controlled premises.",
}


def generate_recommendations(results: List[Dict]) -> List[Dict]:
    enriched = []

    for item in results:
        control = item["control"]
        gap_status = item["gap_status"]

        if gap_status == "Compliant":
            recommendation = "Control is meeting the stated requirement. Maintain evidence and review it periodically."
            priority = "Low"
        elif gap_status == "Partial":
            recommendation = (
                CONTROL_RECOMMENDATIONS.get(control, f"Improve the {control.lower()} control to reach full coverage.")
                + " Focus on consistency, coverage, and monitoring."
            )
            priority = item["risk_label"]
        elif gap_status == "Weak":
            recommendation = (
                CONTROL_RECOMMENDATIONS.get(control, f"Strengthen the {control.lower()} control.")
                + " Existing implementation is present but not reliable enough."
            )
            priority = item["risk_label"]
        else:
            recommendation = (
                CONTROL_RECOMMENDATIONS.get(control, f"Implement {control.lower()} from the ground up.")
                + " This requirement is currently absent and should be prioritized."
            )
            priority = item["risk_label"]

        updated = item.copy()
        updated["recommendation"] = recommendation
        updated["priority"] = priority
        enriched.append(updated)

    return enriched