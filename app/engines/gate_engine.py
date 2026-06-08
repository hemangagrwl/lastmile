from app.models.address import Address
from app.models.gate import Gate


def lookup_gate(address_id):
    """
    Find the best verified gate for a delivery address.
    Returns gate dict if found, None if address isn't gated.
    
    Selection logic:
    1. Address must be flagged as gated
    2. Pick gate with highest confidence_score
    3. Only return gates with confidence >= 30 (below 30 = unreliable)
    """
    address = Address.query.get(address_id)
    if not address or not address.is_gated:
        return None

    best_gate = Gate.query.filter(
        Gate.address_id == address_id,
        Gate.confidence_score >= 30
    ).order_by(Gate.confidence_score.desc()).first()

    if not best_gate:
        return None

    return {
        "gate_id": best_gate.id,
        "gate_name": best_gate.gate_name,
        "gate_lat": best_gate.gate_lat,
        "gate_lng": best_gate.gate_lng,
        "entry_type": best_gate.entry_type,
        "access_note": best_gate.access_note,
        "confidence_score": best_gate.confidence_score
    }


def get_delivery_coordinates(order):
    """
    Get the actual coordinates a rider should navigate to.
    If the delivery address has a verified gate, use gate coordinates.
    Otherwise, use the order's delivery coordinates.
    
    This is the core of LastGate — the rider's route ends at the
    correct entrance, not the building's centre pin.
    """
    gate_info = None

    if order.address_id:
        gate_info = lookup_gate(order.address_id)

    if gate_info:
        return {
            "lat": gate_info["gate_lat"],
            "lng": gate_info["gate_lng"],
            "source": "gate",
            "gate_name": gate_info["gate_name"],
            "access_note": gate_info["access_note"],
            "confidence": gate_info["confidence_score"]
        }
    else:
        return {
            "lat": order.delivery_lat,
            "lng": order.delivery_lng,
            "source": "address",
            "gate_name": None,
            "access_note": None,
            "confidence": None
        }