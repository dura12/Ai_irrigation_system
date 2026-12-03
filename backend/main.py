from contextlib import asynccontextmanager
from pathlib import Path
import sys

# Ensure `src` imports resolve regardless of working directory
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import socketio

from src import config
from src.database import init_db
from src.model_handler import load_model
from src.routes.api_route import api_route
from src.routes.socketio.route import sio


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    app.state.model = load_model()
    yield
    app.state.model = None


sio_app = socketio.ASGIApp(sio)

app = FastAPI(
    title="Smart AI Irrigation System API",
    description="Real-time IoT sensor telemetry, LightGBM irrigation inference, and fleet health monitoring.",
    version="2.0.0",
    lifespan=lifespan,
)

app.mount("/socket.io", sio_app)

allow_credentials = config.CORS_ORIGINS != ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=allow_credentials,
)

app.include_router(api_route)

# Serve frontend dashboard if present (supports both repo layout and Docker layout)
_frontend_candidates = [
    BACKEND_DIR.parent / "frontend",
    BACKEND_DIR / "frontend",
]
FRONTEND_DIR = next((p for p in _frontend_candidates if (p / "index.html").exists()), None)

if FRONTEND_DIR is not None:
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend-assets")

    @app.get("/", include_in_schema=False)
    async def serve_dashboard():
        return FileResponse(str(FRONTEND_DIR / "index.html"))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=config.HOST, port=config.PORT)
