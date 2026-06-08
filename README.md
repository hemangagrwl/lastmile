# LastMile

**A last-mile delivery optimisation engine — VRP routing, machine-learned ETAs, and a self-verifying gate-location system.**

<p align="left">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white">
  <img alt="Flask" src="https://img.shields.io/badge/Flask-3.0-000000?logo=flask&logoColor=white">
  <img alt="XGBoost" src="https://img.shields.io/badge/XGBoost-ML-EB5E28">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-containerised-2496ED?logo=docker&logoColor=white">
  <img alt="Tests" src="https://img.shields.io/badge/tests-20%20passing-3fb950">
</p>

---

## The problem

In gated communities and large residential complexes, mapping apps drop the location pin at the **resident entrance** — but deliveries have to use a **service gate** that can be 200 metres away, around the block, and sometimes closed after 8pm.

The rider arrives at a locked or wrong gate, calls the customer, circles the complex, and loses four to six minutes per order. Across a city, across thousands of riders, that is one of the most expensive and least-tracked inefficiencies in last-mile logistics.

**LastMile treats the correct gate as data worth learning — and verifying.** It combines three engines into one delivery pipeline:

1. **VRP routing** — assigns orders to riders to minimise total distance, not just per-order distance.
2. **LastGate** — a confidence-scored registry of service gates that improves with every delivery.
3. **ML ETA** — an XGBoost model that predicts delivery time far more accurately than distance ÷ speed.

---

## Demo
<img width="1896" height="907" alt="image" src="https://github.com/user-attachments/assets/63fd6ed2-1829-4880-804d-e40211968dea" />

> _[Screenshot: landing page]_
<img width="1919" height="926" alt="Screenshot 2026-06-08 143201" src="https://github.com/user-attachments/assets/e075630a-769f-48a6-a455-002407c10671" />

> _[Screenshot: live dashboard — dark theme, agents mid-delivery]_
<img width="1755" height="992" alt="image" src="https://github.com/user-attachments/assets/4bccb48c-6697-4ac9-8e82-b596a61eb7c9" />

> _[Screenshot: Impact Metrics panel showing ETA accuracy, gate verification tiers, routing efficiency]_

---

## What it does

| Engine | What it solves | Result |
|---|---|---|
| **VRP Solver** | Global-greedy assignment + 2-opt local search under capacity & priority constraints | ~13% distance reduction per run |
| **LastGate** | Crowd-verified gate registry with asymmetric trust scoring (+5 correct / −15 wrong) | Gates self-verify with consistent evidence |
| **ML ETA** | XGBoost on distance, time-of-day, load, agent speed, gate status | ~71% lower error vs. naive distance ÷ speed |

All three surface live on a real-time dashboard with smooth agent animation, Google-Maps-style route progress, and an **Impact Metrics** panel that proves each engine's value as deliveries complete.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  CLIENT      Live Leaflet dashboard · REST clients · sim     │
├─────────────────────────────────────────────────────────────┤
│  API         Flask REST /api/v1 · API-key auth (method-      │
│              scoped) · Server-Sent Events stream             │
├─────────────────────────────────────────────────────────────┤
│  ENGINES     VRP solver · LastGate scoring · XGBoost ETA ·   │
│              event-driven re-assigner (agent dropout)        │
├─────────────────────────────────────────────────────────────┤
│  DATA        SQLAlchemy ORM (SQLite/Postgres) · model store  │
│              · in-memory SSE event bus                        │
├─────────────────────────────────────────────────────────────┤
│  EXTERNAL    Provider-agnostic routing —                     │
│              OSRM · Google Distance Matrix · Haversine        │
└─────────────────────────────────────────────────────────────┘
```

**Stack:** Python · Flask · SQLAlchemy · XGBoost · scikit-learn · Server-Sent Events · Leaflet · Docker · Gunicorn · pytest

---

## Quick start

### Local (development)

```bash
# 1. Clone and enter
git clone https://github.com/hemangagrwl/lastmile.git
cd lastmile

# 2. Virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 3. Install
pip install -r requirements.txt

# 4. Environment — copy the example and adjust if needed
copy .env.example .env       # Windows
# cp .env.example .env        # macOS/Linux

# 5. Train the ETA model (creates ml/eta_model.pkl)
python ml/train_eta.py

# 6. Set up the database
flask db upgrade

# 7. Run
python run.py
```

Open **http://127.0.0.1:5000** for the overview, **/dashboard** for the live map.

### Run the live simulation

In a second terminal (with the server running):

```bash
python simulation/simulate.py
```

Watch the dashboard as agents pick up, deliver, submit gate reports, and the Impact Metrics update live.

**Demo agent dropout** — while the simulation is mid-run, in a third terminal:

```bash
python simulation/demo_dropout.py
```

An agent goes offline and its orders are reassigned to others in real time.

### Docker

```bash
docker compose up --build
docker compose exec web flask db upgrade   # first run only
```

App is served by Gunicorn on http://127.0.0.1:5000.

---

## Engineering decisions

A few choices worth calling out:

**Global-greedy VRP, not per-order nearest.** Assigning each order to its nearest agent independently produces bad global solutions — a distant agent grabs an order a nearby agent should take. The solver instead picks the minimum-cost (agent, order) pairing across all combinations at each step, then runs 2-opt local search to refine. 2-opt is guaranteed never to worsen a solution (verified by test).

**Asymmetric gate trust.** A correct gate report adds +5 confidence; a wrong one subtracts −15. Bad gate data costs riders far more than good data saves them, so trust is hard to build and easy to lose. A gate only crosses the "verified" threshold (70) after consistent correct reports.

**XGBoost over a naive baseline.** Distance ÷ speed ignores traffic, rush hours, load, and gate-entry time. The model trained on realistic synthetic data cut mean absolute error from ~336s (naive) to ~97s — and `is_gated` matters *more* on short trips, where the gate delay is a larger fraction of total time.

**Provider-agnostic routing.** The routing layer exposes two functions (`get_route`, `get_distance_matrix`) behind which OSRM, Google Distance Matrix, or a Haversine fallback can be swapped with a single environment variable. OSRM is the zero-cost default; flipping `ROUTING_PROVIDER=google` switches the whole system to Google Maps without touching any other code.

**Method-scoped API auth.** A `before_request` hook protects the API by key. Read endpoints used by the public dashboard are open for GET; all state-changing operations (creating orders, registering agents, submitting gate reports, running the solver) require the key.

**SSE over WebSockets.** Updates are one-way (server → client), so Server-Sent Events are simpler than WebSockets. In Docker this required Gunicorn's threaded (`gthread`) worker — sync workers time out on long-lived SSE connections. A single worker keeps the in-memory event bus shared; the documented production upgrade path is Redis Pub/Sub for horizontal scaling.

---

## Testing

```bash
pytest -v
```

20 tests across three layers:
- **VRP** — assignment correctness, capacity limits, offline-agent handling, and that 2-opt never increases distance.
- **Gates** — confidence scoring math, the +5/−15 asymmetry, 0–100 clamping, input validation.
- **API** — auth enforcement, order state-machine transitions, validation, error codes.

Tests run against an in-memory SQLite database for isolation and speed.

---

## Project structure

```
LastMile/
├── app/
│   ├── __init__.py          # app factory + auth hook
│   ├── models/              # Agent, Order, Address, Assignment, Gate, GateReport
│   ├── routes/              # orders, agents, gates, assignments, analytics, addresses
│   └── engines/             # VRP solver, ETA model, gate engine, re-assigner, routing
├── ml/
│   └── train_eta.py         # XGBoost training pipeline
├── static/dashboard/        # landing page + live dashboard (HTML/CSS/JS)
├── simulation/              # traffic simulation + dropout demo
├── tests/                   # pytest suite
├── Dockerfile · docker-compose.yml
└── run.py · wsgi.py · requirements.txt
```

---

## Roadmap

- Postgres + Render deployment for a public live demo
- Nominatim geocoding so addresses resolve from text, not coordinates
- Redis Pub/Sub event bus for multi-worker horizontal scaling
- Historical analytics: gate-verification trends and ETA drift over time

---

## Connect
[GitHub](https://github.com/hemangagrwl) · [LinkedIn](https://www.linkedin.com/in/hemang-agarwal-024b912aa/)
