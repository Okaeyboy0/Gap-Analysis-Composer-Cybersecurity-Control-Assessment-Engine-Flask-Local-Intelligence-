from pathlib import Path

# ============================================================
# SIMPLE CLEAN SETUP (NO STRING ERRORS)
# ============================================================

FOLDERS = [
    "data",
    "uploads",
    "reports",
    "app",
    "app/routes",
    "app/templates",
    "app/static/css",
    "app/static/js",
    "app/static/img",
    "app/core",
]

FILES = {
    # ---------------- ROOT ----------------
    "app.py": """from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
""",

    "config.py": """import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = "dev-key"
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
    REPORT_FOLDER = os.path.join(BASE_DIR, "reports")
""",

    "requirements.txt": """Flask
""",

    # ---------------- README (FIXED) ----------------
    "README.md": """# Gap Analysis Composer

A cybersecurity tool that compares a required security state with a current system state.

Core Flow:
Input -> Compare -> Gaps -> Risk -> Recommendations

Run:
python app.py
""",

    ".gitignore": """__pycache__/
uploads/*
!uploads/.gitkeep
reports/*
!reports/.gitkeep
""",

    # ---------------- DATA ----------------
    "data/sample_policies.json": """[
    {"control": "MFA", "required": true},
    {"control": "Logging", "required": true}
]
""",

    "data/sample_current_state.json": """[
    {"control": "MFA", "implemented": false},
    {"control": "Logging", "implemented": true}
]
""",

    "uploads/.gitkeep": "",
    "reports/.gitkeep": "",

    # ---------------- APP ----------------
    "app/__init__.py": """from flask import Flask
from config import Config

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    from app.routes.main_routes import main_bp
    app.register_blueprint(main_bp)

    return app
""",

    # ---------------- ROUTES ----------------
    "app/routes/main_routes.py": """from flask import Blueprint, render_template
import json
from pathlib import Path
from app.core.comparator import compare

main_bp = Blueprint("main", __name__)

BASE = Path(__file__).resolve().parents[2]

@main_bp.route("/")
def home():
    return render_template("index.html")

@main_bp.route("/results")
def results():
    policies = json.load(open(BASE / "data/sample_policies.json"))
    current = json.load(open(BASE / "data/sample_current_state.json"))

    results = compare(policies, current)

    return render_template("results.html", results=results)
""",

    # ---------------- CORE ----------------
    "app/core/comparator.py": """def compare(policies, current):
    lookup = {c["control"]: c for c in current}
    results = []

    for p in policies:
        name = p["control"]
        required = p["required"]

        c = lookup.get(name)

        if not c or not c.get("implemented"):
            gap = "Missing"
            risk = "High"
        else:
            gap = "OK"
            risk = "Low"

        results.append({
            "control": name,
            "required": required,
            "gap": gap,
            "risk": risk
        })

    return results
""",

    # ---------------- TEMPLATES ----------------
    "app/templates/index.html": """<h1>Gap Analysis Composer</h1>
<a href="/results">Run Analysis</a>
""",

    "app/templates/results.html": """<h1>Results</h1>
<table border="1">
<tr>
<th>Control</th><th>Required</th><th>Gap</th><th>Risk</th>
</tr>
{% for r in results %}
<tr>
<td>{{ r.control }}</td>
<td>{{ r.required }}</td>
<td>{{ r.gap }}</td>
<td>{{ r.risk }}</td>
</tr>
{% endfor %}
</table>
""",

    # ---------------- STATIC ----------------
    "app/static/css/style.css": """body { font-family: Arial; }
""",

    "app/static/js/main.js": """console.log("loaded");
""",
}


def create():
    base = Path.cwd()

    print("Creating folders...")
    for f in FOLDERS:
        (base / f).mkdir(parents=True, exist_ok=True)

    print("Creating files...")
    for path, content in FILES.items():
        file_path = base / path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")

    print("\\nDONE ✅")
    print("Run:")
    print("pip install -r requirements.txt")
    print("python app.py")


if __name__ == "__main__":
    create()