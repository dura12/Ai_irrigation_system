from pathlib import Path
import pickle
from typing import Any

import numpy as np
from sklearn.base import BaseEstimator

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "model" / "lgbm_model.pkl"

# Exact training feature order from lgbm_model.pkl (`model.feature_name_`)
FEATURE_ORDER = (
    "Soil_Moisture",
    "Temperature",
    "Soil_Humidity",
    "Time",
    "Air_temperature_C",
    "Wind_speed_Kmh",
    "Air_humidity_",
    "Pressure_KPa",
    "rainfall",
)


def load_model() -> BaseEstimator:
    """Load the pre-trained LightGBM irrigation classifier from disk."""
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model file not found at {MODEL_PATH}")
    try:
        with MODEL_PATH.open("rb") as f:
            return pickle.load(f)
    except Exception as exc:
        raise RuntimeError(f"Failed to load model: {exc}") from exc


def predict_irrigation(model: Any, features: dict[str, float]) -> tuple[int, float | None]:
    """Run synchronous ML inference using the model's exact training feature order."""
    order = getattr(model, "feature_name_", None) or FEATURE_ORDER
    vector = np.array([[float(features[name]) for name in order]], dtype=float)
    raw_pred = model.predict(vector)[0]
    prediction = int(round(float(raw_pred)))

    confidence: float | None = None
    if hasattr(model, "predict_proba"):
        try:
            probs = model.predict_proba(vector)[0]
            confidence = round(float(np.max(probs)), 4)
        except Exception:
            confidence = None

    return prediction, confidence
