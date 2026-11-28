from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import get_settings


class Base(DeclarativeBase):
    pass


_s = get_settings()
engine = create_async_engine(
    _s.database_url,
    # No ping per checkout (it is one extra round trip on every request). Connections are recycled every
    # 30 minutes, and a connection that broke (e.g. Postgres restarted) is dropped on its first error.
    pool_pre_ping=_s.db_pool_pre_ping,
    pool_size=_s.db_pool_size,
    max_overflow=_s.db_max_overflow,
    pool_timeout=_s.db_pool_timeout_seconds,
    pool_recycle=1800,
)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
