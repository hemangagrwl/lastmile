import uuid
from datetime import datetime, timezone
from app.extensions import db


class Address(db.Model):
    __tablename__ = "addresses"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    raw_address = db.Column(db.String(300), nullable=False)
    lat = db.Column(db.Float, nullable=False)
    lng = db.Column(db.Float, nullable=False)
    locality = db.Column(db.String(100), nullable=True)
    city = db.Column(db.String(50), nullable=True)
    is_gated = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    orders = db.relationship("Order", backref="address", lazy=True)
    gates = db.relationship("Gate", backref="address", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "raw_address": self.raw_address,
            "lat": self.lat,
            "lng": self.lng,
            "locality": self.locality,
            "city": self.city,
            "is_gated": self.is_gated,
            "created_at": self.created_at.isoformat()
        }