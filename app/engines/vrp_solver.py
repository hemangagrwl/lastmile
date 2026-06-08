import random
from app.engines.osrm_client import haversine_distance, get_distance_matrix


def greedy_assign(agents, orders):
    """
    Phase 1: Global greedy assignment.

    Instead of "for each order, find nearest agent" (which causes far agents
    to grab orders that nearby agents should handle), this finds the single
    best (agent, order) pairing across ALL combinations at each step, assigns
    it, then repeats. This keeps nearby agents matched to nearby orders.

    Priority is handled by discounting the effective distance for urgent orders,
    so an urgent order is preferred without completely ignoring geography.
    """
    remaining_capacity = {a["id"]: a["capacity"] for a in agents}
    agent_order_count = {a["id"]: 0 for a in agents}
    agent_position = {a["id"]: (a["lat"], a["lng"]) for a in agents}

    # Online agents only
    available_agents = [a for a in agents if a.get("status") == "online"]

    unassigned = list(orders)
    assignments = []

    while unassigned:
        best_pairing = None
        best_score = float("inf")

        for order in unassigned:
            for agent in available_agents:
                if remaining_capacity[agent["id"]] <= 0:
                    continue

                pos = agent_position[agent["id"]]

                # Distance: agent's current position -> pickup -> delivery
                agent_to_pickup = haversine_distance(
                    pos[0], pos[1],
                    order["pickup_lat"], order["pickup_lng"]
                )
                pickup_to_delivery = haversine_distance(
                    order["pickup_lat"], order["pickup_lng"],
                    order["delivery_lat"], order["delivery_lng"]
                )
                total_distance = agent_to_pickup + pickup_to_delivery

                # Priority discount: urgent orders get a lower effective score
                # priority 1 = no discount, 2 = 15% off, 3 = 30% off
                priority_factor = 1.0 - (order["priority"] - 1) * 0.15
                score = total_distance * priority_factor

                if score < best_score:
                    best_score = score
                    best_pairing = {
                        "order": order,
                        "agent": agent,
                        "distance": round(total_distance, 2)
                    }

        # No agent could take any remaining order — stop
        if best_pairing is None:
            break

        order = best_pairing["order"]
        agent = best_pairing["agent"]

        remaining_capacity[agent["id"]] -= 1
        agent_order_count[agent["id"]] += 1
        agent_position[agent["id"]] = (order["delivery_lat"], order["delivery_lng"])

        assignments.append({
            "order_id": order["id"],
            "agent_id": agent["id"],
            "distance_km": best_pairing["distance"],
            "sequence": agent_order_count[agent["id"]]
        })

        unassigned.remove(order)

    return assignments


def two_opt_improve(assignments, agents, orders, max_iterations=100):
    """
    Phase 2: 2-opt local search improvement.
    
    Try swapping agents between pairs of assignments.
    Keep the swap if total distance decreases.
    """
    if len(assignments) < 2:
        return assignments

    # Build lookup dicts for quick access
    agent_lookup = {a["id"]: a for a in agents}
    order_lookup = {o["id"]: o for o in orders}

    def compute_distance(assignment):
        """Recalculate distance for an assignment."""
        agent = agent_lookup[assignment["agent_id"]]
        order = order_lookup[assignment["order_id"]]

        agent_to_pickup = haversine_distance(
            agent["lat"], agent["lng"],
            order["pickup_lat"], order["pickup_lng"]
        )
        pickup_to_delivery = haversine_distance(
            order["pickup_lat"], order["pickup_lng"],
            order["delivery_lat"], order["delivery_lng"]
        )
        return round(agent_to_pickup + pickup_to_delivery, 2)

    improved = True
    iterations = 0

    while improved and iterations < max_iterations:
        improved = False
        iterations += 1

        for i in range(len(assignments)):
            for j in range(i + 1, len(assignments)):
                a1 = assignments[i]
                a2 = assignments[j]

                # Current total distance for this pair
                current_total = a1["distance_km"] + a2["distance_km"]

                # Try swapping agents
                a1_swapped = {**a1, "agent_id": a2["agent_id"]}
                a2_swapped = {**a2, "agent_id": a1["agent_id"]}

                new_d1 = compute_distance(a1_swapped)
                new_d2 = compute_distance(a2_swapped)
                new_total = new_d1 + new_d2

                # Keep swap if it reduces total distance
                if new_total < current_total:
                    assignments[i] = {**a1_swapped, "distance_km": new_d1}
                    assignments[j] = {**a2_swapped, "distance_km": new_d2}
                    improved = True

    return assignments


def solve(agents, orders):
    """
    Full VRP solver: greedy assignment + 2-opt improvement.
    
    Returns:
        assignments: list of {order_id, agent_id, distance_km, sequence}
        stats: dict with solver metadata
    """
    # Phase 1: Greedy
    assignments = greedy_assign(agents, orders)

    total_before = sum(a["distance_km"] for a in assignments)

    # Phase 2: 2-opt improvement
    assignments = two_opt_improve(assignments, agents, orders)

    total_after = sum(a["distance_km"] for a in assignments)

    stats = {
        "total_orders": len(orders),
        "assigned_orders": len(assignments),
        "unassigned_orders": len(orders) - len(assignments),
        "total_distance_before_opt": round(total_before, 2),
        "total_distance_after_opt": round(total_after, 2),
        "distance_saved_km": round(total_before - total_after, 2),
        "improvement_percent": round(
            ((total_before - total_after) / total_before * 100) if total_before > 0 else 0, 1
        )
    }

    return assignments, stats