import re
from typing import Dict, List, Tuple

from app.core.control_library import CONTROL_LIBRARY, DOMAIN_ORDER, REQUIREMENT_WORDS


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value).strip().lower())


def split_statements(policy_text: str) -> List[str]:
    text = (policy_text or "").replace("\r", "\n").strip()
    if not text:
        return []

    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    cleaned = [part.strip(" -•\t") for part in parts if part.strip(" -•\t")]
    return cleaned


def sentence_implies_requirement(sentence: str) -> bool:
    lower = normalize_text(sentence)
    return any(word in lower for word in REQUIREMENT_WORDS)


def score_sentence_for_control(sentence: str, control_name: str, meta: Dict) -> int:
    lower = normalize_text(sentence)
    score = 0

    for pattern in meta.get("patterns", []):
        pattern_lower = normalize_text(pattern)
        if pattern_lower in lower:
            score += 6
            if lower.startswith(pattern_lower) or pattern_lower in lower[:65]:
                score += 2

    if normalize_text(control_name) in lower:
        score += 6

    if sentence_implies_requirement(sentence):
        score += 2

    for anti_pattern in meta.get("anti_patterns", []):
        if normalize_text(anti_pattern) in lower:
            score -= 8

    return score


def infer_scope(sentence: str, default_scope: str) -> str:
    lower = normalize_text(sentence)

    if "all remote and privileged accounts" in lower:
        return "all remote and privileged accounts"
    if "remote and privileged accounts" in lower:
        return "remote and privileged accounts"
    if "privileged accounts" in lower:
        return "privileged accounts"
    if "all user accounts" in lower:
        return "all user accounts"
    if "all users" in lower or "all staff" in lower or "employees" in lower:
        return "all users"
    if "critical systems" in lower:
        return "critical systems"
    if "critical business processes" in lower:
        return "critical business processes"
    if "personal and sensitive data" in lower:
        return "personal and sensitive data"
    if "personal data" in lower:
        return "personal data"
    if "cloud services" in lower or "cloud providers" in lower or "saas" in lower or "paas" in lower or "iaas" in lower:
        return "all cloud environments"
    if "server rooms" in lower or "restricted areas" in lower or "buildings" in lower:
        return "facilities and restricted areas"
    if "all incidents" in lower:
        return "all incidents"
    if "audit logs" in lower:
        return "audit and security logs"

    return default_scope


def infer_target_value(sentence: str, default_target: str) -> str:
    lower = normalize_text(sentence)

    if "12 months" in lower and "log" in lower:
        return "logs retained 12 months"
    if "30 days" in lower and "inactive" in lower:
        return "inactive accounts disabled after 30 days"
    if "quarterly" in lower and "review" in lower:
        return "quarterly review"
    if "shared accounts are prohibited" in lower:
        return "shared accounts prohibited"
    if "patched within 14 days" in lower:
        return "critical vulnerabilities patched within 14 days"
    if "patched within 30 days" in lower:
        return "high vulnerabilities patched within 30 days"
    if "encrypted at rest and in transit" in lower:
        return "encrypted at rest and in transit"
    if "reported within 72 hours" in lower:
        return "72-hour breach notification"
    if "daily and tested quarterly" in lower:
        return "daily backups with quarterly testing"
    if "reviewed and tested annually" in lower:
        return "annual review and testing"
    if "id badges or biometric controls" in lower:
        return "badge or biometric access required"
    if "retained for 30 days" in lower and "cctv" in lower:
        return "30-day cctv retention"

    return default_target


def choose_best_description(control_name: str, evidence: List[str]) -> str:
    if not evidence:
        return f"{control_name} is required."

    ranked = sorted(
        evidence,
        key=lambda sentence: (
            sentence_implies_requirement(sentence),
            len(sentence),
        ),
        reverse=True,
    )
    return ranked[0]


def unique_preserve_order(values: List[str]) -> List[str]:
    seen = set()
    output = []

    for value in values:
        key = normalize_text(value)
        if key not in seen:
            seen.add(key)
            output.append(value)

    return output


def deduplicate_controls(items: List[Dict]) -> List[Dict]:
    merged: Dict[str, Dict] = {}

    for item in items:
        control = item["control"]

        if control not in merged:
            merged[control] = item
            continue

        existing = merged[control]
        combined_evidence = unique_preserve_order(existing.get("evidence", []) + item.get("evidence", []))
        existing["evidence"] = combined_evidence
        existing["description"] = choose_best_description(control, combined_evidence)

    results = list(merged.values())
    results.sort(
        key=lambda item: (
            DOMAIN_ORDER.index(item["domain"]) if item["domain"] in DOMAIN_ORDER else 99,
            -int(item["weight"]),
            item["control"],
        )
    )
    return results


def extract_controls_from_text(policy_text: str) -> List[Dict]:
    statements = split_statements(policy_text)
    if not statements:
        return []

    extracted: List[Dict] = []

    for control_name, meta in CONTROL_LIBRARY.items():
        matches: List[Tuple[int, str]] = []

        for sentence in statements:
            score = score_sentence_for_control(sentence, control_name, meta)
            if score >= 6:
                matches.append((score, sentence))

        if not matches:
            continue

        matches.sort(key=lambda item: item[0], reverse=True)
        evidence = unique_preserve_order([sentence for _, sentence in matches])

        primary = evidence[0]
        extracted.append({
            "control": control_name,
            "domain": meta["domain"],
            "required": True,
            "description": choose_best_description(control_name, evidence),
            "scope": infer_scope(primary, meta["default_scope"]),
            "target_value": infer_target_value(primary, meta["target_value"]),
            "weight": meta["weight"],
            "evidence": evidence,
        })

    return deduplicate_controls(extracted)