import uuid
from datetime import datetime, timezone
from app.extensions import db


# Valid state transitions — this IS the state machine
VALID_TRANSITIONS = {
    "placed":      ["assigned", "cancelled"],
    "assigned":    ["picked_up", "reassigning", "cancelled"],
    "reassigning": ["assigned"],
    "picked_up":   ["in_transit", "reassigning"],
    "in_transit":  ["delivered"],
    "delivered":   [],
    "cancelled":   []
}


class Order(db.Model):
    __tablename__ = "orders"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    customer_name = db.Column(db.String(100), nullable=False)
    customer_phone = db.Column(db.String(15), nullable=False)
    pickup_lat = db.Column(db.Float, nullable=False)
    pickup_lng = db.Column(db.Float, nullable=False)
    delivery_lat = db.Column(db.Float, nullable=False)
    delivery_lng = db.Column(db.Float, nullable=False)
    address_id = db.Column(db.String(36), db.ForeignKey("addresses.id"), nullable=True)
    status = db.Column(db.String(20), default="placed")
    priority = db.Column(db.Integer, default=1)       # 1 = normal, 2 = high, 3 = urgent
    weight_kg = db.Column(db.Float, default=1.0)
    placed_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    assigned_at = db.Column(db.DateTime, nullable=True)
    delivered_at = db.Column(db.DateTime, nullable=True)

    # Relationships
    assignments = db.relationship("Assignment", backref="order", lazy=True)

    def can_transition_to(self, new_status):
        """Check if the state transition is valid."""
        return new_status in VALID_TRANSITIONS.get(self.status, [])

    def transition_to(self, new_status):
        """Attempt state transition. Returns True if successful, False if invalid."""
        if not self.can_transition_to(new_status):
            return False

        self.status = new_status

        # Record timestamps for key transitions
        if new_status == "assigned":
            self.assigned_at = datetime.now(timezone.utc)
        elif new_status == "delivered":
            self.delivered_at = datetime.now(timezone.utc)

        return True

    def to_dict(self):
        return {
            "id": self.id,
            "customer_name": self.customer_name,
            "customer_phone": self.customer_phone,
            "pickup_lat": self.pickup_lat,
            "pickup_lng": self.pickup_lng,
            "delivery_lat": self.delivery_lat,
            "delivery_lng": self.delivery_lng,
            "address_id": self.address_id,
            "status": self.status,
            "priority": self.priority,
            "weight_kg": self.weight_kg,
            "placed_at": self.placed_at.isoformat() if self.placed_at else None,
            "assigned_at": self.assigned_at.isoformat() if self.assigned_at else None,
            "delivered_at": self.delivered_at.isoformat() if self.delivered_at else None
        }