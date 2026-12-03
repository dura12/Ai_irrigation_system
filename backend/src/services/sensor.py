from datetime import datetime
from typing import Tuple

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models import NonWorkingSensor, SensorData


async def get_sensordata(
    db: AsyncSession, offset: int = 0, limit: int = 10
) -> Tuple[list[SensorData], int]:
    total_result = await db.execute(select(func.count(SensorData.id)))
    total = int(total_result.scalar() or 0)

    result = await db.execute(
        select(SensorData)
        .options(selectinload(SensorData.non_working_sensors))
        .order_by(SensorData.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(result.scalars().all()), total


async def get_sensordata_by_date(
    db: AsyncSession,
    start_date: datetime,
    end_date: datetime,
    offset: int = 0,
    limit: int = 10,
) -> Tuple[list[SensorData], int]:
    date_filter = SensorData.received_at.between(start_date, end_date)
    total_result = await db.execute(
        select(func.count(SensorData.id)).where(date_filter)
    )
    total = int(total_result.scalar() or 0)

    result = await db.execute(
        select(SensorData)
        .options(selectinload(SensorData.non_working_sensors))
        .where(date_filter)
        .order_by(SensorData.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(result.scalars().all()), total


async def get_last_sensordata(db: AsyncSession) -> SensorData | None:
    result = await db.execute(
        select(SensorData)
        .options(selectinload(SensorData.non_working_sensors))
        .order_by(SensorData.id.desc())
        .limit(1)
    )
    return result.scalars().first()


async def get_sensordata_by_id(db: AsyncSession, id: int) -> SensorData | None:
    result = await db.execute(
        select(SensorData)
        .options(selectinload(SensorData.non_working_sensors))
        .where(SensorData.id == id)
    )
    return result.scalars().first()


async def purge_sensordata(db: AsyncSession) -> dict[str, str]:
    await db.execute(delete(NonWorkingSensor))
    await db.execute(delete(SensorData))
    await db.commit()
    return {"message": "Sensor data purged successfully"}


async def get_non_working_sensors(db: AsyncSession) -> list[NonWorkingSensor]:
    result = await db.execute(
        select(NonWorkingSensor).order_by(NonWorkingSensor.id.desc()).limit(200)
    )
    return list(result.scalars().all())


async def purge_sensordata_by_date(
    db: AsyncSession, start_date: datetime, end_date: datetime
) -> dict[str, str]:
    matching_ids = select(SensorData.id).where(
        SensorData.received_at.between(start_date, end_date)
    )
    await db.execute(
        delete(NonWorkingSensor).where(
            NonWorkingSensor.sensor_data_id.in_(matching_ids)
        )
    )
    await db.execute(
        delete(SensorData).where(SensorData.received_at.between(start_date, end_date))
    )
    await db.commit()
    return {"message": "Sensor data purged successfully"}


async def create_sensordata(db: AsyncSession, sensor_data: SensorData) -> SensorData:
    db.add(sensor_data)
    await db.commit()
    await db.refresh(sensor_data)
    return await get_sensordata_by_id(db, sensor_data.id) or sensor_data


async def get_sensor_stats(db: AsyncSession) -> dict:
    agg_stmt = select(
        func.count(SensorData.id),
        func.avg(SensorData.Soil_Moisture),
        func.avg(SensorData.Soil_Humidity),
        func.avg(SensorData.Air_temperature_C),
        func.avg(SensorData.rainfall),
    )
    agg_row = (await db.execute(agg_stmt)).one()
    total_readings = int(agg_row[0] or 0)

    irr_count_res = await db.execute(
        select(func.count(SensorData.id)).where(SensorData.prediction == 1)
    )
    irrigation_needed_count = int(irr_count_res.scalar() or 0)

    fault_res = await db.execute(select(func.count(NonWorkingSensor.id)))
    non_working_sensor_events = int(fault_res.scalar() or 0)

    latest = await get_last_sensordata(db)
    rate = (
        round((irrigation_needed_count / total_readings) * 100, 1)
        if total_readings > 0
        else 0.0
    )

    def _r(val):
        return round(float(val), 2) if val is not None else None

    return {
        "total_readings": total_readings,
        "irrigation_needed_count": irrigation_needed_count,
        "irrigation_rate_percent": rate,
        "avg_soil_moisture": _r(agg_row[1]),
        "avg_soil_humidity": _r(agg_row[2]),
        "avg_air_temperature": _r(agg_row[3]),
        "avg_rainfall": _r(agg_row[4]),
        "non_working_sensor_events": non_working_sensor_events,
        "latest_prediction": latest.prediction if latest else None,
    }
