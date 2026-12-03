import asyncio
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db
from src.model_handler import FEATURE_ORDER, predict_irrigation
from src.models import NonWorkingSensor, SensorData, User
from src.routes.socketio.route import sio
from src.schema import (
    FeatureData,
    PredictionResult,
    SensorDataRequest,
    SensorDataSchema,
    SensorStatsResponse,
)
from src.services.sensor import (
    create_sensordata,
    get_last_sensordata as get_last_sensordata_from_db,
    get_non_working_sensors as get_non_working_sensors_from_db,
    get_sensor_stats as get_sensor_stats_from_db,
    get_sensordata as get_sensordata_from_db,
    get_sensordata_by_date as get_sensordata_by_date_from_db,
    get_sensordata_by_id as get_sensordata_by_id_from_db,
    purge_sensordata as purge_sensordata_from_db,
    purge_sensordata_by_date as purge_sensordata_by_date_from_db,
)
from src.services.user import get_admin_user, get_current_user

system_router = APIRouter(prefix="/system", tags=["System Operations"])

DEFAULT_TOTAL_SENSORS = 8


def _recommendation_label(prediction: int) -> str:
    return (
        "Irrigation Recommended — Soil moisture deficit detected"
        if prediction == 1
        else "Optimal Moisture — Hold irrigation to conserve water"
    )


@system_router.post("/predict", response_model=PredictionResult)
async def simulate_prediction(features: FeatureData, request: Request):
    """Run dry-run LightGBM inference without persisting a telemetry record."""
    model = getattr(request.app.state, "model", None)
    if not model:
        raise HTTPException(status_code=503, detail="Model not initialized")

    prediction, confidence = await asyncio.to_thread(
        predict_irrigation, model, features.model_dump()
    )
    return PredictionResult(
        prediction=prediction,
        confidence=confidence,
        recommendation=_recommendation_label(prediction),
    )


@system_router.post("/sensor_data")
async def receive_sensordata(
    req: SensorDataRequest, request: Request, db: AsyncSession = Depends(get_db)
):
    model = getattr(request.app.state, "model", None)
    if not model:
        raise HTTPException(status_code=503, detail="Model not initialized")

    sensor_data_dict = req.model_dump()
    features_payload = {name: sensor_data_dict[name] for name in FEATURE_ORDER}

    prediction, confidence = await asyncio.to_thread(
        predict_irrigation, model, features_payload
    )

    non_working_sensors_data = sensor_data_dict.pop("Non_working_sensors", None) or []
    if sensor_data_dict.get("number_of_working_sensors") is None:
        sensor_data_dict["number_of_working_sensors"] = float(
            max(0, DEFAULT_TOTAL_SENSORS - len(non_working_sensors_data))
        )

    db_item = SensorData(
        **sensor_data_dict,
        prediction=prediction,
        non_working_sensors=[
            NonWorkingSensor(sensor_name=item) for item in non_working_sensors_data
        ],
    )

    result = await create_sensordata(db, db_item)
    serialized = SensorDataSchema.model_validate(result).model_dump(mode="json")

    try:
        await sio.emit("sensor_data", serialized)
    except Exception as exc:
        print(f"Error emitting sensor data: {exc}")

    return {
        "results": serialized,
        "confidence": confidence,
        "recommendation": _recommendation_label(prediction),
    }


@system_router.get("/stats", response_model=SensorStatsResponse)
async def get_stats(
    db: AsyncSession = Depends(get_db),
    auth: User = Depends(get_current_user),
):
    """Return aggregated irrigation analytics for dashboard KPIs."""
    return await get_sensor_stats_from_db(db)


@system_router.get("/get_sensordata")
async def get_sensordata(
    db: AsyncSession = Depends(get_db),
    auth: User = Depends(get_current_user),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    page: int = 1,
    page_size: int = 10,
):
    """Retrieve paginated sensor telemetry, optionally filtered by date range."""
    if page < 1 or page_size < 1 or page_size > 200:
        raise HTTPException(
            status_code=400,
            detail="page must be >= 1 and page_size must be between 1 and 200",
        )

    offset = (page - 1) * page_size

    if start_date and end_date:
        items, total = await get_sensordata_by_date_from_db(
            db, start_date, end_date, offset=offset, limit=page_size
        )
    elif start_date or end_date:
        raise HTTPException(
            status_code=400,
            detail="Both start_date and end_date must be provided together.",
        )
    else:
        items, total = await get_sensordata_from_db(db, offset=offset, limit=page_size)

    return {
        "results": [
            SensorDataSchema.model_validate(item).model_dump(mode="json")
            for item in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@system_router.get("/get_sensordata/last")
async def get_last_sensordata(
    db: AsyncSession = Depends(get_db), auth: User = Depends(get_current_user)
):
    result = await get_last_sensordata_from_db(db)
    if not result:
        raise HTTPException(status_code=404, detail="Sensor data not found")

    return {"results": SensorDataSchema.model_validate(result).model_dump(mode="json")}


@system_router.get("/get_sensordata/{id}")
async def get_sensordata_by_id(
    id: int, db: AsyncSession = Depends(get_db), auth: User = Depends(get_current_user)
):
    result = await get_sensordata_by_id_from_db(db, id)
    if not result:
        raise HTTPException(status_code=404, detail="Sensor data not found")

    return {"results": SensorDataSchema.model_validate(result).model_dump(mode="json")}


@system_router.delete("/sensordata/purge")
async def purge_sensordata(
    db: AsyncSession = Depends(get_db), admin_user: User = Depends(get_admin_user)
):
    return await purge_sensordata_from_db(db)


@system_router.get("/non_working_sensors")
async def get_non_working_sensors(
    db: AsyncSession = Depends(get_db), auth: User = Depends(get_current_user)
):
    result = await get_non_working_sensors_from_db(db)
    return {"results": result}


@system_router.delete("/sensordata/purge-by-date")
async def purge_sensordata_by_date(
    start_date: str,
    end_date: str,
    db: AsyncSession = Depends(get_db),
    admin_user: User = Depends(get_admin_user),
):
    """Purge sensor data between start_date and end_date (inclusive)."""
    try:
        start_dt = datetime.fromisoformat(start_date)
        end_dt = datetime.fromisoformat(end_date)
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid date format. Use ISO 8601 (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS).",
        ) from exc

    return await purge_sensordata_by_date_from_db(db, start_dt, end_dt)
