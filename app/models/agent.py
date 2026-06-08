import uuid
from datetime import datetime, timezone
from app.extensions import db


class Agent(db.Model):
    __tablename__ = "agents"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    lat = db.Column(db.Float, nullable=True)
    lng = db.Column(db.Float, nullable=True)
    status = db.Column(db.String(20), default="offline")  # online, offline, busy
    capacity = db.Column(db.Integer, default=3)
    speed_kmh = db.Column(db.Float, default=25.0)
    last_seen = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships — will connect to assignments later
    assignments = db.relationship("Assignment", backref="agent", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "lat": self.lat,
            "lng": self.lng,
            "status": self.status,
            "capacity": self.capacity,
            "speed_kmh": self.speed_kmh,
            "last_seen": self.last_seen.isoformat() if self.last_seen else None,
            "created_at": self.created_at.isoformat()
        }