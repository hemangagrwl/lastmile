from flask import Blueprint, request, jsonify
from datetime import datetime, timezone
from app.extensions import db
from app.models.gate import Gate, GateReport
from app.models.address import Address

gates_bp = Blueprint("gates", __name__)


@gates_bp.route("/gates", methods=["POST"])
def register_gate():
    data = request.get_json()

    required = ["address_id", "gate_name", "gate_lat", "gate_lng"]
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    # Verify the address exists
    address = Address.query.get(data["address_id"])
    if not address:
        return jsonify({"error": "Address not found"}), 404

    # Mark address as gated
    address.is_gated = True

    gate = Gate(
        address_id=data["address_id"],
        gate_name=data["gate_name"],
        gate_lat=data["gate_lat"],
        gate_lng=data["gate_lng"],
        entry_type=data.get("entry_type", "service"),
        access_note=data.get("access_note")
    )

    db.session.add(gate)
    db.session.commit()

    return jsonify({"message": "Gate registered", "gate": gate.to_dict()}), 201


@gates_bp.route("/gates/<address_id>", methods=["GET"])
def get_gate_for_address(address_id):
    address = Address.query.get(address_id)
    if not address:
        return jsonify({"error": "Address not found"}), 404

    if not address.is_gated:
        return jsonify({"message": "Address is not gated", "gate": None}), 200

    # Return the gate with highest confidence score
    best_gate = Gate.query.filter_by(address_id=address_id)\
        .order_by(Gate.confidence_score.desc())\
        .first()

    if not best_gate:
        return jsonify({"message": "No gates registered for this address", "gate": None}), 200

    return jsonify({"gate": best_gate.to_dict()}), 200

@gates_bp.route("/gates/<gate_id>/report", methods=["POST"])
def report_gate(gate_id):
    gate = Gate.query.get(gate_id)
    if not gate:
        return jsonify({"error": "Gate not found"}), 404

    data = request.get_json()
    verdict = data.get("verdict")

    if verdict not in ["correct", "wrong"]:
        return jsonify({"error": "Verdict must be 'correct' or 'wrong'"}), 400

    # Create the report
    report = GateReport(
        gate_id=gate_id,
        order_id=data.get("order_id"),
        verdict=verdict,
        note=data.get("note")
    )

    db.session.add(report)

    # Update gate confidence score
    gate.report_count += 1

    if verdict == "correct":
        # Confidence goes up, max 100
        gate.confidence_score = min(100, gate.confidence_score + 5)
        gate.last_verified = datetime.now(timezone.utc)
    else:
        # Confidence goes down, min 0
        gate.confidence_score = max(0, gate.confidence_score - 15)

    db.session.commit()

    return jsonify({
        "message": "Report submitted",
        "report": report.to_dict(),
        "updated_confidence": gate.confidence_score
    }), 201


@gates_bp.route("/gates/stats", methods=["GET"])
def gate_stats():
    total_gates = Gate.query.count()
    verified_gates = Gate.query.filter(Gate.confidence_score >= 70).count()
    total_reports = GateReport.query.count()
    correct_reports = GateReport.query.filter_by(verdict="correct").count()
    wrong_reports = GateReport.query.filter_by(verdict="wrong").count()

    return jsonify({
        "total_gates": total_gates,
        "verified_gates": verified_gates,
        "total_reports": total_reports,
        "correct_reports": correct_reports,
        "wrong_reports": wrong_reports,
        "accuracy_rate": round(correct_reports / total_reports * 100, 1) if total_reports > 0 else 0
    }), 200