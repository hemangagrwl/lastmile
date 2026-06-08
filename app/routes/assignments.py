from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models.agent import Agent
from app.models.order import Order
from app.models.assignment import Assignment
from app.engines.vrp_solver import solve
from app.engines.eta_model import predict_eta
from app.engines.gate_engine import get_delivery_coordinates
from app.sse import sse_bus

assignments_bp = Blueprint("assignments", __name__)


@assignments_bp.route("/assignments/run", methods=["POST"])
def run_assignment():
    """Trigger VRP solver — assign pending orders to available agents."""

    # Get all orders in 'placed' status (waiting for assignment)
    pending_orders = Order.query.filter_by(status="placed").all()
    if not pending_orders:
        return jsonify({"message": "No pending orders to assign"}), 200

    # Get all online agents
    available_agents = Agent.query.filter_by(status="online").all()
    if not available_agents:
        return jsonify({"error": "No available agents online"}), 400

    # Convert to dicts for the solver
    agents_data = [
        {
            "id": a.id,
            "lat": a.lat,
            "lng": a.lng,
            "capacity": a.capacity,
            "speed_kmh": a.speed_kmh,
            "status": a.status
        }
        for a in available_agents
        if a.lat is not None and a.lng is not None
    ]

    orders_data = [
        {
            "id": o.id,
            "pickup_lat": o.pickup_lat,
            "pickup_lng": o.pickup_lng,
            "delivery_lat": o.delivery_lat,
            "delivery_lng": o.delivery_lng,
            "priority": o.priority
        }
        for o in pending_orders
    ]

    # Run VRP solver
    assignments, stats = solve(agents_data, orders_data)

    # Save assignments to DB and update order statuses
    saved = []
    for a in assignments:
        # Get delivery coordinates (gate-aware)
        order = Order.query.get(a["order_id"])
        delivery_coords = get_delivery_coordinates(order)

        # Predict ETA using ML model
        agent = Agent.query.get(a["agent_id"])
        is_gated = 1 if delivery_coords["source"] == "gate" else 0
        eta = predict_eta(
            distance_km=a["distance_km"],
            agent_speed_kmh=agent.speed_kmh,
            weight_kg=order.weight_kg,
            is_gated=is_gated
        )

        assignment = Assignment(
            order_id=a["order_id"],
            agent_id=a["agent_id"],
            distance_km=a["distance_km"],
            eta_seconds=eta,
            sequence=a["sequence"]
        )
        db.session.add(assignment)

        # Transition order from placed → assigned
        order.transition_to("assigned")

        # Set agent to busy if at full capacity
        active_count = Assignment.query.filter_by(
            agent_id=agent.id, status="active"
        ).count()
        if active_count + 1 >= agent.capacity:
            agent.status = "busy"

        saved.append(assignment)
    # Broadcast assignment events
    for s in saved:
        sse_bus.publish("new_assignment", {
            "assignment_id": s.id,
            "order_id": s.order_id,
            "agent_id": s.agent_id,
            "distance_km": s.distance_km,
            "eta_seconds": s.eta_seconds
        })

    db.session.commit()

    return jsonify({
        "message": f"Assigned {len(saved)} orders",
        "assignments": [s.to_dict() for s in saved],
        "solver_stats": stats
    }), 201


@assignments_bp.route("/assignments", methods=["GET"])
def list_assignments():
    """List all assignments with optional status filter."""
    status = request.args.get("status")

    query = Assignment.query
    if status:
        query = query.filter_by(status=status)

    assignments = query.order_by(Assignment.assigned_at.desc()).all()

    return jsonify({
        "count": len(assignments),
        "assignments": [a.to_dict() for a in assignments]
    }), 200