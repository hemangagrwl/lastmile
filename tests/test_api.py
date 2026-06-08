def test_health_check_no_auth_required(client):
    """Health endpoint should work without an API key."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"


def test_protected_endpoint_rejects_without_key(client):
    """Creating an order without an API key should return 401."""
    resp = client.post("/api/v1/orders", json={
        "customer_name": "Test",
        "customer_phone": "123",
        "pickup_lat": 28.6, "pickup_lng": 77.2,
        "delivery_lat": 28.5, "delivery_lng": 77.3
    })
    assert resp.status_code == 401


def test_create_order_with_key_succeeds(client, auth_headers):
    """Creating an order with a valid key should return 201."""
    resp = client.post("/api/v1/orders", json={
        "customer_name": "Rahul",
        "customer_phone": "9876543210",
        "pickup_lat": 28.6, "pickup_lng": 77.2,
        "delivery_lat": 28.5, "delivery_lng": 77.3
    }, headers=auth_headers)

    assert resp.status_code == 201
    data = resp.get_json()
    assert data["order"]["customer_name"] == "Rahul"
    assert data["order"]["status"] == "placed"


def test_create_order_missing_fields_rejected(client, auth_headers):
    """Missing required fields should return 400."""
    resp = client.post("/api/v1/orders", json={
        "customer_name": "Incomplete"
    }, headers=auth_headers)

    assert resp.status_code == 400


def test_order_valid_state_transition(client, auth_headers):
    """placed -> assigned should succeed."""
    # Create an order
    create = client.post("/api/v1/orders", json={
        "customer_name": "Test",
        "customer_phone": "123",
        "pickup_lat": 28.6, "pickup_lng": 77.2,
        "delivery_lat": 28.5, "delivery_lng": 77.3
    }, headers=auth_headers)
    order_id = create.get_json()["order"]["id"]

    # placed -> assigned is valid
    resp = client.patch(f"/api/v1/orders/{order_id}/status",
                        json={"status": "assigned"}, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.get_json()["order"]["status"] == "assigned"


def test_order_invalid_state_transition_rejected(client, auth_headers):
    """placed -> delivered (skipping steps) should return 422."""
    create = client.post("/api/v1/orders", json={
        "customer_name": "Test",
        "customer_phone": "123",
        "pickup_lat": 28.6, "pickup_lng": 77.2,
        "delivery_lat": 28.5, "delivery_lng": 77.3
    }, headers=auth_headers)
    order_id = create.get_json()["order"]["id"]

    # placed -> delivered is INVALID (must go through assigned, picked_up, in_transit)
    resp = client.patch(f"/api/v1/orders/{order_id}/status",
                        json={"status": "delivered"}, headers=auth_headers)
    assert resp.status_code == 422


def test_get_nonexistent_order_returns_404(client, auth_headers):
    """Fetching an order that doesn't exist should return 404."""
    resp = client.get("/api/v1/orders/nonexistent-id", headers=auth_headers)
    assert resp.status_code == 404


def test_register_agent(client, auth_headers):
    """Registering an agent should succeed and default to offline."""
    resp = client.post("/api/v1/agents", json={
        "name": "Vikram",
        "phone": "9988776655"
    }, headers=auth_headers)

    assert resp.status_code == 201
    data = resp.get_json()
    assert data["agent"]["name"] == "Vikram"
    assert data["agent"]["status"] == "offline"