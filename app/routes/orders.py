from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models.order import Order, VALID_TRANSITIONS
from app.sse import sse_bus

orders_bp = Blueprint("orders", __name__)


@orders_bp.route("/orders", methods=["POST"])
def create_order():
    data = request.get_json()

    # Validate required fields
    required = ["customer_name", "customer_phone", "pickup_lat", "pickup_lng", "delivery_lat", "delivery_lng"]
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    order = Order(
        customer_name=data["customer_name"],
        customer_phone=data["customer_phone"],
        pickup_lat=data["pickup_lat"],
        pickup_lng=data["pickup_lng"],
        delivery_lat=data["delivery_lat"],
        delivery_lng=data["delivery_lng"],
        priority=data.get("priority", 1),
        weight_kg=data.get("weight_kg", 1.0),
        address_id=data.get("address_id")
    )

    db.session.add(order)
    db.session.commit()

    return jsonify({"message": "Order placed", "order": order.to_dict()}), 201

@orders_bp.route("/orders", methods=["GET"])
def list_orders():
    # Optional filters via query params
    status = request.args.get("status")
    priority = request.args.get("priority", type=int)

    query = Order.query

    if status:
        query = query.filter_by(status=status)
    if priority:
        query = query.filter_by(priority=priority)

    orders = query.order_by(Order.placed_at.desc()).all()

    return jsonify({"count": len(orders), "orders": [o.to_dict() for o in orders]}), 200


@orders_bp.route("/orders/<order_id>", methods=["GET"])
def get_order(order_id):
    order = Order.query.get(order_id)

    if not order:
        return jsonify({"error": "Order not found"}), 404

    return jsonify({"order": order.to_dict()}), 200


@orders_bp.route("/orders/<order_id>/status", methods=["PATCH"])
def update_order_status(order_id):
    order = Order.query.get(order_id)

    if not order:
        return jsonify({"error": "Order not found"}), 404

    data = request.get_json()
    new_status = data.get("status")

    if not new_status:
        return jsonify({"error": "Missing 'status' field"}), 400

    if not order.can_transition_to(new_status):
        return jsonify({
            "error": "Invalid state transition",
            "current_status": order.status,
            "requested_status": new_status,
            "allowed_transitions": VALID_TRANSITIONS.get(order.status, [])
        }), 422

    order.transition_to(new_status)

    # When delivered, record actual delivery time on the active assignment
    # When delivered, record actual delivery time on the active assignment
    if new_status == "delivered":
        from app.models.assignment import Assignment
        from datetime import datetime, timezone

        assignment = Assignment.query.filter_by(
            order_id=order.id, status="active"
        ).first()

        if assignment:
            # Simulation can pass a realistic actual_seconds; otherwise use elapsed
            if "actual_seconds" in data:
                assignment.actual_seconds = int(data["actual_seconds"])
            else:
                elapsed = (datetime.now(timezone.utc) - assignment.assigned_at.replace(tzinfo=timezone.utc)).total_seconds()
                assignment.actual_seconds = int(elapsed)
            assignment.status = "completed"
            assignment.completed_at = datetime.now(timezone.utc)

    db.session.commit()

    sse_bus.publish("order_status", {
        "order_id": order.id,
        "customer_name": order.customer_name,
        "status": new_status,
        "delivery_lat": order.delivery_lat,
        "delivery_lng": order.delivery_lng
    })

    return jsonify({"message": f"Order status updated to {new_status}", "order": order.to_dict()}), 200