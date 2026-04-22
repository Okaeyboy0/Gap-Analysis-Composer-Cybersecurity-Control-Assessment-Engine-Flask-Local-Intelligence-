from pathlib import Path
from typing import Dict, List

from flask import (
    Blueprint,
    current_app,
    jsonify,
    make_response,
    render_template,
    request,
)
from werkzeug.utils import secure_filename

from app.core.control_library import CONTROL_LIBRARY, DOMAIN_ORDER
from app.core.policy_parser import parse_policies
from app.core.policy_text_parser import extract_controls_from_text
from app.core.projection_engine import summarize_projection
from app.core.recommender import generate_recommendations
from app.core.risk_engine import score_risks
from app.core.state_builder import build_required_state
from app.utils.exports import export_csv_payload, export_json_payload
from app.utils.file_loader import load_json, load_text
from app.utils.learning_store import add_sentence_override, load_learning_store
from app.utils.validators import allowed_file, safe_file_extension

main_bp = Blueprint("main", __name__)
BASE_DIR = Path(__file__).resolve().parents[2]


def build_demo_current_state() -> List[Dict]:
    demo_patterns = [
        "missing",
        "partial",
        "weak",
        "compliant",
        "partial",
        "missing",
        "weak",
        "partial",
    ]

    current_state = []
    controls = list(CONTROL_LIBRARY.keys())

    for index, control in enumerate(controls):
        maturity = demo_patterns[index % len(demo_patterns)]
        implemented = maturity != "missing"

        current_state.append({
            "control": control,
            "implemented": implemented,
            "maturity": maturity,
        })

    return current_state


def default_current_state() -> List[Dict]:
    return build_demo_current_state()


def current_state_map_from_list(current_state: List[Dict]) -> Dict[str, str]:
    return {item["control"]: item.get("maturity", "missing") for item in current_state}


def controls_list() -> List[str]:
    return list(CONTROL_LIBRARY.keys())


def build_current_state_from_form(form_data) -> List[Dict]:
    current_state = []

    for control in controls_list():
        raw = form_data.get(f"state_{control}", "missing").strip().lower()

        if raw == "compliant":
            maturity = "compliant"
            implemented = True
        elif raw == "partial":
            maturity = "partial"
            implemented = True
        elif raw == "weak":
            maturity = "weak"
            implemented = True
        else:
            maturity = "missing"
            implemented = False

        current_state.append({
            "control": control,
            "implemented": implemented,
            "maturity": maturity,
        })

    return current_state


def group_controls_by_domain(items: List[Dict]) -> Dict[str, List[Dict]]:
    grouped = {domain: [] for domain in DOMAIN_ORDER}
    grouped["Other"] = []

    for item in items:
        control = item.get("control", "")
        domain = CONTROL_LIBRARY.get(control, {}).get("domain", item.get("domain", "Other"))

        if domain in grouped:
            grouped[domain].append(item)
        else:
            grouped["Other"].append(item)

    return {domain: values for domain, values in grouped.items() if values}


def calculate_domain_summary(results: List[Dict]) -> List[Dict]:
    grouped = group_controls_by_domain(results)
    summary_rows = []

    for domain, items in grouped.items():
        total = len(items)
        compliant = sum(1 for item in items if item["gap_status"] == "Compliant")
        partial = sum(1 for item in items if item["gap_status"] == "Partial")
        weak = sum(1 for item in items if item["gap_status"] == "Weak")
        missing = sum(1 for item in items if item["gap_status"] == "Missing")
        avg_score = round(sum(item.get("risk_score", 0) for item in items) / total) if total else 0

        summary_rows.append({
            "domain": domain,
            "total": total,
            "compliant": compliant,
            "partial": partial,
            "weak": weak,
            "missing": missing,
            "avg_score": avg_score,
        })

    return summary_rows


def calculate_display_metrics(summary: Dict, results: List[Dict]) -> Dict:
    total = max(summary.get("total_controls", 0), 1)

    fully_compliant_rate = round((summary["gap_counts"].get("Compliant", 0) / total) * 100)
    partially_implemented_rate = round(
        ((summary["gap_counts"].get("Compliant", 0) + summary["gap_counts"].get("Partial", 0)) / total) * 100
    )

    risk_pressure = round(sum(item.get("risk_score", 0) for item in results) / total)

    return {
        "current_posture": summary.get("current_posture", 0),
        "projected_posture": summary.get("projected_posture", 0),
        "improvement": summary.get("improvement", 0),
        "fully_compliant_rate": fully_compliant_rate,
        "partially_implemented_rate": partially_implemented_rate,
        "risk_pressure": risk_pressure,
    }


def get_top_priorities(results: List[Dict], limit: int = 6) -> List[Dict]:
    priority_order = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}

    ranked = sorted(
        results,
        key=lambda item: (
            priority_order.get(item.get("risk_label", "Low"), 0),
            item.get("risk_score", 0),
            item.get("weight", 0),
        ),
        reverse=True,
    )
    return ranked[:limit]


def build_chart_segments(summary: Dict) -> Dict[str, List[Dict]]:
    gap_counts = summary.get("gap_counts", {})
    risk_counts = summary.get("risk_counts", {})
    total = max(summary.get("total_controls", 0), 1)

    gap_segments = [
        {"label": "Compliant", "value": gap_counts.get("Compliant", 0), "color": "#38d996"},
        {"label": "Partial", "value": gap_counts.get("Partial", 0), "color": "#f5c85f"},
        {"label": "Weak", "value": gap_counts.get("Weak", 0), "color": "#ff9a57"},
        {"label": "Missing", "value": gap_counts.get("Missing", 0), "color": "#ff6f91"},
    ]

    risk_segments = [
        {"label": "Low", "value": risk_counts.get("Low", 0), "color": "#38d996"},
        {"label": "Medium", "value": risk_counts.get("Medium", 0), "color": "#f5c85f"},
        {"label": "High", "value": risk_counts.get("High", 0), "color": "#ff9a57"},
        {"label": "Critical", "value": risk_counts.get("Critical", 0), "color": "#ff6f91"},
    ]

    for segment in gap_segments:
        segment["percent"] = round((segment["value"] / total) * 100)

    for segment in risk_segments:
        segment["percent"] = round((segment["value"] / total) * 100)

    return {
        "gap_segments": gap_segments,
        "risk_segments": risk_segments,
    }


def build_radar_series(results: List[Dict]) -> List[Dict]:
    grouped = group_controls_by_domain(results)
    radar_series = []

    for domain in DOMAIN_ORDER:
        items = grouped.get(domain, [])
        if not items:
            continue

        total = len(items) * 10
        points = 0

        for item in items:
            if item["gap_status"] == "Compliant":
                points += 10
            elif item["gap_status"] == "Partial":
                points += 6
            elif item["gap_status"] == "Weak":
                points += 3

        score = round((points / total) * 100) if total else 0
        radar_series.append({
            "label": domain,
            "value": score,
        })

    return radar_series


def conic_gradient_from_segments(segments: List[Dict]) -> str:
    start = 0
    slices = []

    for segment in segments:
        percent = segment.get("percent", 0)
        end = start + percent
        slices.append(f"{segment['color']} {start}% {end}%")
        start = end

    if start < 100:
        slices.append(f"rgba(255,255,255,0.06) {start}% 100%")

    return f"conic-gradient({', '.join(slices)})"


def compare_states(required_state: List[Dict], current_state: List[Dict]) -> List[Dict]:
    current_lookup = {item["control"]: item for item in current_state}
    results = []

    for required in required_state:
        control_name = required["control"]
        current = current_lookup.get(control_name)

        if current is None:
            gap_status = "Missing"
            current_status = "Not Present"
        else:
            implemented = current.get("implemented", False)
            maturity = str(current.get("maturity", "missing")).strip().lower()

            if not implemented or maturity == "missing":
                gap_status = "Missing"
                current_status = "Not Implemented"
            elif maturity == "partial":
                gap_status = "Partial"
                current_status = "Partially Implemented"
            elif maturity == "weak":
                gap_status = "Weak"
                current_status = "Weak"
            else:
                gap_status = "Compliant"
                current_status = "Implemented"

        results.append({
            "control": control_name,
            "domain": required.get("domain", CONTROL_LIBRARY.get(control_name, {}).get("domain", "Other")),
            "required_status": required.get("expected_status", "Implemented"),
            "current_status": current_status,
            "gap_status": gap_status,
            "scope": required.get("scope", ""),
            "target_value": required.get("target_value", ""),
            "description": required.get("description", ""),
            "weight": required.get("weight", 3),
            "evidence": required.get("evidence", []),
        })

    return results


def run_analysis(extracted_controls: List[Dict], current_state: List[Dict]) -> Dict:
    required_state = build_required_state(extracted_controls)
    gap_results = compare_states(required_state, current_state)
    scored_results = score_risks(gap_results)
    final_results = generate_recommendations(scored_results)
    summary = summarize_projection(final_results)

    chart_segments = build_chart_segments(summary)
    radar_series = build_radar_series(final_results)

    return {
        "extracted_controls": extracted_controls,
        "results": final_results,
        "summary": summary,
        "chart_segments": chart_segments,
        "gap_chart_style": conic_gradient_from_segments(chart_segments["gap_segments"]),
        "risk_chart_style": conic_gradient_from_segments(chart_segments["risk_segments"]),
        "radar_series": radar_series,
    }


def render_index_with_state(error_message: str = "", previous_policy_text: str = "", previous_current_state=None):
    resolved_state = previous_current_state if previous_current_state is not None else default_current_state()

    return render_template(
        "index.html",
        control_names=controls_list(),
        error_message=error_message,
        previous_policy_text=previous_policy_text,
        previous_current_state=resolved_state,
        current_state_values=current_state_map_from_list(resolved_state),
    )


@main_bp.route("/", methods=["GET"])
def index():
    return render_index_with_state(previous_current_state=default_current_state())


@main_bp.route("/analyzing", methods=["GET"])
def analyzing():
    return render_template("analyzing.html")


@main_bp.route("/dashboard", methods=["GET"])
def dashboard():
    sample_policy_text = """
    The organisation shall maintain an Information Security Management System (ISMS).
    Annual risk assessments must be conducted and documented.
    All information must be classified and handled according to its sensitivity.
    All security incidents must be reported immediately to the Security Team.
    Access must follow the principle of least privilege.
    Multi-Factor Authentication (MFA) is mandatory for all remote and privileged accounts.
    Accounts inactive for 30 days must be disabled.
    Access rights must be reviewed quarterly.
    Shared accounts are prohibited unless formally approved.
    Audit logs must be retained for a minimum of 12 months.
    Monthly vulnerability scans must be performed.
    Critical vulnerabilities must be patched within 14 days.
    Annual penetration testing is required.
    An asset inventory must be maintained and updated quarterly.
    Personal data must be encrypted at rest and in transit.
    Data breaches must be reported within 72 hours.
    Data must not be retained longer than necessary.
    Backups must be performed daily and tested quarterly.
    Business Impact Analysis (BIA) must be conducted annually.
    Recovery Time Objectives (RTO) and Recovery Point Objectives (RPO) must be defined.
    Cloud providers must meet industry security standards (ISO 27001, SOC 2).
    Misconfigurations must be monitored and remediated promptly.
    Access to restricted areas must require ID badges or biometric controls.
    Visitors must be escorted at all times.
    CCTV must be operational and retained for 30 days.
    Equipment must not be removed without authorisation.
    """

    extracted_controls = extract_controls_from_text(sample_policy_text)
    current_state = default_current_state()
    analysis = run_analysis(extracted_controls, current_state)

    grouped_extracted = group_controls_by_domain(analysis["extracted_controls"])
    domain_summary = calculate_domain_summary(analysis["results"])
    top_priorities = get_top_priorities(analysis["results"])
    display_metrics = calculate_display_metrics(analysis["summary"], analysis["results"])

    return render_template(
        "dashboard.html",
        results=analysis["results"],
        summary=analysis["summary"],
        extracted_controls=analysis["extracted_controls"],
        grouped_extracted_controls=grouped_extracted,
        domain_summary=domain_summary,
        top_priorities=top_priorities,
        display_metrics=display_metrics,
        gap_segments=analysis["chart_segments"]["gap_segments"],
        risk_segments=analysis["chart_segments"]["risk_segments"],
        gap_chart_style=analysis["gap_chart_style"],
        risk_chart_style=analysis["risk_chart_style"],
        radar_series=analysis["radar_series"],
        analysis_source="Local-library demo analysis",
        current_state_preview=current_state,
        supported_controls=list(CONTROL_LIBRARY.keys()),
    )


@main_bp.route("/analyze-policy-text", methods=["POST"])
def analyze_policy_text():
    policy_text = request.form.get("policy_text", "").strip()
    current_state = build_current_state_from_form(request.form)

    if not policy_text:
        return render_index_with_state(
            error_message="Please paste policy text before running analysis.",
            previous_policy_text=policy_text,
            previous_current_state=current_state,
        )

    extracted_controls = extract_controls_from_text(policy_text)

    if not extracted_controls:
        return render_index_with_state(
            error_message="No supported controls were extracted from the submitted policy text.",
            previous_policy_text=policy_text,
            previous_current_state=current_state,
        )

    analysis = run_analysis(extracted_controls, current_state)
    grouped_extracted = group_controls_by_domain(analysis["extracted_controls"])
    domain_summary = calculate_domain_summary(analysis["results"])
    top_priorities = get_top_priorities(analysis["results"])
    display_metrics = calculate_display_metrics(analysis["summary"], analysis["results"])

    return render_template(
        "dashboard.html",
        results=analysis["results"],
        summary=analysis["summary"],
        extracted_controls=analysis["extracted_controls"],
        grouped_extracted_controls=grouped_extracted,
        domain_summary=domain_summary,
        top_priorities=top_priorities,
        display_metrics=display_metrics,
        gap_segments=analysis["chart_segments"]["gap_segments"],
        risk_segments=analysis["chart_segments"]["risk_segments"],
        gap_chart_style=analysis["gap_chart_style"],
        risk_chart_style=analysis["risk_chart_style"],
        radar_series=analysis["radar_series"],
        analysis_source="Local-library analysis from pasted policy text",
        current_state_preview=current_state,
        supported_controls=list(CONTROL_LIBRARY.keys()),
    )


@main_bp.route("/analyze-policy-file", methods=["POST"])
def analyze_policy_file():
    uploaded_file = request.files.get("policy_file")
    current_state = build_current_state_from_form(request.form)

    if not uploaded_file or uploaded_file.filename == "":
        return render_index_with_state(
            error_message="Please choose a policy file to upload.",
            previous_current_state=current_state,
        )

    if not allowed_file(uploaded_file.filename, current_app.config["ALLOWED_EXTENSIONS"]):
        return render_index_with_state(
            error_message="Unsupported file type. Use .txt or .json.",
            previous_current_state=current_state,
        )

    filename = secure_filename(uploaded_file.filename)
    upload_path = Path(current_app.config["UPLOAD_FOLDER"]) / filename
    upload_path.parent.mkdir(parents=True, exist_ok=True)
    uploaded_file.save(upload_path)

    extension = safe_file_extension(filename)

    if extension == "txt":
        file_text = load_text(upload_path)
        extracted_controls = extract_controls_from_text(file_text)
        source = f"Local-library analysis from uploaded TXT file: {filename}"
    else:
        policy_data = load_json(upload_path)
        extracted_controls = parse_policies(policy_data)
        source = f"Uploaded JSON policy file: {filename}"

    if not extracted_controls:
        return render_index_with_state(
            error_message="No supported controls were extracted from the uploaded policy file.",
            previous_current_state=current_state,
        )

    analysis = run_analysis(extracted_controls, current_state)
    grouped_extracted = group_controls_by_domain(analysis["extracted_controls"])
    domain_summary = calculate_domain_summary(analysis["results"])
    top_priorities = get_top_priorities(analysis["results"])
    display_metrics = calculate_display_metrics(analysis["summary"], analysis["results"])

    return render_template(
        "dashboard.html",
        results=analysis["results"],
        summary=analysis["summary"],
        extracted_controls=analysis["extracted_controls"],
        grouped_extracted_controls=grouped_extracted,
        domain_summary=domain_summary,
        top_priorities=top_priorities,
        display_metrics=display_metrics,
        gap_segments=analysis["chart_segments"]["gap_segments"],
        risk_segments=analysis["chart_segments"]["risk_segments"],
        gap_chart_style=analysis["gap_chart_style"],
        risk_chart_style=analysis["risk_chart_style"],
        radar_series=analysis["radar_series"],
        analysis_source=source,
        current_state_preview=current_state,
        supported_controls=list(CONTROL_LIBRARY.keys()),
    )


@main_bp.route("/learning/feedback", methods=["POST"])
def learning_feedback():
    payload = request.get_json(silent=True) or {}

    sentence = str(payload.get("sentence", "")).strip()
    control = str(payload.get("control", "")).strip()
    scope = str(payload.get("scope", "")).strip()
    target_value = str(payload.get("target_value", "")).strip()
    description = str(payload.get("description", "")).strip()

    if not sentence or not control:
        return jsonify({"ok": False, "message": "Sentence and control are required."}), 400

    if control not in CONTROL_LIBRARY:
        return jsonify({"ok": False, "message": "Unsupported control selected."}), 400

    add_sentence_override(
        path=current_app.config["LEARNING_STORE"],
        sentence=sentence,
        control=control,
        scope=scope or CONTROL_LIBRARY[control]["default_scope"],
        target_value=target_value or CONTROL_LIBRARY[control]["target_value"],
        description=description or sentence,
    )

    store = load_learning_store(current_app.config["LEARNING_STORE"])
    return jsonify({
        "ok": True,
        "message": f"Correction saved. Local memory now contains {len(store.get('sentence_overrides', {}))} learned sentence mappings.",
    })


@main_bp.route("/print-report", methods=["POST"])
def print_report():
    payload = request.get_json(silent=True) or {}
    results = payload.get("results", [])
    summary = payload.get("summary", {})
    extracted_controls = payload.get("extracted_controls", [])
    analysis_source = payload.get("analysis_source", "Generated analysis")

    return render_template(
        "print_report.html",
        results=results,
        summary=summary,
        extracted_controls=extracted_controls,
        analysis_source=analysis_source,
    )


@main_bp.route("/export/json", methods=["POST"])
def export_json():
    payload = request.get_json(silent=True) or {}
    results = payload.get("results", [])
    summary = payload.get("summary", {})
    extracted_controls = payload.get("extracted_controls", [])

    content = export_json_payload(summary, results, extracted_controls)

    response = make_response(content)
    response.headers["Content-Type"] = "application/json"
    response.headers["Content-Disposition"] = "attachment; filename=gap_analysis_report.json"
    return response


@main_bp.route("/export/csv", methods=["POST"])
def export_csv():
    payload = request.get_json(silent=True) or {}
    results = payload.get("results", [])

    content = export_csv_payload(results)

    response = make_response(content)
    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = "attachment; filename=gap_analysis_results.csv"
    return response