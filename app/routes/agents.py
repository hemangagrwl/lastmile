from flask import Blueprint, request, jsonify
from datetime import datetime, timezone
from app.extensions import db
from app.models.agent import Agent
from app.sse import sse_bus

agents_bp = Blueprint("agents", __name__)


@agents_bp.route("/agents", methods=["POST"])
def create_agent():
    data = request.get_json()

    required = ["name", "phone"]
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    agent = Agent(
        name=data["name"],
        phone=data["phone"],
        lat=data.get("lat"),
        lng=data.get("lng"),
        capacity=data.get("capacity", 3),
        speed_kmh=data.get("speed_kmh", 25.0),
        status="offline"
    )

    db.session.add(agent)
    db.session.commit()

    return jsonify({"message": "Agent registered", "agent": agent.to_dict()}), 201


@agents_bp.route("/agents", methods=["GET"])
def list_agents():
    status = request.args.get("status")

    query = Agent.query
    if status:
        query = query.filter_by(status=status)

    agents = query.all()

    return jsonify({"count": len(agents), "agents": [a.to_dict() for a in agents]}), 200


@agents_bp.route("/agents/<agent_id>", methods=["GET"])
def get_agent(agent_id):
    agent = Agent.query.get(agent_id)

    if not agent:
        return jsonify({"error": "Agent not found"}), 404

    return jsonify({"agent": agent.to_dict()}), 200


@agents_bp.route("/agents/<agent_id>/location", methods=["PATCH"])
def update_agent_location(agent_id):
    agent = Agent.query.get(agent_id)

    if not agent:
        return jsonify({"error": "Agent not found"}), 404

    data = request.get_json()

    if "lat" not in data or "lng" not in data:
        return jsonify({"error": "Both 'lat' and 'lng' are required"}), 400

    agent.lat = data["lat"]
    agent.lng = data["lng"]
    agent.last_seen = datetime.now(timezone.utc)
    db.session.commit()

    # Broadcast location update to all connected dashboards
    sse_bus.publish("agent_location", {
        "agent_id": agent.id,
        "name": agent.name,
        "lat": agent.lat,
        "lng": agent.lng,
        "status": agent.status
    })

    return jsonify({"message": "Location updated", "agent": agent.to_dict()}), 200


@agents_bp.route("/agents/<agent_id>/status", methods=["PATCH"])
def update_agent_status(agent_id):
    agent = Agent.query.get(agent_id)

    if not agent:
        return jsonify({"error": "Agent not found"}), 404

    data = request.get_json()
    new_status = data.get("status")

    valid_statuses = ["online", "offline", "busy"]
    if new_status not in valid_statuses:
        return jsonify({"error": f"Invalid status. Must be one of: {valid_statuses}"}), 400

    old_status = agent.status
    agent.status = new_status
    agent.last_seen = datetime.now(timezone.utc)
    db.session.commit()

    response = {"message": f"Agent status updated to {new_status}", "agent": agent.to_dict()}

    # If agent went offline, trigger reassignment
    if old_status in ["online", "busy"] and new_status == "offline":
        from app.engines.reassigner import reassign_for_agent
        reassignment = reassign_for_agent(agent_id)
        response["reassignment"] = reassignment

    return jsonify(response), 200