import uuid
from datetime import datetime, timezone
from app.extensions import db


class Gate(db.Model):
    __tablename__ = "gates"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    address_id = db.Column(db.String(36), db.ForeignKey("addresses.id"), nullable=False)
    gate_name = db.Column(db.String(100), nullable=False)
    gate_lat = db.Column(db.Float, nullable=False)
    gate_lng = db.Column(db.Float, nullable=False)
    entry_type = db.Column(db.String(30), default="service")  # service, main, side
    access_note = db.Column(db.String(300), nullable=True)
    confidence_score = db.Column(db.Integer, default=50)  # 0 to 100
    report_count = db.Column(db.Integer, default=0)
    last_verified = db.Column(db.DateTime, nullable=True)

    # Relationship
    reports = db.relationship("GateReport", backref="gate", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "address_id": self.address_id,
            "gate_name": self.gate_name,
            "gate_lat": self.gate_lat,
            "gate_lng": self.gate_lng,
            "entry_type": self.entry_type,
            "access_note": self.access_note,
            "confidence_score": self.confidence_score,
            "report_count": self.report_count,
            "last_verified": self.last_verified.isoformat() if self.last_verified else None
        }


class GateReport(db.Model):
    __tablename__ = "gate_reports"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    gate_id = db.Column(db.String(36), db.ForeignKey("gates.id"), nullable=False)
    order_id = db.Column(db.String(36), db.ForeignKey("orders.id"), nullable=True)
    verdict = db.Column(db.String(10), nullable=False)  # correct, wrong
    note = db.Column(db.String(300), nullable=True)
    reported_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self):
        return {
            "id": self.id,
            "gate_id": self.gate_id,
            "order_id": self.order_id,
            "verdict": self.verdict,
            "note": self.note,
            "reported_at": self.reported_at.isoformat()
        }