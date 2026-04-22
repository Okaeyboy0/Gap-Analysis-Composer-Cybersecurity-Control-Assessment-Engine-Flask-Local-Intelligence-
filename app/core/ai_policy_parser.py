import json
from typing import Dict, List, Tuple

from openai import OpenAI
from openai import APIConnectionError, APIError, APITimeoutError, RateLimitError

from app.core.control_library import CONTROL_LIBRARY
from app.core.policy_text_parser import extract_controls_from_text, split_sentences
from app.utils.learning_store import apply_sentence_overrides


NEGATIVE_RULES = {
    "Disaster Recovery": [
        "authorised business purposes only",
        "authorized business purposes only",
        "unauthorised software",
        "unauthorized software",
        "accessing illegal",
        "personal use must not interfere"
    ],
    "Logging": [
        "change management system"
    ],
    "Data Protection": [
        "encrypted at rest and in transit",
        "data stored in the cloud must be encrypted"
    ],
    "Cloud Security": [
        "access to cloud services must use mfa"
    ],
    "Access Control": [
        "access rights must be reviewed quarterly"
    ],
    "Physical Security": [
        "visitors must be escorted",
        "cctv must be operational and retained for 30 days",
        "equipment must not be removed without authorisation",
        "equipment must not be removed without authorization"
    ]
}

PREFERRED_SCOPE_OVERRIDES = {
    "MFA": [
        ("all remote and privileged accounts", "all remote and privileged accounts"),
        ("remote and privileged accounts", "remote and privileged accounts"),
        ("privileged accounts", "privileged accounts"),
        ("remote access", "remote access users"),
    ],
    "Access Reviews": [
        ("access rights", "all access rights"),
        ("quarterly", "all access rights"),
    ],
    "Logging": [
        ("critical systems", "critical systems"),
        ("audit logs", "audit and security logs"),
    ],
    "Cloud Security": [
        ("cloud services", "all cloud environments"),
        ("saas", "all cloud environments"),
        ("paas", "all cloud environments"),
        ("iaas", "all cloud environments"),
    ],
    "Encryption": [
        ("personal data", "personal data"),
        ("sensitive data", "sensitive and personal data"),
        ("cloud", "cloud-stored data"),
    ],
    "Business Continuity": [
        ("critical business processes", "critical business processes"),
        ("bia", "critical business processes"),
    ],
    "Disaster Recovery": [
        ("rto", "critical it systems"),
        ("rpo", "critical it systems"),
        ("dr plans", "critical it systems"),
    ],
}

TARGET_OVERRIDES = {
    "MFA": [
        ("remote and privileged accounts", "enabled for remote and privileged accounts"),
        ("remote access", "enabled for remote access"),
    ],
    "Log Retention": [
        ("12 months", "logs retained 12 months"),
    ],
    "Access Reviews": [
        ("quarterly", "quarterly access review"),
    ],
    "Account Lifecycle Management": [
        ("30 days", "inactive accounts disabled after 30 days"),
    ],
    "Patch Management": [
        ("14 days", "critical vulnerabilities patched within 14 days"),
        ("30 days", "high vulnerabilities patched within 30 days"),
    ],
    "Encryption": [
        ("encrypted at rest and in transit", "encrypted at rest and in transit"),
    ],
    "Backups": [
        ("daily", "daily backups"),
        ("tested quarterly", "daily backups with quarterly tests"),
        ("tested regularly", "regular tested backups"),
    ],
    "Breach Notification": [
        ("72 hours", "72-hour breach notification"),
    ],
    "CCTV Retention": [
        ("30 days", "30-day cctv retention"),
    ],
}


def _allowed_controls() -> List[str]:
    return list(CONTROL_LIBRARY.keys())


def _normalize_text(value: str) -> str:
    return " ".join(str(value).strip().lower().split())


def _should_filter_evidence(control: str, sentence: str) -> bool:
    lowered = _normalize_text(sentence)
    blocked = NEGATIVE_RULES.get(control, [])
    return any(phrase in lowered for phrase in blocked)


def _score_sentence_for_control(control: str, sentence: str) -> int:
    lowered = _normalize_text(sentence)
    meta = CONTROL_LIBRARY.get(control, {})
    patterns = meta.get("patterns", [])

    score = 0

    for pattern in patterns:
        normalized_pattern = _normalize_text(pattern)
        if normalized_pattern in lowered:
            score += 4
            if lowered == normalized_pattern:
                score += 1

    control_name = _normalize_text(control)
    if control_name in lowered:
        score += 6

    if "must" in lowered:
        score += 3
    if "shall" in lowered:
        score += 3
    if "mandatory" in lowered or "required" in lowered or "prohibited" in lowered:
        score += 2

    if "quarterly" in lowered or "annually" in lowered or "daily" in lowered or "within" in lowered:
        score += 1

    if _should_filter_evidence(control, sentence):
        score -= 20

    return score


def _select_best_evidence(control: str, evidence: List[str]) -> List[str]:
    filtered = [sentence for sentence in evidence if not _should_filter_evidence(control, sentence)]
    if not filtered:
        filtered = evidence[:]

    ranked = sorted(
        filtered,
        key=lambda sentence: (_score_sentence_for_control(control, sentence), len(sentence)),
        reverse=True
    )

    return ranked


def _choose_best_description(control: str, evidence: List[str]) -> str:
    if not evidence:
        return f"{control} is required."

    ranked = _select_best_evidence(control, evidence)
    return ranked[0]


def _choose_scope(control: str, evidence: List[str]) -> str:
    ranked = _select_best_evidence(control, evidence)
    default_scope = CONTROL_LIBRARY.get(control, {}).get("default_scope", "organization-wide")

    for sentence in ranked:
        lowered = _normalize_text(sentence)
        for needle, replacement in PREFERRED_SCOPE_OVERRIDES.get(control, []):
            if needle in lowered:
                return replacement

    return default_scope


def _choose_target_value(control: str, evidence: List[str]) -> str:
    ranked = _select_best_evidence(control, evidence)
    default_target = CONTROL_LIBRARY.get(control, {}).get("target_value", "enabled")

    for sentence in ranked:
        lowered = _normalize_text(sentence)
        for needle, replacement in TARGET_OVERRIDES.get(control, []):
            if needle in lowered:
                return replacement

    return default_target


def _dedupe_evidence(values: List[str]) -> List[str]:
    seen = set()
    output = []

    for value in values:
        key = _normalize_text(value)
        if key not in seen:
            seen.add(key)
            output.append(value)

    return output


def _normalize_ai_output(items: List[Dict]) -> List[Dict]:
    normalized = []

    for item in items:
        control = str(item.get("control", "")).strip()
        if control not in CONTROL_LIBRARY:
            continue

        meta = CONTROL_LIBRARY[control]

        raw_evidence = item.get("evidence", [])
        if not isinstance(raw_evidence, list):
            raw_evidence = [str(raw_evidence)]

        evidence = [
            str(ev).strip()
            for ev in raw_evidence
            if str(ev).strip() and not _should_filter_evidence(control, str(ev))
        ]
        evidence = _dedupe_evidence(evidence)

        description = str(item.get("description", "")).strip() or _choose_best_description(control, evidence)
        scope = str(item.get("scope", "")).strip() or _choose_scope(control, evidence)
        target_value = str(item.get("target_value", "")).strip() or _choose_target_value(control, evidence)

        if not evidence and not description:
            continue

        normalized.append({
            "control": control,
            "required": True,
            "description": description,
            "scope": scope,
            "target_value": target_value,
            "weight": meta["weight"],
            "evidence": evidence
        })

    deduped = {}
    for item in normalized:
        control = item["control"]
        if control not in deduped:
            deduped[control] = item
            continue

        merged_evidence = _dedupe_evidence(deduped[control].get("evidence", []) + item.get("evidence", []))
        deduped[control]["evidence"] = merged_evidence
        deduped[control]["description"] = _choose_best_description(control, merged_evidence)
        deduped[control]["scope"] = _choose_scope(control, merged_evidence)
        deduped[control]["target_value"] = _choose_target_value(control, merged_evidence)

    results = list(deduped.values())
    results.sort(key=lambda item: (-int(item.get("weight", 1)), item.get("control", "")))
    return results


def extract_controls_with_ai(policy_text: str, api_key: str, model: str) -> List[Dict]:
    policy_text = (policy_text or "").strip()
    if not policy_text:
        return []

    client = OpenAI(api_key=api_key)
    allowed_controls = ", ".join(_allowed_controls())

    system_prompt = (
        "You are a cybersecurity policy extraction engine. "
        "Extract only explicit required security controls from policy text. "
        "Return valid JSON only. No markdown, no commentary."
    )

    user_prompt = f"""
Allowed controls:
{allowed_controls}

Return a JSON array.
Each array item must have:
- control
- description
- scope
- target_value
- evidence

Rules:
1. Only use control names from the allowed controls list.
2. Only include controls that are explicitly required by the text.
3. Evidence must be exact supporting sentences or clauses from the policy text.
4. Prefer the strongest sentence for scope and description.
5. Do not assign unrelated sentences to a control just because they are nearby.
6. Output JSON only.

Policy text:
\"\"\"
{policy_text}
\"\"\"
""".strip()

    try:
        response = client.responses.create(
            model=model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        )

        raw_text = (response.output_text or "").strip()

        try:
            parsed = json.loads(raw_text)
            if not isinstance(parsed, list):
                return extract_controls_from_text(policy_text)

            normalized = _normalize_ai_output(parsed)
            return normalized if normalized else extract_controls_from_text(policy_text)
        except json.JSONDecodeError:
            return extract_controls_from_text(policy_text)

    except (RateLimitError, APIConnectionError, APITimeoutError, APIError):
        return extract_controls_from_text(policy_text)
    except Exception:
        return extract_controls_from_text(policy_text)


def extract_controls(
    policy_text: str,
    api_key: str = "",
    model: str = "gpt-4.1-mini",
    learning_store_path: str = ""
) -> List[Dict]:
    sentences = split_sentences(policy_text)

    if api_key:
        extracted = extract_controls_with_ai(policy_text=policy_text, api_key=api_key, model=model)
    else:
        extracted = extract_controls_from_text(policy_text)

    if learning_store_path:
        extracted = apply_sentence_overrides(
            path=learning_store_path,
            extracted_controls=extracted,
            sentences=sentences,
            control_library=CONTROL_LIBRARY
        )

    return extracted