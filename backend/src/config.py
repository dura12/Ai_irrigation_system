import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-secret-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", str(60 * 24 * 30)))

DEFAULT_SQLITE_URL = f"sqlite+aiosqlite:///{(BASE_DIR / 'irrigation.db').as_posix()}"
DATABASE_URL = os.getenv("DATABASE_URL") or DEFAULT_SQLITE_URL
DB_ECHO = os.getenv("DB_ECHO", "false").lower() in {"1", "true", "yes"}
AUTO_CREATE_TABLES = os.getenv(
    "AUTO_CREATE_TABLES",
    "true" if DATABASE_URL.startswith("sqlite") else "false",
).lower() in {"1", "true", "yes"}

CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
