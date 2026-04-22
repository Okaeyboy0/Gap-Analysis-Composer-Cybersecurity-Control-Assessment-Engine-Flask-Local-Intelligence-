import re
from collections import defaultdict
from app.core.control_library import CONTROL_LIBRARY


NEGATIVE_HINTS = {
    "Disaster Recovery": [
        "authorised business purposes only",
        "authorized business purposes only",
        "unauthorised software",
        "unauthorized software"
    ],
    "Access Control": [
        "reviewed quarterly"
    ],
    "Data Protection": [
        "encrypted at rest",
        "encrypted at rest and in transit"
    ],
    "Cloud Security": [
        "must use mfa"
    ]
}


def normalize_text(text: str) -> str:
    return " ".join(str(text).strip().lower().split())


def split_policy_text(policy_text: str):
    text = (policy_text or "").replace("\r", "\n")
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p and p.strip()]


def should_skip_for_control(control: str, sentence: str) -> bool:
    sentence_l = normalize_text(sentence)
    for bad in NEGATIVE_HINTS.get(control, []):
        if normalize_text(bad) in sentence_l:
            return True
    return False


def sentence_score(control: str, sentence: str, patterns) -> int:
    sentence_l = normalize_text(sentence)
    score = 0

    for pattern in patterns:
        p = normalize_text(pattern)
        if p in sentence_l:
            score += 5

    if normalize_text(control) in sentence_l:
        score += 4

    for word in ["must", "shall", "mandatory", "required", "prohibited"]:
        if word in sentence_l:
            score += 2

    if any(token in sentence_l for token in ["quarterly", "annually", "daily", "monthly", "within"]):
        score += 1

    if should_skip_for_control(control, sentence):
        score -= 12

    return score


def choose_best_sentence(control: str, evidence: list, meta: dict) -> str:
    if not evidence:
        return meta.get("description", f"{control} is required.")
    ranked = sorted(
        evidence,
        key=lambda s: (sentence_score(control, s, meta["patterns"]), len(s)),
        reverse=True
    )
    return ranked[0]


def infer_scope(best_sentence: str, default_scope: str) -> str:
    sentence_l = normalize_text(best_sentence)

    exact_phrases = [
        "all remote and privileged accounts",
        "remote and privileged accounts",
        "all user accounts",
        "all access rights",
        "all information assets",
        "critical systems and data",
        "critical business processes",
        "critical it systems",
        "all cloud environments",
        "all users and devices",
        "all staff and systems",
        "personal and sensitive data",
        "personal data breaches",
        "audit and security logs",
        "incident evidence",
        "company equipment",
        "all facilities"
    ]

    for phrase in exact_phrases:
        if phrase in sentence_l:
            return phrase

    if "personal data" in sentence_l:
        return "personal data"
    if "critical systems" in sentence_l:
        return "critical systems"
    if "cloud services" in sentence_l:
        return "cloud services"
    if "all users" in sentence_l or "employees" in sentence_l or "staff" in sentence_l:
        return "all users"
    if "restricted areas" in sentence_l or "server rooms" in sentence_l:
        return "facilities and restricted areas"
    if "endpoints" in sentence_l or "devices" in sentence_l:
        return "all endpoints"

    return default_scope


def infer_target(best_sentence: str, default_target: str) -> str:
    sentence_l = normalize_text(best_sentence)

    rules = [
        ("72 hours", "72-hour reporting"),
        ("12 months", "logs retained 12 months"),
        ("quarterly", "quarterly review"),
        ("30 days", "inactive accounts disabled after 30 days"),
        ("encrypted at rest and in transit", "encrypted at rest and in transit"),
        ("retained longer than necessary", "retention limited by policy"),
        ("daily", "daily backups"),
        ("least privilege", "least privilege"),
        ("biometric", "badge or biometric access"),
    ]

    for phrase, output in rules:
        if phrase in sentence_l:
            return output

    return default_target


def dedupe_list(values):
    seen = set()
    output = []
    for value in values:
        key = normalize_text(value)
        if key not in seen:
            seen.add(key)
            output.append(value)
    return output


def extract_controls(policy_text: str):
    sentences = split_policy_text(policy_text)
    results = defaultdict(list)

    for sentence in sentences:
        sentence_l = normalize_text(sentence)

        for control, meta in CONTROL_LIBRARY.items():
            if should_skip_for_control(control, sentence):
                continue

            for pattern in meta["patterns"]:
                if normalize_text(pattern) in sentence_l:
                    results[control].append(sentence)
                    break

    extracted = []

    for control, evidence in results.items():
        meta = CONTROL_LIBRARY[control]
        evidence = dedupe_list(evidence)
        best_sentence = choose_best_sentence(control, evidence, meta)

        extracted.append({
            "control": control,
            "required": True,
            "description": best_sentence,
            "scope": infer_scope(best_sentence, meta["default_scope"]),
            "target_value": infer_target(best_sentence, meta["target_value"]),
            "weight": meta["weight"],
            "domain": meta["domain"],
            "evidence": evidence
        })

    extracted.sort(key=lambda item: (-item["weight"], item["control"]))
    return extracted