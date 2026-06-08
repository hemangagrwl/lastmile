from flask import Flask, request, jsonify
from app.extensions import db, migrate
from app.config import config
import os

def create_app():
    root_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    app = Flask(__name__, static_folder=os.path.join(root_path, "static"))

    env = os.environ.get("FLASK_ENV", "default")
    app.config.from_object(config[env])

    db.init_app(app)
    migrate.init_app(app, db)

    # ===== API KEY AUTH =====
    # Paths that don't require an API key (browser-accessible demo routes)
    EXEMPT_PREFIXES = (
        "/health",
        "/dashboard",
        "/static",
        "/api/v1/stream",          # SSE — browser EventSource can't send headers
        "/api/v1/analytics",       # dashboard reads these in browser
        "/api/v1/routes",          # dashboard route fetch
        "/api/v1/broadcast",       # simulation route broadcast
    )

    @app.before_request
    def require_api_key():
        path = request.path

        # Always-open paths (browser/demo routes)
        if any(path.startswith(p) for p in EXEMPT_PREFIXES):
            return None

        # Only guard the API
        if not path.startswith("/api/"):
            return None

        # Allow the dashboard to READ orders, agents, gates without a key (GET only).
        # Writes (POST/PATCH/DELETE) still require the key.
        READABLE_PREFIXES = ("/api/v1/orders", "/api/v1/agents", "/api/v1/gates")
        if request.method == "GET" and any(path.startswith(p) for p in READABLE_PREFIXES):
            return None

        # Everything else needs the key
        provided_key = request.headers.get("X-API-Key")
        expected_key = app.config.get("API_KEY")

        if not provided_key or provided_key != expected_key:
            return jsonify({"error": "Unauthorized — valid X-API-Key header required"}), 401

        return None

    # Register blueprints
    from app.routes.orders import orders_bp
    from app.routes.agents import agents_bp
    from app.routes.gates import gates_bp
    from app.routes.assignments import assignments_bp
    from app.routes.analytics import analytics_bp
    from app.routes.addresses import addresses_bp
    app.register_blueprint(orders_bp, url_prefix="/api/v1")
    app.register_blueprint(agents_bp, url_prefix="/api/v1")
    app.register_blueprint(gates_bp, url_prefix="/api/v1")
    app.register_blueprint(assignments_bp, url_prefix="/api/v1")
    app.register_blueprint(analytics_bp, url_prefix="/api/v1")
    app.register_blueprint(addresses_bp, url_prefix="/api/v1")

    @app.route("/health")
    def health():
        return {"status": "ok", "app": "LastMile"}
    @app.route("/")
    def landing():
        return app.send_static_file("dashboard/landing.html")
    @app.route("/dashboard")
    def dashboard():
        return app.send_static_file("dashboard/index.html")

    return app