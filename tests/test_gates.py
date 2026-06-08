from app.extensions import db
from app.models.address import Address
from app.models.gate import Gate


def create_test_address_and_gate(app):
    """Helper: create an address with a gate, return the gate id."""
    with app.app_context():
        address = Address(raw_address="Test Apartments", lat=28.5, lng=77.3, is_gated=True)
        db.session.add(address)
        db.session.commit()

        gate = Gate(
            address_id=address.id,
            gate_name="Test Gate",
            gate_lat=28.5,
            gate_lng=77.3
        )
        db.session.add(gate)
        db.session.commit()
        return gate.id


def test_new_gate_starts_at_confidence_50(app, client, auth_headers):
    """A newly registered gate should start at confidence 50."""
    with app.app_context():
        address = Address(raw_address="X", lat=28.5, lng=77.3, is_gated=True)
        db.session.add(address)
        db.session.commit()
        address_id = address.id

    resp = client.post("/api/v1/gates", json={
        "address_id": address_id,
        "gate_name": "Gate A",
        "gate_lat": 28.5,
        "gate_lng": 77.3
    }, headers=auth_headers)

    assert resp.status_code == 201
    assert resp.get_json()["gate"]["confidence_score"] == 50


def test_correct_report_increases_confidence_by_5(app, client, auth_headers):
    """A 'correct' report should push confidence from 50 to 55."""
    gate_id = create_test_address_and_gate(app)

    resp = client.post(f"/api/v1/gates/{gate_id}/report", json={
        "verdict": "correct"
    }, headers=auth_headers)

    assert resp.status_code == 201
    assert resp.get_json()["updated_confidence"] == 55


def test_wrong_report_decreases_confidence_by_15(app, client, auth_headers):
    """A 'wrong' report should drop confidence from 50 to 35."""
    gate_id = create_test_address_and_gate(app)

    resp = client.post(f"/api/v1/gates/{gate_id}/report", json={
        "verdict": "wrong"
    }, headers=auth_headers)

    assert resp.status_code == 201
    assert resp.get_json()["updated_confidence"] == 35


def test_confidence_never_exceeds_100(app, client, auth_headers):
    """Many correct reports should cap confidence at 100, not exceed it."""
    gate_id = create_test_address_and_gate(app)

    # 50 + (15 × 5) = 125, but should cap at 100
    for _ in range(15):
        client.post(f"/api/v1/gates/{gate_id}/report",
                    json={"verdict": "correct"}, headers=auth_headers)

    with app.app_context():
        gate = Gate.query.get(gate_id)
        assert gate.confidence_score == 100


def test_confidence_never_goes_below_0(app, client, auth_headers):
    """Many wrong reports should floor confidence at 0, not go negative."""
    gate_id = create_test_address_and_gate(app)

    for _ in range(10):
        client.post(f"/api/v1/gates/{gate_id}/report",
                    json={"verdict": "wrong"}, headers=auth_headers)

    with app.app_context():
        gate = Gate.query.get(gate_id)
        assert gate.confidence_score == 0


def test_invalid_verdict_rejected(app, client, auth_headers):
    """A verdict other than correct/wrong should be rejected with 400."""
    gate_id = create_test_address_and_gate(app)

    resp = client.post(f"/api/v1/gates/{gate_id}/report", json={
        "verdict": "maybe"
    }, headers=auth_headers)

    assert resp.status_code == 400