"""Database connection — read-only Postgres via DATABASE_URL env var."""
import os
import ssl
import re
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

_raw = os.environ.get("DATABASE_URL", "")

# Strip ?sslmode=... — asyncpg doesn't accept it in the URL; we pass ssl via connect_args
_use_ssl = "sslmode=require" in _raw or "sslmode=verify" in _raw
_clean = re.sub(r"[?&]sslmode=[^&]*", "", _raw).rstrip("?&")

# Normalise scheme to postgresql+asyncpg
if _clean.startswith("postgres://"):
    DATABASE_URL = _clean.replace("postgres://", "postgresql+asyncpg://", 1)
elif _clean.startswith("postgresql://"):
    DATABASE_URL = _clean.replace("postgresql://", "postgresql+asyncpg://", 1)
else:
    DATABASE_URL = _clean

_engine = None
_session_factory = None


def get_engine():
    global _engine
    if _engine is None and DATABASE_URL:
        ssl_ctx = ssl.create_default_context() if _use_ssl else False
        _engine = create_async_engine(
            DATABASE_URL,
            echo=False,
            pool_size=5,
            max_overflow=10,
            connect_args={
                "ssl": ssl_ctx,
                "server_settings": {"application_name": "margia-readonly"},
            },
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
