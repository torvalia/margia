"""Database connection — read-only Postgres via DATABASE_URL env var."""
import os
import ssl
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "")

# asyncpg does NOT accept ?sslmode= in the URL — strip it and handle SSL via connect_args
_ssl_required = False
if "sslmode=require" in DATABASE_URL or "sslmode=verify" in DATABASE_URL:
    _ssl_required = True

# Remove any sslmode query param from the URL — asyncpg rejects it
import re
DATABASE_URL = re.sub(r"[?&]sslmode=[^&]*", "", DATABASE_URL).rstrip("?")

if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)

# All tables live in the 'torvalia' schema
DB_SCHEMA = "torvalia"

_engine = None
_session_factory = None


def _make_connect_args():
    args = {"server_settings": {"application_name": "margia-readonly"}}
    if _ssl_required:
        ssl_ctx = ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = ssl.CERT_NONE
        args["ssl"] = ssl_ctx
    return args


def get_engine():
    global _engine
    if _engine is None and DATABASE_URL:
        _engine = create_async_engine(
            DATABASE_URL,
            echo=False,
            pool_size=5,
            max_overflow=10,
            connect_args=_make_connect_args(),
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
