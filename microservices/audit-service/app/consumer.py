import asyncio
import json
import logging
import os
import uuid
from decimal import Decimal

import aio_pika
import asyncpg

logger = logging.getLogger(__name__)

EXCHANGE_NAME = "transactions.approved"
QUEUE_NAME = "audit.queue"
ROUTING_KEY = "audit"


async def consume_messages(pool: asyncpg.Pool) -> None:
    rabbit_url = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq:5672/")

    connection = None
    last_error: Exception | None = None
    for attempt in range(10):
        try:
            connection = await aio_pika.connect_robust(rabbit_url)
            break
        except Exception as exc:
            last_error = exc
            logger.warning("RabbitMQ not ready (attempt %s/10): %s", attempt + 1, exc)
            await asyncio.sleep(3)

    if connection is None:
        raise RuntimeError("Could not connect to RabbitMQ") from last_error

    channel = await connection.channel()
    await channel.set_qos(prefetch_count=10)

    exchange = await channel.declare_exchange(
        EXCHANGE_NAME,
        aio_pika.ExchangeType.TOPIC,
        durable=True,
    )
    queue = await channel.declare_queue(QUEUE_NAME, durable=True)
    await queue.bind(exchange, routing_key=ROUTING_KEY)

    logger.info("Audit consumer listening on %s", QUEUE_NAME)

    async with queue.iterator() as queue_iter:
        async for message in queue_iter:
            try:
                payload = json.loads(message.body.decode("utf-8"))
                transaction_id = uuid.UUID(payload["transaction_id"])
                sender_id = int(payload["sender_id"])
                receiver_id = int(payload["receiver_id"])
                amount = Decimal(payload["amount"])
                idempotency_key = payload["idempotency_key"]

                async with pool.acquire() as conn:
                    await conn.execute(
                        """
                        INSERT INTO transactions (
                            id, sender_id, receiver_id, amount, status, idempotency_key
                        )
                        VALUES ($1, $2, $3, $4, 'approved', $5)
                        ON CONFLICT (idempotency_key) DO NOTHING
                        """,
                        transaction_id,
                        sender_id,
                        receiver_id,
                        amount,
                        idempotency_key,
                    )

                await message.ack()
                logger.info("Persisted transaction %s", transaction_id)
            except Exception:
                logger.exception("Failed to process audit message")
                await message.nack(requeue=True)
