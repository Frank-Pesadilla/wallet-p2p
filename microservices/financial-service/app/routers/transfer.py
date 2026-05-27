import asyncio
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import aio_pika
from asyncpg.exceptions import LockNotAvailableError
from fastapi import APIRouter, Header, HTTPException
from redis.asyncio import Redis

from app.database import get_pool
from app.models import TransferRequest, TransferResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["transfer"])

redis_client: Redis | None = None
rabbit_connection: aio_pika.RobustConnection | None = None
rabbit_channel: aio_pika.Channel | None = None
rabbit_exchange: aio_pika.Exchange | None = None

EXCHANGE_NAME = "transactions.approved"
ROUTING_KEY = "audit"


def get_redis() -> Redis:
    if redis_client is None:
        raise RuntimeError("Redis client is not initialized")
    return redis_client


def get_exchange() -> aio_pika.Exchange:
    if rabbit_exchange is None:
        raise RuntimeError("RabbitMQ exchange is not initialized")
    return rabbit_exchange


@router.post("/transfer/", response_model=TransferResponse)
async def transfer_funds(
    payload: TransferRequest,
    x_idempotency_key: str | None = Header(default=None, alias="X-Idempotency-Key"),
) -> TransferResponse:
    if not x_idempotency_key:
        raise HTTPException(status_code=400, detail="X-Idempotency-Key header is required")

    if payload.sender_id == payload.receiver_id:
        raise HTTPException(status_code=422, detail="Sender and receiver must be different")

    redis = get_redis()
    idempotency_redis_key = f"idempotency:{x_idempotency_key}"

    acquired = await redis.set(idempotency_redis_key, "processing", nx=True, ex=300)
    if not acquired:
        raise HTTPException(status_code=409, detail="Duplicate request")

    transaction_id = uuid.uuid4()
    pool = get_pool()

    try:
        async with pool.acquire() as conn:
            async with conn.transaction():
                sender = await conn.fetchrow(
                    """
                    SELECT id, balance
                    FROM accounts
                    WHERE id = $1
                    FOR UPDATE NOWAIT
                    """,
                    payload.sender_id,
                )
                if sender is None:
                    raise HTTPException(status_code=404, detail="Sender account not found")

                receiver = await conn.fetchrow(
                    "SELECT id FROM accounts WHERE id = $1",
                    payload.receiver_id,
                )
                if receiver is None:
                    raise HTTPException(status_code=404, detail="Receiver account not found")

                sender_balance: Decimal = sender["balance"]
                if sender_balance < payload.amount:
                    raise HTTPException(status_code=422, detail="Insufficient balance")

                await conn.execute(
                    "UPDATE accounts SET balance = balance - $1 WHERE id = $2",
                    payload.amount,
                    payload.sender_id,
                )
                await conn.execute(
                    "UPDATE accounts SET balance = balance + $1 WHERE id = $2",
                    payload.amount,
                    payload.receiver_id,
                )
    except LockNotAvailableError:
        await redis.delete(idempotency_redis_key)
        raise HTTPException(status_code=409, detail="Account locked, retry later")
    except HTTPException:
        await redis.delete(idempotency_redis_key)
        raise

    response = TransferResponse(
        transaction_id=str(transaction_id),
        sender_id=payload.sender_id,
        receiver_id=payload.receiver_id,
        amount=f"{payload.amount:.6f}",
        status="approved",
    )

    await redis.set(idempotency_redis_key, response.model_dump_json(), ex=300)

    try:
        await redis.delete(f"balance:{payload.sender_id}", f"balance:{payload.receiver_id}")
    except Exception:
        logger.exception("Failed to invalidate balance cache")

    message_body = {
        "transaction_id": str(transaction_id),
        "sender_id": payload.sender_id,
        "receiver_id": payload.receiver_id,
        "amount": f"{payload.amount:.6f}",
        "idempotency_key": x_idempotency_key,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    try:
        exchange = get_exchange()
        await exchange.publish(
            aio_pika.Message(
                body=json.dumps(message_body).encode("utf-8"),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
                content_type="application/json",
            ),
            routing_key=ROUTING_KEY,
        )
    except Exception:
        logger.exception("Failed to publish transfer event to RabbitMQ")

    return response


async def init_redis() -> Redis:
    global redis_client
    redis_client = Redis.from_url(
        os.getenv("REDIS_URL", "redis://redis:6379/0"),
        decode_responses=True,
    )
    return redis_client


async def close_redis() -> None:
    global redis_client
    if redis_client is not None:
        await redis_client.aclose()
        redis_client = None


async def init_rabbitmq() -> None:
    global rabbit_connection, rabbit_channel, rabbit_exchange
    rabbit_url = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")

    last_error: Exception | None = None
    for attempt in range(10):
        try:
            rabbit_connection = await aio_pika.connect_robust(rabbit_url)
            rabbit_channel = await rabbit_connection.channel()
            rabbit_exchange = await rabbit_channel.declare_exchange(
                EXCHANGE_NAME,
                aio_pika.ExchangeType.TOPIC,
                durable=True,
            )
            audit_queue = await rabbit_channel.declare_queue("audit.queue", durable=True)
            await audit_queue.bind(rabbit_exchange, routing_key=ROUTING_KEY)
            return
        except Exception as exc:
            last_error = exc
            logger.warning("RabbitMQ not ready (attempt %s/10): %s", attempt + 1, exc)
            await asyncio.sleep(3)

    raise RuntimeError("Could not connect to RabbitMQ") from last_error
