import requests
import time
import random
import sys

BASE_URL = "http://127.0.0.1:5000/api/v1"
API_KEY = "lastmile-dev-key-2024"
HEADERS = {"X-API-Key": API_KEY}

# ===== DELHI LOCATIONS =====

RESTAURANTS = [
    {"name": "Connaught Place Restaurant", "lat": 28.6315, "lng": 77.2167},
    {"name": "Hauz Khas Cafe", "lat": 28.5494, "lng": 77.2001},
    {"name": "Saket Food Court", "lat": 28.5244, "lng": 77.2090},
    {"name": "Karol Bagh Dhaba", "lat": 28.6519, "lng": 77.1907},
    {"name": "Lajpat Nagar Eatery", "lat": 28.5700, "lng": 77.2437},
    {"name": "Rajouri Garden Kitchen", "lat": 28.6492, "lng": 77.1212},
]

DELIVERY_ADDRESSES = [
    {
        "name": "Vasant Kunj Apartments", "lat": 28.5196, "lng": 77.1567,
        "gated": True, "gate_name": "Service Gate A", "gate_lat": 28.5192, "gate_lng": 77.1560,
        "access_note": "Tell guard delivery, he opens boomgate"
    },
    {
        "name": "Mayur Vihar Phase 1", "lat": 28.5937, "lng": 77.2972,
        "gated": True, "gate_name": "Back Entrance", "gate_lat": 28.5940, "gate_lng": 77.2965,
        "access_note": "Use back gate, main gate closed for deliveries after 8pm"
    },
    {
        "name": "Green Park House", "lat": 28.5592, "lng": 77.2069,
        "gated": False
    },
    {
        "name": "Defence Colony", "lat": 28.5733, "lng": 77.2322,
        "gated": True, "gate_name": "Gate 3 Service", "gate_lat": 28.5730, "gate_lng": 77.2318,
        "access_note": "Gate 3 only, guards check delivery ID"
    },
    {
        "name": "Greater Kailash 2", "lat": 28.5413, "lng": 77.2434,
        "gated": True, "gate_name": "South Service Gate", "gate_lat": 28.5410, "gate_lng": 77.2430,
        "access_note": "South gate for deliveries, ring bell twice"
    },
    {
        "name": "Janakpuri B Block", "lat": 28.6219, "lng": 77.0817,
        "gated": False
    },
    {
        "name": "Sarita Vihar Complex", "lat": 28.5310, "lng": 77.2890,
        "gated": True, "gate_name": "Tower B Entrance", "gate_lat": 28.5307, "gate_lng": 77.2885,
        "access_note": "Enter from Tower B side, parking near lift"
    },
    {
        "name": "Indirapuram Ghaziabad", "lat": 28.6410, "lng": 77.3580,
        "gated": True, "gate_name": "Main Delivery Gate", "gate_lat": 28.6406, "gate_lng": 77.3575,
        "access_note": "Delivery gate left of main entrance, always open"
    },
]

AGENT_START_LOCATIONS = [
    {"name": "Ravi", "lat": 28.6280, "lng": 77.2190, "speed": 22.0},
    {"name": "Sunil", "lat": 28.5560, "lng": 77.2100, "speed": 28.0},
    {"name": "Priya", "lat": 28.5700, "lng": 77.3100, "speed": 25.0},
    {"name": "Amit", "lat": 28.6500, "lng": 77.1500, "speed": 20.0},
    {"name": "Kavita", "lat": 28.5400, "lng": 77.2500, "speed": 26.0},
]


def post(endpoint, data=None):
    try:
        res = requests.post(f"{BASE_URL}{endpoint}", json=data, headers=HEADERS, timeout=10)
        return res.json()
    except Exception as e:
        print(f"  ERROR: {e}")
        return None


def patch(endpoint, data=None):
    try:
        res = requests.patch(f"{BASE_URL}{endpoint}", json=data, headers=HEADERS, timeout=10)
        return res.json()
    except Exception as e:
        print(f"  ERROR: {e}")
        return None


def get(endpoint):
    try:
        res = requests.get(f"{BASE_URL}{endpoint}", headers=HEADERS, timeout=10)
        return res.json()
    except Exception as e:
        print(f"  ERROR: {e}")
        return None


def interpolate_points(lat1, lng1, lat2, lng2, steps=15):
    points = []
    for i in range(1, steps + 1):
        fraction = i / steps
        lat = lat1 + (lat2 - lat1) * fraction
        lng = lng1 + (lng2 - lng1) * fraction
        lat += random.uniform(-0.0003, 0.0003)
        lng += random.uniform(-0.0003, 0.0003)
        points.append((round(lat, 6), round(lng, 6)))
    return points


def setup_addresses_and_gates():
    """Create addresses and register gates for gated complexes."""
    print("\n===== SETTING UP ADDRESSES & GATES =====")

    address_map = {}  # name -> address_id
    gate_map = {}     # address_id -> gate_id

    for addr in DELIVERY_ADDRESSES:
        result = post("/addresses", {
            "raw_address": addr["name"],
            "lat": addr["lat"],
            "lng": addr["lng"],
            "city": "Delhi",
            "is_gated": addr["gated"]
        })

        if result and "address" in result:
            address_id = result["address"]["id"]
            address_map[addr["name"]] = address_id

            if addr["gated"]:
                gate_result = post("/gates", {
                    "address_id": address_id,
                    "gate_name": addr["gate_name"],
                    "gate_lat": addr["gate_lat"],
                    "gate_lng": addr["gate_lng"],
                    "entry_type": "service",
                    "access_note": addr.get("access_note", "")
                })

                if gate_result and "gate" in gate_result:
                    gate_id = gate_result["gate"]["id"]
                    gate_map[address_id] = gate_id
                    print(f"  + {addr['name']} — gate: {addr['gate_name']} (confidence: 50)")
            else:
                print(f"  + {addr['name']} — no gate needed")

    return address_map, gate_map


def setup_agents():
    print("\n===== CREATING AGENTS =====")
    agent_ids = []

    for agent_data in AGENT_START_LOCATIONS:
        result = post("/agents", {
            "name": agent_data["name"],
            "phone": f"90000{random.randint(10000, 99999)}",
            "lat": agent_data["lat"],
            "lng": agent_data["lng"],
            "speed_kmh": agent_data["speed"]
        })

        if result and "agent" in result:
            agent_id = result["agent"]["id"]
            agent_ids.append(agent_id)
            patch(f"/agents/{agent_id}/status", {"status": "online"})
            print(f"  + {agent_data['name']} online at ({agent_data['lat']}, {agent_data['lng']})")

    return agent_ids


def create_orders(address_map, num_orders=8):
    print("\n===== CREATING ORDERS =====")
    order_ids = []
    order_address_names = {}

    customers = ["Aarav", "Diya", "Vihaan", "Ananya", "Arjun",
                  "Ishita", "Reyansh", "Saanvi"]

    focused_addresses = DELIVERY_ADDRESSES[:2]  # first 3, all gated
    for i in range(num_orders):
        restaurant = random.choice(RESTAURANTS)
        address = random.choice(focused_addresses)
        customer = customers[i % len(customers)]
        priority = random.choices([1, 2], weights=[70, 30])[0]
        weight = round(random.uniform(0.3, 5.0), 1)

        order_payload = {
            "customer_name": customer,
            "customer_phone": f"80000{random.randint(10000, 99999)}",
            "pickup_lat": restaurant["lat"],
            "pickup_lng": restaurant["lng"],
            "delivery_lat": address["lat"],
            "delivery_lng": address["lng"],
            "priority": priority,
            "weight_kg": weight
        }

        # Link to address if we have its id
        if address["name"] in address_map:
            order_payload["address_id"] = address_map[address["name"]]

        result = post("/orders", order_payload)

        if result and "order" in result:
            order_id = result["order"]["id"]
            order_ids.append(order_id)
            order_address_names[order_id] = address["name"]
            p_label = {1: "normal", 2: "high"}[priority]
            print(f"  + {customer}: {restaurant['name']} -> {address['name']} [{p_label}]")

    return order_ids, order_address_names


def run_vrp():
    print("\n===== RUNNING VRP SOLVER =====")
    result = post("/assignments/run")

    order_eta = {}

    if result and "assignments" in result:
        stats = result.get("solver_stats", {})
        print(f"  Assigned: {stats.get('assigned_orders', 0)} orders")
        print(f"  Total distance: {stats.get('total_distance_after_opt', 0)} km")
        print(f"  Optimisation: {stats.get('improvement_percent', 0)}%")

        for a in result["assignments"]:
            eta_min = round(a["eta_seconds"] / 60, 1) if a["eta_seconds"] else "?"
            order_eta[a["order_id"]] = a["eta_seconds"] or 600
            print(f"  -> Agent {a['agent_id'][:8]}... | {a['distance_km']}km | ETA: {eta_min}min")

        return result["assignments"], order_eta

    print("  No assignments made")
    return [], order_eta


def simulate_movement(assignments, order_address_names, address_map, gate_map, order_eta):
    print("\n===== STARTING LIVE SIMULATION =====")
    print("  Open http://127.0.0.1:5000/dashboard to watch")
    print("  Press Ctrl+C to stop\n")

    # Group assignments by agent
    agent_assignments = {}
    for a in assignments:
        aid = a["agent_id"]
        if aid not in agent_assignments:
            agent_assignments[aid] = []
        agent_assignments[aid].append(a)

    # Get agent positions
    agents_data = get("/agents")
    agent_positions = {}
    if agents_data:
        for agent in agents_data["agents"]:
            agent_positions[agent["id"]] = (agent["lat"], agent["lng"])

    # Get order details
    orders_data = get("/orders")
    order_details = {}
    if orders_data:
        for order in orders_data["orders"]:
            order_details[order["id"]] = order

    # Build route with events for each agent
    # Each route step is either a GPS point or an event (pickup/delivery)
    agent_routes = {}

    for agent_id, agent_assigns in agent_assignments.items():
        route = []  # list of {"type": "move"/"pickup"/"deliver", ...}
        current_pos = agent_positions.get(agent_id, (28.6139, 77.2090))
        sorted_assigns = sorted(agent_assigns, key=lambda x: x.get("sequence", 1))

        for assignment in sorted_assigns:
            order = order_details.get(assignment["order_id"], {})
            order_id = assignment["order_id"]
            pickup = (order.get("pickup_lat", 28.6), order.get("pickup_lng", 77.2))
            delivery = (order.get("delivery_lat", 28.5), order.get("delivery_lng", 77.3))

            # Move to pickup
            points = interpolate_points(current_pos[0], current_pos[1], pickup[0], pickup[1], steps=12)
            for p in points:
                route.append({"type": "move", "lat": p[0], "lng": p[1], "agent_id": agent_id})

            # Pickup event
            route.append({"type": "pickup", "order_id": order_id, "agent_id": agent_id})

            # Move to delivery
            points = interpolate_points(pickup[0], pickup[1], delivery[0], delivery[1], steps=12)
            for p in points:
                route.append({"type": "move", "lat": p[0], "lng": p[1], "agent_id": agent_id})

            # Delivery event
            route.append({
                "type": "deliver", "order_id": order_id, "agent_id": agent_id,
                "address_name": order_address_names.get(order_id)
            })

            current_pos = delivery

        agent_routes[agent_id] = route
        
        # Send the full planned route to the dashboard
        route_coords = [[a["lat"], a["lng"]] for a in route if a["type"] == "move"]
        post("/broadcast/route", {"agent_id": agent_id, "route": route_coords})

    max_steps = max(len(r) for r in agent_routes.values()) if agent_routes else 0

    # Animate
    for step in range(max_steps):
        for agent_id, route in agent_routes.items():
            if step >= len(route):
                continue

            action = route[step]

            if action["type"] == "move":
                patch(f"/agents/{agent_id}/location", {
                    "lat": action["lat"], "lng": action["lng"]
                })

            elif action["type"] == "pickup":
                order_id = action["order_id"]
                # assigned -> picked_up
                patch(f"/orders/{order_id}/status", {"status": "picked_up"})
                time.sleep(0.3)
                # picked_up -> in_transit
                patch(f"/orders/{order_id}/status", {"status": "in_transit"})
                print(f"\n  📦 Order {order_id[:8]}... PICKED UP")

            elif action["type"] == "deliver":
                order_id = action["order_id"]
                address_name = action.get("address_name")

                # Generate a realistic actual time = predicted ETA ± noise
                eta = order_eta.get(order_id, 600)
                actual = int(eta * random.uniform(0.85, 1.25))  # within ±15-25%

                patch(f"/orders/{order_id}/status", {
                    "status": "delivered",
                    "actual_seconds": actual
                })
                print(f"\n  ✅ Order {order_id[:8]}... DELIVERED "
                      f"(ETA {eta}s, actual {actual}s)")
                
                # Submit gate report if address has a gate
                if address_name and address_name in address_map:
                    addr_id = address_map[address_name]
                    if addr_id in gate_map:
                        gate_id = gate_map[addr_id]
                        # 80% chance rider reports correct, 20% wrong
                        verdict = random.choices(["correct", "wrong"], weights=[88, 12])[0]                        
                        notes = {
                            "correct": [
                                "Smooth entry, guard waved me through",
                                "Gate was correct, no issues",
                                "Easy access, good directions",
                                "Found it immediately"
                            ],
                            "wrong": [
                                "Gate was locked, had to call customer",
                                "This gate is under construction",
                                "Guard said use the other entrance"
                            ]
                        }
                        post(f"/gates/{gate_id}/report", {
                            "verdict": verdict,
                            "order_id": order_id,
                            "note": random.choice(notes[verdict])
                        })
                        symbol = "👍" if verdict == "correct" else "👎"
                        print(f"  {symbol} Gate report: {verdict} for {address_name}")

        # Progress bar
        progress = int((step + 1) / max_steps * 40)
        bar = "█" * progress + "░" * (40 - progress)
        sys.stdout.write(f"\r  [{bar}] {step + 1}/{max_steps}")
        sys.stdout.flush()

        time.sleep(2)

    print("\n\n===== SIMULATION COMPLETE =====")


def print_final_stats():
    print("\n===== FINAL STATS =====")
    stats = get("/analytics/dashboard")
    if stats:
        print(f"  Orders — delivered: {stats['orders']['delivered']}, "
              f"active: {stats['orders']['assigned'] + stats['orders']['in_transit']}")
        print(f"  Agents — online: {stats['agents']['online']}, busy: {stats['agents']['busy']}")

    gate_stats = get("/gates/stats")
    if gate_stats:
        print(f"  Gates — total: {gate_stats['total_gates']}, "
              f"verified: {gate_stats['verified_gates']}, "
              f"reports: {gate_stats['total_reports']}, "
              f"accuracy: {gate_stats['accuracy_rate']}%")


def main():
    print("=" * 50)
    print("  LastMile — Delivery Simulation")
    print("=" * 50)

    # Clear any routes from a previous run
    post("/routes/clear")

    # Step 1: Setup addresses and gates
    address_map, gate_map = setup_addresses_and_gates()

    # Step 2: Create agents
    agent_ids = setup_agents()
    if not agent_ids:
        print("Failed to create agents. Is the server running?")
        return

    # Step 3: Create orders
    order_ids, order_address_names = create_orders(address_map, num_orders=12)
    if not order_ids:
        print("Failed to create orders.")
        return

    time.sleep(1)

    # Step 4: Run VRP
    assignments, order_eta = run_vrp()

    # Step 5: Simulate movement with pickups, deliveries, and gate reports
    try:
        simulate_movement(assignments, order_address_names, address_map, gate_map, order_eta)    
    except KeyboardInterrupt:
        print("\n\n  Simulation stopped by user")

    # Step 6: Show final stats
    print_final_stats()

    # Step 7: Optional dropout
    print("\nSimulate agent dropout? (y/n): ", end="")
    try:
        choice = input().strip().lower()
        if choice == "y":
            if not agent_ids:
                print("  No agents available to drop")
            else:
                # Pick an agent that currently has active assignments, if possible
                dropout = random.choice(agent_ids)
                agents_data = get(f"/agents/{dropout}")

                if agents_data and "agent" in agents_data:
                    name = agents_data["agent"]["name"]
                else:
                    name = "Unknown"

                print(f"\n  AGENT DROPOUT: {name}")
                result = patch(f"/agents/{dropout}/status", {"status": "offline"})

                if result and "reassignment" in result:
                    r = result["reassignment"]
                    print(f"  {r.get('message', 'Done')}")
                else:
                    print("  No active orders to reassign (all already delivered)")
    except KeyboardInterrupt:
        pass

    print("\nDone. Dashboard at http://127.0.0.1:5000/dashboard")


if __name__ == "__main__":
    main()