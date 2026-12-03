import asyncio
import os
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Point tests at an isolated SQLite DB before importing app
TEST_DB = Path(__file__).resolve().parent / "test_irrigation.db"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{TEST_DB.as_posix()}"
os.environ["AUTO_CREATE_TABLES"] = "true"
os.environ["SECRET_KEY"] = "test-secret-key"

from main import app  # noqa: E402
from src.database import AsyncSessionLocal  # noqa: E402
from src.models import User  # noqa: E402
from src.routes.socketio.route import connect as sio_connect, disconnect as sio_disconnect  # noqa: E402
from src.services.auth import create_access_token, hash_password  # noqa: E402


@pytest.fixture(scope="module")
def client():
    if TEST_DB.exists():
        TEST_DB.unlink()
    with TestClient(app) as test_client:
        yield test_client
    if TEST_DB.exists():
        TEST_DB.unlink()


SAMPLE_FEATURES = {
    "Temperature": 32.5,
    "Soil_Humidity": 38.0,
    "Time": 14.0,
    "Soil_Moisture": 24.0,
    "rainfall": 0.0,
    "Air_temperature_C": 33.0,
    "Wind_speed_Kmh": 12.0,
    "Air_humidity_": 40.0,
    "Pressure_KPa": 101.2,
}


def test_health_and_frontend_assets(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["model_loaded"] is True

    home = client.get("/")
    assert home.status_code == 200
    assert "AquaMind AI" in home.text

    css = client.get("/assets/css/styles.css")
    assert css.status_code == 200
    js = client.get("/assets/js/app.js")
    assert js.status_code == 200


def test_dry_run_predict(client: TestClient):
    resp = client.post("/api/system/predict", json=SAMPLE_FEATURES)
    assert resp.status_code == 200
    body = resp.json()
    assert body["prediction"] in (0, 1)
    assert body["confidence"] is not None
    assert "recommendation" in body


def test_auth_and_sensor_lifecycle(client: TestClient):
    reg = client.post(
        "/api/auth/register",
        json={
            "username": "agronomist",
            "email": "agronomist@example.com",
            "password": "password123",
            "first_name": "Dureti",
            "last_name": "Ms",
        },
    )
    assert reg.status_code == 201, reg.text

    login = client.post(
        "/api/auth/login",
        json={"email": "agronomist@example.com", "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["username"] == "agronomist"

    # Ingest sensor data with null Non_working_sensors and with faults
    ingest1 = client.post(
        "/api/system/sensor_data",
        json={**SAMPLE_FEATURES, "Non_working_sensors": None},
    )
    assert ingest1.status_code == 200, ingest1.text
    rec1 = ingest1.json()["results"]
    assert rec1["prediction"] in (0, 1)
    assert rec1["number_of_working_sensors"] == 8.0

    ingest2 = client.post(
        "/api/system/sensor_data",
        json={
            **SAMPLE_FEATURES,
            "Non_working_sensors": ["SM-01", "RAIN-01"],
            "received_at": "2026-06-15T12:00:00+00:00",
        },
    )
    assert ingest2.status_code == 200
    rec2 = ingest2.json()["results"]
    assert rec2["number_of_working_sensors"] == 6.0
    assert len(rec2["non_working_sensors"]) == 2

    # Paginated history & stats & date filtering
    history = client.get("/api/system/get_sensordata?page=1&page_size=5", headers=headers)
    assert history.status_code == 200
    assert history.json()["total"] == 2
    assert len(history.json()["results"]) == 2

    filtered = client.get(
        "/api/system/get_sensordata?start_date=2026-06-01T00:00:00&end_date=2026-06-30T23:59:59",
        headers=headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    stats = client.get("/api/system/stats", headers=headers)
    assert stats.status_code == 200
    assert stats.json()["total_readings"] == 2
    assert stats.json()["non_working_sensor_events"] == 2

    last = client.get("/api/system/get_sensordata/last", headers=headers)
    assert last.status_code == 200
    assert last.json()["results"]["id"] == rec2["id"]

    # Non-superuser cannot purge
    purge_denied = client.delete("/api/system/sensordata/purge", headers=headers)
    assert purge_denied.status_code == 403


def test_admin_purge_and_validation(client: TestClient):
    async def _seed_admin():
        async with AsyncSessionLocal() as db:
            admin = User(
                first_name="Admin",
                last_name="User",
                username="adminuser",
                email="admin@example.com",
                hashed_password=hash_password("adminpass123"),
                is_active=True,
                is_superuser=True,
            )
            db.add(admin)
            await db.commit()

    asyncio.run(_seed_admin())
    admin_token = create_access_token({"sub": "adminuser"})
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    bad_date = client.delete(
        "/api/system/sensordata/purge-by-date?start_date=bad-date&end_date=2026-06-30",
        headers=admin_headers,
    )
    assert bad_date.status_code == 400
    assert "Invalid date format" in bad_date.json()["detail"]

    ok_purge_range = client.delete(
        "/api/system/sensordata/purge-by-date?start_date=2026-06-01&end_date=2026-06-30",
        headers=admin_headers,
    )
    assert ok_purge_range.status_code == 200
    assert ok_purge_range.json()["message"] == "Sensor data purged successfully"

    ok_purge_all = client.delete("/api/system/sensordata/purge", headers=admin_headers)
    assert ok_purge_all.status_code == 200


def test_socketio_auth_and_disconnect_safety():
    async def _check():
        # Missing token & invalid token return False instead of raising
        assert await sio_connect("sid-1", {}, None) is False
        assert await sio_connect("sid-2", {"QUERY_STRING": "token=invalid.jwt.token"}, None) is False
        # Disconnect without prior session does not raise KeyError
        await sio_disconnect("sid-missing")

    asyncio.run(_check())
