import asyncio
import logging

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from app.database import connect, disconnect, get_pool
from app.routers import transfer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Wallet-P2P Financial Service", version="1.0.0")

Instrumentator().instrument(app).expose(app)

app.include_router(transfer.router)

RABBITMQ_STARTUP_ATTEMPTS = 15
RABBITMQ_STARTUP_DELAY_SECONDS = 2


@app.on_event("startup")
async def startup() -> None:
    await connect()
    await transfer.init_redis()

    last_error: Exception | None = None
    for attempt in range(1, RABBITMQ_STARTUP_ATTEMPTS + 1):
        try:
            await transfer.init_rabbitmq()
            break
        except RuntimeError as exc:
            last_error = exc
            logger.warning(
                "RabbitMQ startup not ready (attempt %s/%s), retrying in %ss",
                attempt,
                RABBITMQ_STARTUP_ATTEMPTS,
                RABBITMQ_STARTUP_DELAY_SECONDS,
            )
            await asyncio.sleep(RABBITMQ_STARTUP_DELAY_SECONDS)
    else:
        raise RuntimeError("Could not connect to RabbitMQ during startup") from last_error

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
