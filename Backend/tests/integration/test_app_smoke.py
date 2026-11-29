"""
maḥṣūl — Flask app smoke & security tests (no external DB/Firebase required for health & 401 checks)
"""
import pytest
from app import create_app


@pytest.fixture
def client():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.test_client() as c:
        yield c


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "mahsul-backend"


def test_protected_routes_require_firebase_token(client):
    for method, path in [
        ("GET", "/api/v1/me"),
        ("GET", "/api/v1/farms"),
        ("POST", "/api/v1/observations"),
        ("POST", "/api/v1/analytics/run"),
    ]:
        resp = client.open(path, method=method)
        assert resp.status_code == 401, f"{method} {path} should return 401 without token"
