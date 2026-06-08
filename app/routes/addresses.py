from flask import Blueprint, request, jsonify
from app.extensions import db
from app.models.address import Address

addresses_bp = Blueprint("addresses", __name__)


@addresses_bp.route("/addresses", methods=["POST"])
def create_address():
    data = request.get_json()

    required = ["raw_address", "lat", "lng"]
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    address = Address(
        raw_address=data["raw_address"],
        lat=data["lat"],
        lng=data["lng"],
        locality=data.get("locality"),
        city=data.get("city"),
        is_gated=data.get("is_gated", False)
    )

    db.session.add(address)
    db.session.commit()

    return jsonify({"message": "Address created", "address": address.to_dict()}), 201


@addresses_bp.route("/addresses", methods=["GET"])
def list_addresses():
    addresses = Address.query.all()
    return jsonify({"count": len(addresses), "addresses": [a.to_dict() for a in addresses]}), 200