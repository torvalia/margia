"""Database connection — read-only Postgres via DATABASE_URL env var."""
import os
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# Support both DATABASE_URL and the Kolossus connector name TORVALIA_POSTGRES
DATABASE_URL = os.environ.get("DATABASE_URL") or os.environ.get("TORVALIA_POSTGRES", "")

# Convert postgres:// to postgresql+asyncpg://
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

_engine = None
_session_factory = None


def get_engine():
    global _engine
    if _engine is None and DATABASE_URL:
        _engine = create_async_engine(
            DATABASE_URL,
            echo=False,
            pool_size=5,
            max_overflow=10,
            connect_args={"server_settings": {"application_name": "margia-readonly"}},
        )
    return _engine


def get_session_factory():
    global _session_factory
    if _session_factory is None:
        engine = get_engine()
        if engine:
            _session_factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return _session_factory


async def get_db():
    factory = get_session_factory()
    if factory is None:
        yield None
        return
    async with factory() as session:
        yield session
