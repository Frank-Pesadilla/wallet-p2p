import asyncio
import logging
import os

import asyncpg
from fastapi import FastAPI

from app.consumer import consume_messages

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Wallet-P2P Audit Service", version="1.0.0")

pool: asyncpg.Pool | None = None
consumer_task: asyncio.Task | None = None


async def init_db() -> asyncpg.Pool:
    global pool
    pool = await asyncpg.create_pool(
        dsn=os.getenv("DATABASE_URL", "postgresql://wallet:wallet@postgres:5432/wallet"),
        min_size=1,
        max_size=10,
    )
    return pool


async def close_db() -> None:
    global pool
    if pool is not None:
        await pool.close()
        pool = None


@app.on_event("startup")
async def startup() -> None:
    global consumer_task
    db_pool = await init_db()
    consumer_task = asyncio.create_task(consume_messages(db_pool))
    logger.info("Audit service started")


@app.on_event("shutdown")
async def shutdown() -> None:
    global consumer_task
    if consumer_task is not None:
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            pass
    await close_db()
    logger.info("Audit service stopped")


@app.get("/health")
async def health() -> dict[str, str]:
    if pool is None:
        return {"status": "error", "service": "audit-service", "db": "disconnected"}
    async with pool.acquire() as conn:
        await conn.fetchval("SELECT 1")
    return {"status": "ok", "service": "audit-service", "db": "connected"}
