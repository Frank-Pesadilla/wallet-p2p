import logging
import os

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from app.database import connect, disconnect, get_pool
from app.routers import transfer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Wallet-P2P Financial Service", version="1.0.0")

Instrumentator().instrument(app).expose(app)

app.include_router(transfer.router)


@app.on_event("startup")
async def startup() -> None:
    await connect()
    await transfer.init_redis()
    await transfer.init_rabbitmq()
    async with get_pool().acquire() as conn:
        await conn.fetchval("SELECT 1")
    logger.info("Financial service started")


@app.on_event("shutdown")
async def shutdown() -> None:
    await transfer.close_redis()
    await disconnect()
    logger.info("Financial service stopped")


@app.get("/health")
async def health() -> dict[str, str]:
    async with get_pool().acquire() as conn:
        await conn.fetchval("SELECT 1")
    return {
        "status": "ok",
        "service": "financial-service",
        "db": "connected",
        "transfer_handler": transfer.TRANSFER_HANDLER_VERSION,
    }
