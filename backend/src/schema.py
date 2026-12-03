from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class NonWorkingSensorSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sensor_name: str
    sensor_data_id: int


class SensorDataSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    Air_humidity_: Optional[float] = None
    Air_temperature_C: Optional[float] = None
    Pressure_KPa: Optional[float] = None
    Soil_Humidity: Optional[float] = None
    Soil_Moisture: Optional[float] = None
    Temperature: Optional[float] = None
    Time: Optional[float] = None
    Wind_speed_Kmh: Optional[float] = None
    number_of_working_sensors: Optional[float] = None
    prediction: Optional[int] = None
    rainfall: Optional[float] = None
    received_at: Optional[datetime] = None
    timestamp: Optional[datetime] = None
    non_working_sensors: List[NonWorkingSensorSchema] = Field(default_factory=list)


class FeatureData(BaseModel):
    Temperature: float
    Soil_Humidity: float
    Time: float
    Soil_Moisture: float
    rainfall: float
    Air_temperature_C: float
    Wind_speed_Kmh: float
    Air_humidity_: float
    Pressure_KPa: float


class InputData(BaseModel):
    features: FeatureData


class PredictionResult(BaseModel):
    prediction: int
    confidence: Optional[float] = None
    recommendation: str


class SensorDataRequest(FeatureData):
    Non_working_sensors: Optional[List[str]] = Field(default_factory=list)
    number_of_working_sensors: Optional[float] = None
    received_at: Optional[datetime] = None
    timestamp: Optional[datetime] = None


class SensorStatsResponse(BaseModel):
    total_readings: int
    irrigation_needed_count: int
    irrigation_rate_percent: float
    avg_soil_moisture: Optional[float] = None
    avg_soil_humidity: Optional[float] = None
    avg_air_temperature: Optional[float] = None
    avg_rainfall: Optional[float] = None
    non_working_sensor_events: int
    latest_prediction: Optional[int] = None


class Token(BaseModel):
    access_token: str
    token_type: str


class UserCreate(BaseModel):
    username: str = Field(min_length=2, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    email: EmailStr
    first_name: str = Field(min_length=1, max_length=64)
    last_name: Optional[str] = Field(default=None, max_length=64)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    first_name: str
    last_name: Optional[str] = None
    is_active: bool
    is_superuser: bool


class UserLogin(BaseModel):
    email: EmailStr
    password: str
