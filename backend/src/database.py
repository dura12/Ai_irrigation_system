from typing import AsyncGenerator

from sqlalchemy import Column, DateTime, Integer, func, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base, declared_attr

from src import config


def _build_engine():
    kwargs: dict = {"echo": config.DB_ECHO}
    if config.DATABASE_URL.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_pre_ping"] = True
    return create_async_engine(config.DATABASE_URL, **kwargs)


engine = _build_engine()
AsyncSessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class CustomBase:
    """Custom base model with common audit columns."""

    @declared_attr  # type: ignore
    def __tablename__(cls):
        return cls.__qualname__.lower()

    id = Column(Integer, primary_key=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


Base = declarative_base(cls=CustomBase)


async def init_db() -> None:
    """Create tables automatically when configured (e.g., local SQLite dev)."""
    if not config.AUTO_CREATE_TABLES:
        return
    # Ensure all models are imported before metadata.create_all
    from src import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def check_db_health() -> bool:
    """Verify database connectivity with a lightweight query."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
