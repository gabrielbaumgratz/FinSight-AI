"""Cache chave-valor e contadores: Redis em produção, memória em dev local sem Redis."""

import time
from functools import lru_cache
from typing import Protocol

import redis.asyncio as aioredis

from app.core.config import get_settings


class KeyValueStore(Protocol):
    async def get(self, key: str) -> str | None: ...
    async def set(self, key: str, value: str, ttl_seconds: int) -> None: ...
    async def incr_window(self, key: str, window_seconds: int) -> int: ...


class RedisStore:
    def __init__(self, client: aioredis.Redis) -> None:
        self.client = client

    async def get(self, key: str) -> str | None:
        value = await self.client.get(key)
        return value.decode() if isinstance(value, bytes) else value

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        await self.client.set(key, value, ex=ttl_seconds)

    async def incr_window(self, key: str, window_seconds: int) -> int:
        async with self.client.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, window_seconds, nx=True)
            count, _ = await pipe.execute()
        return int(count)


class MemoryStore:
    """Somente para um processo em dev/testes. Não compartilha estado entre workers."""

    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float]] = {}

    def _alive(self, key: str) -> tuple[str, float] | None:
        item = self._data.get(key)
        if item and item[1] < time.monotonic():
            self._data.pop(key, None)
            return None
        return item

    async def get(self, key: str) -> str | None:
        item = self._alive(key)
        return item[0] if item else None

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self._data[key] = (value, time.monotonic() + ttl_seconds)

    async def incr_window(self, key: str, window_seconds: int) -> int:
        item = self._alive(key)
        count = int(item[0]) + 1 if item else 1
        expires = item[1] if item else time.monotonic() + window_seconds
        self._data[key] = (str(count), expires)
        return count


@lru_cache
def get_store() -> KeyValueStore:
    url = get_settings().redis_url
    if not url:
        return MemoryStore()
    return RedisStore(aioredis.from_url(url))
