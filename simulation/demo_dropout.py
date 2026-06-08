"""
Standalone agent-dropout demo.

Run this WHILE the main simulation is running (orders in transit)
to demonstrate live reassignment when an agent goes offline.

Usage:  python simulation/demo_dropout.py
"""

import requests

BASE_URL = "http://127.0.0.1:5000/api/v1"
API_KEY = "lastmile-dev-key-2024"
HEADERS = {"X-API-Key": API_KEY}


def get(endpoint):
    try:
        res = requests.get(f"{BASE_URL}{endpoint}", headers=HEADERS, timeout=10)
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


def find_agent_with_active_orders():
    """Find an agent who currently has active (undelivered) assignments."""
    assignments = get("/assignments?status=active")
    if not assignments or not assignments.get("assignments"):
        return None, 0

    # Count active assignments per agent
    agent_counts = {}
    for a in assignments["assignments"]:
        aid = a["agent_id"]
        agent_counts[aid] = agent_counts.get(aid, 0) + 1

    # Pick the agent with the most active orders (most dramatic reassignment)
    best_agent = max(agent_counts, key=agent_counts.get)
    return best_agent, agent_counts[best_agent]


def main():
    print("=" * 50)
    print("  LastMile — Agent Dropout Demo")
    print("=" * 50)

    agent_id, count = find_agent_with_active_orders()

    if not agent_id:
        print("\n  No agents currently have active orders.")
        print("  Run this WHILE the main simulation is in progress")
        print("  (when orders are picked_up or in_transit).")
        return

    # Get agent name
    agent_data = get(f"/agents/{agent_id}")
    name = agent_data["agent"]["name"] if agent_data and "agent" in agent_data else "Unknown"

    print(f"\n  Selected agent: {name}")
    print(f"  Active orders being carried: {count}")
    print(f"\n  Taking {name} offline...\n")

    # Trigger dropout — this fires the reassigner automatically
    result = patch(f"/agents/{agent_id}/status", {"status": "offline"})

    if result and "reassignment" in result:
        r = result["reassignment"]

        if "reassigned" in r:
            print(f"  ✅ {r['message']}")
            print(f"\n  Orders reassigned to other agents:")
            for assignment in r["reassigned"]:
                eta_min = round(assignment["eta_seconds"] / 60, 1) if assignment["eta_seconds"] else "?"
                print(f"    → Order {assignment['order_id'][:8]}... "
                      f"now with Agent {assignment['agent_id'][:8]}... "
                      f"({assignment['distance_km']}km, ETA {eta_min}min)")

            stats = r.get("solver_stats", {})
            print(f"\n  Re-optimisation: {stats.get('assigned_orders', 0)} orders reassigned, "
                  f"{stats.get('unassigned_orders', 0)} stranded")
        else:
            print(f"  {r.get('message', 'No reassignment occurred')}")
    else:
        print("  Agent went offline but had no active orders to reassign.")

    print(f"\n  Watch the dashboard — orphaned orders just jumped to new agents.")
    print("  Done.")


if __name__ == "__main__":
    main()