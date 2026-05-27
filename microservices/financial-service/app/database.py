import os

import asyncpg

pool: asyncpg.Pool | None = None


async def connect() -> asyncpg.Pool:
    global pool
    pool = await asyncpg.create_pool(
        dsn=os.getenv("DATABASE_URL", "postgresql://wallet:wallet@postgres:5432/wallet"),
        min_size=1,
        max_size=10,
    )
    return pool


async def disconnect() -> None:
    global pool
    if pool is not None:
        await pool.close()
        pool = None


def get_pool() -> asyncpg.Pool:
    if pool is None:
        raise RuntimeError("Database pool is not initialized")
    return pool
