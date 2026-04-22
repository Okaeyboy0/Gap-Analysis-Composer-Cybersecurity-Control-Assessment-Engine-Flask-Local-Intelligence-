import json
from pathlib import Path
from typing import Any


def load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def load_text(path: Path) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()