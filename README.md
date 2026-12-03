# AquaMind AI — Smart AI Irrigation System

An end-to-end Precision AgriTech platform combining a **FastAPI** async backend, **LightGBM** irrigation prediction engine, **Socket.IO** real-time telemetry streaming, **SQLAlchemy + Alembic** persistence (SQLite for zero-config local dev, PostgreSQL for production), and an interactive **AquaMind AI** web control center.

---

## Architecture

```text
Ai_irrigation_system/
├── backend/
│   ├── alembic/                # Database migration scripts
│   ├── model/lgbm_model.pkl    # Pre-trained LightGBM binary classifier
│   ├── src/
│   │   ├── config.py           # Environment & database configuration
│   │   ├── database.py         # Async SQLAlchemy engine & health checks
│   │   ├── model_handler.py    # Thread-safe ML loader & ordered inference
│   │   ├── models.py           # SensorData, NonWorkingSensor, User ORM models
│   │   ├── schema.py           # Pydantic v2 request/response schemas
│   │   ├── routes/             # REST endpoints (/api/*) & Socket.IO server
│   │   └── services/           # Async DB & JWT authentication services
│   ├── tests/                  # Automated pytest API & ML integration tests
│   ├── main.py                 # FastAPI + Socket.IO + static frontend entrypoint
│   ├── Dockerfile              # Production container image
│   └── requirements.txt
├── frontend/
│   ├── index.html              # AquaMind AI Control Center dashboard
│   ├── css/styles.css          # Dark/Light responsive Precision AgriTech theme
│   └── js/                     # Modular API client, SVG telemetry charts & Socket.IO UI
├── scripts/
│   └── backdate_commits.py     # Safe, repeatable backdated-commit helper for dedicated repos
└── docker-compose.yml          # PostgreSQL 16 + FastAPI production stack
```

---

## Key Features

- **Real-Time AI Irrigation Inference**: Uses a pre-trained LightGBM model (`Soil_Moisture`, `Temperature`, `Soil_Humidity`, `Time`, `Air_temperature_C`, `Wind_speed_Kmh`, `Air_humidity_`, `Pressure_KPa`, `rainfall`) with calibrated confidence scores and exact feature ordering.
- **Interactive Web Dashboard (`frontend/`)**:
  - Live AI Irrigation Advisory card (`Irrigate Now` vs `Optimal Moisture`) with confidence % and active sensor count.
  - Real-time Socket.IO stream updates when authenticated.
  - Interactive LightGBM simulator with presets (`Arid Midday`, `Optimal Morning`, `Heavy Rain`, `Sensor Fault`) for both dry-run prediction (`POST /api/system/predict`) and database ingestion (`POST /api/system/sensor_data`).
  - Zero-dependency SVG multi-series telemetry chart, date-range filtering, paginated history table, CSV export, and hardware fault log.
  - Dark & Light theme toggle.
- **Production-Ready Backend (`backend/`)**:
  - Async SQLAlchemy 2.0 (`aiosqlite` locally, `asyncpg` + Alembic migrations for PostgreSQL).
  - JWT Bearer authentication (`/api/auth/register`, `/api/auth/login`, `/api/auth/me`) and role-gated admin purge endpoints.
  - Readiness endpoint (`GET /api/health`) and fleet analytics (`GET /api/system/stats`).

---

## Quick Start (Local Development)

### 1. Set Up Python Environment

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

*(Optional)* Copy the example environment file to customize settings (by default, SQLite `irrigation.db` is used automatically with zero database setup):

```bash
cp .env.example .env
```

### 2. Run the Server

```bash
python main.py
```

Open:
- **AquaMind Dashboard**: [http://localhost:8000](http://localhost:8000)
- **Interactive API Docs (Swagger)**: [http://localhost:8000/docs](http://localhost:8000/docs)
- **Health Check**: [http://localhost:8000/api/health](http://localhost:8000/api/health)

### 3. Run Tests

```bash
cd backend
pytest -v
```

---

## Running with Docker Compose (PostgreSQL + App)

From the repository root:

```bash
docker compose up --build
```

This starts PostgreSQL 16, runs `alembic upgrade head` automatically at container startup, and serves the API + dashboard on `http://localhost:8000`.

---

## API Endpoints Overview

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/health` | Public | Service, database, and ML model readiness |
| `POST` | `/api/auth/register` | Public | Register a new user account |
| `POST` | `/api/auth/login` | Public | Obtain a JWT bearer access token |
| `GET` | `/api/auth/me` | Bearer | Current authenticated user profile |
| `POST` | `/api/system/predict` | Public | Dry-run LightGBM prediction (no DB write) |
| `POST` | `/api/system/sensor_data` | Public | Ingest telemetry, run ML prediction, persist & emit Socket.IO event |
| `GET` | `/api/system/stats` | Bearer | Aggregated irrigation KPIs and averages |
| `GET` | `/api/system/get_sensordata` | Bearer | Paginated sensor readings (optional `start_date`, `end_date`) |
| `GET` | `/api/system/get_sensordata/last` | Bearer | Most recent telemetry reading |
| `GET` | `/api/system/get_sensordata/{id}` | Bearer | Specific telemetry reading by ID |
| `GET` | `/api/system/non_working_sensors` | Bearer | Hardware fault events |
| `DELETE` | `/api/system/sensordata/purge` | Admin | Purge all sensor telemetry |
| `DELETE` | `/api/system/sensordata/purge-by-date` | Admin | Purge telemetry in an ISO-8601 date range |

---

## Deployment

See [backend/DEPLOY_TO_VPS.MD](backend/DEPLOY_TO_VPS.MD) for Nginx, Certbot HTTPS, Systemd, and VPS setup instructions.

## License

MIT License
