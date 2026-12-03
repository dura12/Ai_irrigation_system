from fastapi import APIRouter, Request

from src.database import check_db_health
from src.routes.auth import auth_router
from src.routes.system_routes import system_router

api_route = APIRouter(prefix="/api")

api_route.include_router(system_router)
api_route.include_router(auth_router, prefix="/auth", tags=["Authentication"])


@api_route.get("/health", tags=["Health"])
async def health_check(request: Request):
    """Report service, ML model, and database readiness."""
    db_ok = await check_db_health()
    model_ok = getattr(request.app.state, "model", None) is not None
    return {
        "status": "ok" if (db_ok and model_ok) else "degraded",
        "database": "connected" if db_ok else "unavailable",
        "model_loaded": model_ok,
    }
