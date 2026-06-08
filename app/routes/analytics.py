from flask import Blueprint, Response, jsonify, request
from app.sse import sse_bus
from app.extensions import db
from app.models.order import Order
from app.models.agent import Agent
from app.models.assignment import Assignment
from app.models.gate import Gate, GateReport

analytics_bp = Blueprint("analytics", __name__)

# In-memory store of current agent routes (cleared each simulation)
_active_routes = {}

@analytics_bp.route("/broadcast/route", methods=["POST"])
def broadcast_route():
    """Receive a planned route from the simulation, store it, and broadcast it."""
    data = request.get_json()
    agent_id = data.get("agent_id")
    route = data.get("route", [])

    # Store so newly-connected dashboards can fetch
    _active_routes[agent_id] = route

    sse_bus.publish("agent_route", {
        "agent_id": agent_id,
        "route": route
    })
    return {"status": "ok"}, 200


@analytics_bp.route("/routes", methods=["GET"])
def get_active_routes():
    """Return all currently-stored agent routes (for dashboard reconnection)."""
    return jsonify({"routes": _active_routes}), 200


@analytics_bp.route("/routes/clear", methods=["POST"])
def clear_routes():
    """Clear stored routes at the start of a new simulation."""
    _active_routes.clear()
    return {"status": "cleared"}, 200

@analytics_bp.route("/stream")
def stream():
    """SSE endpoint — clients subscribe to live events."""
    listener = sse_bus.listen()

    return Response(
        sse_bus.stream(listener),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@analytics_bp.route("/analytics/dashboard")
def dashboard_stats():
    """Live system snapshot — all key metrics in one call."""
    total_orders = Order.query.count()
    placed = Order.query.filter_by(status="placed").count()
    assigned = Order.query.filter_by(status="assigned").count()
    in_transit = Order.query.filter_by(status="in_transit").count()
    delivered = Order.query.filter_by(status="delivered").count()
    cancelled = Order.query.filter_by(status="cancelled").count()

    # Priority breakdown of active (not delivered/cancelled) orders
    active_filter = Order.query.filter(Order.status.in_(["placed", "assigned", "picked_up", "in_transit"]))
    high = active_filter.filter(Order.priority >= 2).count()
    normal = active_filter.filter_by(priority=1).count()

    total_agents = Agent.query.count()
    online = Agent.query.filter_by(status="online").count()
    busy = Agent.query.filter_by(status="busy").count()
    offline = Agent.query.filter_by(status="offline").count()

    active_assignments = Assignment.query.filter_by(status="active").count()

    total_gates = Gate.query.count()
    verified_gates = Gate.query.filter(Gate.confidence_score >= 70).count()
    total_reports = GateReport.query.count()

    return jsonify({
        "orders": {
            "total": total_orders,
            "placed": placed,
            "assigned": assigned,
            "in_transit": in_transit,
            "delivered": delivered,
            "cancelled": cancelled,
            "high": high,
            "normal": normal
        },
        "agents": {
            "total": total_agents,
            "online": online,
            "busy": busy,
            "offline": offline
        },
        "assignments": {
            "active": active_assignments
        },
        "gates": {
            "total": total_gates,
            "verified": verified_gates,
            "total_reports": total_reports
        }
    }), 200

@analytics_bp.route("/analytics/insights")
def insights():
    """
    The metrics that prove LastMile's value:
    1. ETA accuracy (ML proof)
    2. Gate verification tiers (LastGate proof)
    3. VRP efficiency (routing proof)
    """
    # ===== 1. ETA ACCURACY =====
    completed = Assignment.query.filter(
        Assignment.actual_seconds.isnot(None),
        Assignment.eta_seconds.isnot(None)
    ).all()

    eta_accuracy = {
        "sample_size": len(completed),
        "mae_minutes": 0,
        "within_5min_percent": 0,
        "predictions": []
    }

    if completed:
        errors = []
        within_5min = 0
        for a in completed:
            error_sec = abs(a.eta_seconds - a.actual_seconds)
            errors.append(error_sec)
            if error_sec <= 300:  # within 5 minutes
                within_5min += 1
            eta_accuracy["predictions"].append({
                "predicted_min": round(a.eta_seconds / 60, 1),
                "actual_min": round(a.actual_seconds / 60, 1)
            })

        eta_accuracy["mae_minutes"] = round(sum(errors) / len(errors) / 60, 1)
        eta_accuracy["within_5min_percent"] = round(within_5min / len(completed) * 100)

    # ===== 2. GATE VERIFICATION TIERS =====
    verified = Gate.query.filter(Gate.confidence_score >= 70).count()
    building = Gate.query.filter(Gate.confidence_score >= 30, Gate.confidence_score < 70).count()
    unreliable = Gate.query.filter(Gate.confidence_score < 30).count()

    # Estimated time saved: each verified gate saves ~4 min per delivery
    # Count deliveries to verified-gate addresses
    AVG_MINUTES_SAVED_PER_GATE = 4
    estimated_minutes_saved = verified * AVG_MINUTES_SAVED_PER_GATE

    gate_tiers = {
        "verified": verified,
        "building_trust": building,
        "unreliable": unreliable,
        "estimated_minutes_saved": estimated_minutes_saved
    }

    # ===== 3. VRP EFFICIENCY =====
    all_completed = Assignment.query.filter(Assignment.distance_km.isnot(None)).all()
    total_distance = sum(a.distance_km for a in all_completed)
    avg_distance = round(total_distance / len(all_completed), 2) if all_completed else 0

    vrp_efficiency = {
        "total_distance_km": round(total_distance, 1),
        "avg_distance_per_delivery_km": avg_distance,
        "total_assignments": len(all_completed)
    }

    return jsonify({
        "eta_accuracy": eta_accuracy,
        "gate_tiers": gate_tiers,
        "vrp_efficiency": vrp_efficiency
    }), 200