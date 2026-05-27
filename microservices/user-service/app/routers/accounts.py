import json
import os
from decimal import Decimal

import asyncpg
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from redis.asyncio import Redis

router = APIRouter(prefix="/api/v1/users", tags=["users"])

pool: asyncpg.Pool | None = None
redis_client: Redis | None = None

CACHE_TTL_SECONDS = 30


class BalanceResponse(BaseModel):
    account_id: int
    balance: str
    cached: bool = False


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


def get_pool() -> asyncpg.Pool:
    if pool is None:
        raise RuntimeError("Database pool is not initialized")
    return pool


def get_redis() -> Redis:
    if redis_client is None:
        raise RuntimeError("Redis client is not initialized")
    return redis_client


@router.get("/balance/{account_id}", response_model=BalanceResponse)
async def get_balance(account_id: int) -> BalanceResponse:
    cache_key = f"balance:{account_id}"
    redis = get_redis()

    cached_value = await redis.get(cache_key)
    if cached_value is not None:
        return BalanceResponse(
            account_id=account_id,
            balance=cached_value,
            cached=True,
        )

    db_pool = get_pool()
    async with db_pool.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT id, balance FROM accounts WHERE id = $1",
            account_id,
        )

    if row is None:
        raise HTTPException(status_code=404, detail="Account not found")

    balance: Decimal = row["balance"]
    balance_str = f"{balance:.6f}"
    await redis.set(cache_key, balance_str, ex=CACHE_TTL_SECONDS)

    return BalanceResponse(
        account_id=account_id,
        balance=balance_str,
        cached=False,
    )
