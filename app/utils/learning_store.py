import json
import os
from typing import Dict, List


def _default_store() -> Dict:
    return {
        "sentence_overrides": {}
    }


def load_learning_store(path: str) -> Dict:
    if not os.path.exists(path):
        return _default_store()

    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
            if not isinstance(data, dict):
                return _default_store()

            if "sentence_overrides" not in data or not isinstance(data["sentence_overrides"], dict):
                data["sentence_overrides"] = {}

            return data
    except (json.JSONDecodeError, OSError):
        return _default_store()


def save_learning_store(path: str, data: Dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)


def normalize_text(value: str) -> str:
    return " ".join(str(value).strip().lower().split())


def add_sentence_override(
    path: str,
    sentence: str,
    control: str,
    scope: str,
    target_value: str,
    description: str = ""
) -> None:
    store = load_learning_store(path)
    key = normalize_text(sentence)

    store["sentence_overrides"][key] = {
        "control": control,
        "scope": scope,
        "target_value": target_value,
        "description": description or sentence,
        "sentence": sentence,
    }

    save_learning_store(path, store)