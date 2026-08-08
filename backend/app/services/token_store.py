"""Refresh-token store: opaque tokens kept server-side so they can be rotated
and revoked (access tokens stay stateless JWTs).

Ротация с окном отсрочки. Планшет-касса шлёт несколько запросов сразу
(состояние смены, каталог, поллинг заказа). Когда access протухает, они все
идут продлевать сессию ОДНИМ И ТЕМ ЖЕ refresh-токеном: при строгой
одноразовости первый побеждал, а остальные получали 401 — и терминал выкидывал
кассира на вход посреди работы (боевой случай 2026-08-08, в логах «один 200 и
следом четыре 401» подряд). Поэтому использованный токен ещё
`GRACE_SECONDS` секунд считается валидным: параллельные запросы одного клиента
проходят, а повторное использование сильно позже — по-прежнему отказ.

Redis is used when `settings.redis_url` is set; otherwise an in-process dict is
used — fine for dev/tests, but it does not survive restarts or span workers.
"""

import time
import uuid
from typing import Protocol

from app.config import settings


# Сколько секунд использованный refresh-токен ещё принимается — окно для
# параллельных запросов одного клиента, не больше.
GRACE_SECONDS = 60


def _new_token() -> str:
    return uuid.uuid4().hex + uuid.uuid4().hex


class RefreshTokenStore(Protocol):
    async def issue(self, worker_id: str, ttl_seconds: int) -> str: ...
    async def consume(self, token: str) -> str | None: ...
    async def revoke(self, token: str) -> None: ...


class MemoryRefreshTokenStore:
    """Dev/test store. Not shared across processes; lost on restart."""

    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float]] = {}
        # Недавно использованные токены: окно отсрочки для параллельных
        # запросов одного клиента (см. шапку модуля).
        self._grace: dict[str, tuple[str, float]] = {}

    async def issue(self, worker_id: str, ttl_seconds: int) -> str:
        token = _new_token()
        self._data[token] = (worker_id, time.time() + ttl_seconds)
        return token

    async def consume(self, token: str) -> str | None:
        entry = self._data.pop(token, None)
        if entry is not None:
            worker_id, expires_at = entry
            if time.time() > expires_at:
                return None
            self._grace[token] = (worker_id, time.time() + GRACE_SECONDS)
            return worker_id

        grace = self._grace.get(token)
        if grace is None:
            return None
        worker_id, grace_until = grace
        if time.time() > grace_until:
            self._grace.pop(token, None)
            return None
        return worker_id

    async def revoke(self, token: str) -> None:
        self._data.pop(token, None)
        # Явный выход закрывает и окно отсрочки, иначе logout не отзывал бы
        # сессию сразу.
        self._grace.pop(token, None)


class RedisRefreshTokenStore:
    """Redis-backed store. `consume` атомарен (GETDEL): токен «тратит» только
    один запрос, а остальные попадают в окно отсрочки (см. шапку модуля)."""

    _PREFIX = "refresh:"
    _GRACE_PREFIX = "refresh-used:"

    def __init__(self, url: str) -> None:
        import redis.asyncio as redis  # imported lazily so redis isn't required

        self._redis = redis.from_url(url, decode_responses=True)

    async def issue(self, worker_id: str, ttl_seconds: int) -> str:
        token = _new_token()
        await self._redis.set(self._PREFIX + token, worker_id, ex=ttl_seconds)
        return token

    async def consume(self, token: str) -> str | None:
        # GETDEL is atomic: whoever deletes it first is the only consumer.
        worker_id = await self._redis.getdel(self._PREFIX + token)
        if worker_id is not None:
            await self._redis.set(
                self._GRACE_PREFIX + token, worker_id, ex=GRACE_SECONDS
            )
            return worker_id
        return await self._redis.get(self._GRACE_PREFIX + token)

    async def revoke(self, token: str) -> None:
        await self._redis.delete(self._PREFIX + token, self._GRACE_PREFIX + token)


_store: RefreshTokenStore | None = None


def get_token_store() -> RefreshTokenStore:
    """Process-wide singleton chosen from config."""
    global _store
    if _store is None:
        _store = (
            RedisRefreshTokenStore(settings.redis_url)
            if settings.redis_url
            else MemoryRefreshTokenStore()
        )
    return _store
