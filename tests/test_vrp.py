from app.engines.vrp_solver import greedy_assign, two_opt_improve, solve


def make_agent(id, lat, lng, capacity=3, status="online"):
    return {"id": id, "lat": lat, "lng": lng, "capacity": capacity,
            "speed_kmh": 25.0, "status": status}


def make_order(id, plat, plng, dlat, dlng, priority=1):
    return {"id": id, "pickup_lat": plat, "pickup_lng": plng,
            "delivery_lat": dlat, "delivery_lng": dlng, "priority": priority}


def test_greedy_assigns_all_orders_when_capacity_available():
    """Every order should get assigned if agents have capacity."""
    agents = [make_agent("a1", 28.6, 77.2), make_agent("a2", 28.5, 77.3)]
    orders = [
        make_order("o1", 28.61, 77.21, 28.55, 77.35),
        make_order("o2", 28.51, 77.31, 28.60, 77.25),
    ]
    assignments = greedy_assign(agents, orders)
    assert len(assignments) == 2

    assigned_order_ids = {a["order_id"] for a in assignments}
    assert assigned_order_ids == {"o1", "o2"}


def test_greedy_respects_capacity():
    """An agent should never get more orders than its capacity."""
    agents = [make_agent("a1", 28.6, 77.2, capacity=2)]
    orders = [
        make_order("o1", 28.61, 77.21, 28.55, 77.35),
        make_order("o2", 28.61, 77.21, 28.55, 77.35),
        make_order("o3", 28.61, 77.21, 28.55, 77.35),
    ]
    assignments = greedy_assign(agents, orders)
    # Only 2 orders can be assigned (capacity = 2)
    assert len(assignments) == 2


def test_offline_agents_are_skipped():
    """Offline agents should never receive assignments."""
    agents = [make_agent("a1", 28.6, 77.2, status="offline")]
    orders = [make_order("o1", 28.61, 77.21, 28.55, 77.35)]
    assignments = greedy_assign(agents, orders)
    # No online agents — nothing assigned
    assert len(assignments) == 0


def test_no_agents_means_no_assignments():
    """With no agents, nothing should be assigned."""
    assignments = greedy_assign([], [make_order("o1", 28.6, 77.2, 28.5, 77.3)])
    assert len(assignments) == 0


def test_solve_returns_stats():
    """The full solve() should return assignments and stats."""
    agents = [make_agent("a1", 28.6, 77.2), make_agent("a2", 28.5, 77.3)]
    orders = [
        make_order("o1", 28.61, 77.21, 28.55, 77.35),
        make_order("o2", 28.51, 77.31, 28.60, 77.25),
    ]
    assignments, stats = solve(agents, orders)

    assert "total_orders" in stats
    assert "assigned_orders" in stats
    assert stats["total_orders"] == 2
    assert stats["assigned_orders"] == 2


def test_two_opt_never_increases_distance():
    """2-opt should never make the solution worse."""
    agents = [make_agent("a1", 28.6, 77.2), make_agent("a2", 28.5, 77.3)]
    orders = [
        make_order("o1", 28.61, 77.21, 28.55, 77.35),
        make_order("o2", 28.51, 77.31, 28.60, 77.25),
    ]
    greedy = greedy_assign(agents, orders)
    dist_before = sum(a["distance_km"] for a in greedy)

    improved = two_opt_improve(greedy, agents, orders)
    dist_after = sum(a["distance_km"] for a in improved)

    # 2-opt should improve or keep the same, never worsen
    assert dist_after <= dist_before + 0.01  # tiny float tolerance