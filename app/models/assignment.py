import uuid
from datetime import datetime, timezone
from app.extensions import db


class Assignment(db.Model):
    __tablename__ = "assignments"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    order_id = db.Column(db.String(36), db.ForeignKey("orders.id"), nullable=False)
    agent_id = db.Column(db.String(36), db.ForeignKey("agents.id"), nullable=False)
    status = db.Column(db.String(20), default="active")  # active, completed, reassigned
    distance_km = db.Column(db.Float, nullable=True)
    eta_seconds = db.Column(db.Integer, nullable=True)
    actual_seconds = db.Column(db.Integer, nullable=True)
    sequence = db.Column(db.Integer, default=1)
    assigned_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "agent_id": self.agent_id,
            "status": self.status,
            "distance_km": self.distance_km,
            "eta_seconds": self.eta_seconds,
            "actual_seconds": self.actual_seconds,
            "sequence": self.sequence,
            "assigned_at": self.assigned_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }