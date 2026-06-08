from app.extensions import db
from app.models.agent import Agent
from app.models.order import Order
from app.models.assignment import Assignment
from app.engines.vrp_solver import solve


def reassign_for_agent(agent_id):
    """
    Handle agent dropout. Find their active orders,
    mark old assignments as reassigned, and re-run VRP
    for those orders among available agents.
    """
    agent = Agent.query.get(agent_id)
    if not agent:
        return {"error": "Agent not found"}

    # Find this agent's active assignments
    active_assignments = Assignment.query.filter_by(
        agent_id=agent_id,
        status="active"
    ).all()

    if not active_assignments:
        return {"message": "No active assignments to reassign"}

    # Collect the orders that need reassignment
    orphaned_orders = []
    for assignment in active_assignments:
        order = Order.query.get(assignment.order_id)

        # Only reassign orders not yet delivered
        if order and order.status in ["assigned", "picked_up", "in_transit"]:
            order.transition_to("reassigning")
            assignment.status = "reassigned"
            orphaned_orders.append(order)

    if not orphaned_orders:
        db.session.commit()
        return {"message": "No orders needed reassignment"}

    # Find available agents (exclude the dropout agent)
    available_agents = Agent.query.filter(
        Agent.status == "online",
        Agent.id != agent_id,
        Agent.lat.isnot(None),
        Agent.lng.isnot(None)
    ).all()

    if not available_agents:
        db.session.commit()
        return {
            "error": "No available agents for reassignment",
            "stranded_orders": [o.id for o in orphaned_orders]
        }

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
        for o in orphaned_orders
    ]

    # Run VRP on just the orphaned orders
    new_assignments, stats = solve(agents_data, orders_data)

    # Save new assignments and update order statuses
    # Save new assignments and update order statuses
    from app.engines.eta_model import predict_eta
    from app.engines.gate_engine import get_delivery_coordinates

    saved = []
    for a in new_assignments:
        order = Order.query.get(a["order_id"])

        # Predict ETA for the reassigned order (gate-aware)
        agent = Agent.query.get(a["agent_id"])
        delivery_coords = get_delivery_coordinates(order)
        is_gated = 1 if delivery_coords["source"] == "gate" else 0
        eta = predict_eta(
            distance_km=a["distance_km"],
            agent_speed_kmh=agent.speed_kmh,
            weight_kg=order.weight_kg,
            is_gated=is_gated
        )

        new_assignment = Assignment(
            order_id=a["order_id"],
            agent_id=a["agent_id"],
            distance_km=a["distance_km"],
            eta_seconds=eta,
            sequence=a["sequence"]
        )
        db.session.add(new_assignment)

        order.transition_to("assigned")

        saved.append(new_assignment)

    db.session.commit()

    return {
        "message": f"Reassigned {len(saved)} orders",
        "dropped_agent": agent_id,
        "reassigned": [s.to_dict() for s in saved],
        "solver_stats": stats
    }