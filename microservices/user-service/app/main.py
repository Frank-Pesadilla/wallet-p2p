import logging

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from app.routers import accounts

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Wallet-P2P User Service", version="1.0.0")

Instrumentator().instrument(app).expose(app)

app.include_router(accounts.router)


@app.on_event("startup")
async def startup() -> None:
    await accounts.init_db()
    await accounts.init_redis()
    async with accounts.get_pool().acquire() as conn:
        await conn.fetchval("SELECT 1")
    logger.info("User service started")


@app.on_event("shutdown")
async def shutdown() -> None:
    await accounts.close_redis()
    await accounts.close_db()
    logger.info("User service stopped")


@app.get("/health")
async def health() -> dict[str, str]:
    async with accounts.get_pool().acquire() as conn:
        await conn.fetchval("SELECT 1")
    return {"status": "ok", "service": "user-service", "db": "connected"}
