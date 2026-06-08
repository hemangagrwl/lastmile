import pytest
from app import create_app
from app.extensions import db as _db


@pytest.fixture
def app():
    """Create a fresh app with an in-memory SQLite database for each test."""
    import os
    os.environ["FLASK_ENV"] = "development"

    app = create_app()
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"
    app.config["TESTING"] = True
    app.config["API_KEY"] = "test-key"

    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture
def client(app):
    """A test client for making requests."""
    return app.test_client()


@pytest.fixture
def auth_headers():
    """Headers with the test API key."""
    return {"X-API-Key": "test-key"}