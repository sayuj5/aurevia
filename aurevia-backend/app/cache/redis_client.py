import asyncio
import logging
from typing import Any, Optional

from app.core.config import settings

try:
    import redis.asyncio as redis
    from redis.exceptions import RedisError
    _REDIS_AVAILABLE = True
except ImportError:
    redis = None  # type: ignore[assignment]
    RedisError = Exception  # type: ignore[misc, assignment]
    _REDIS_AVAILABLE = False

logger = logging.getLogger(__name__)


class RedisClient:
    def __init__(self, url: str = ""):
        self._url = url.strip() if url else ""
        self._client: Optional[Any] = None
        self._lock = asyncio.Lock()

    @property
    def is_configured(self) -> bool:
        return bool(self._url)

    @property
    def is_connected(self) -> bool:
        return self._client is not None

    async def connect(self) -> None:
        if not self._url:
            logger.info("REDIS_URL not set; Redis pub/sub disabled (using local WebSocket broadcast).")
            return
        if not _REDIS_AVAILABLE:
            logger.warning("redis package not installed; Redis pub/sub disabled (using local WebSocket broadcast).")
            return

        client = redis.from_url(
            self._url,
            encoding="utf-8",
            decode_responses=True,
            retry_on_timeout=True,
            health_check_interval=30,
            socket_connect_timeout=5,
            socket_timeout=5,
            max_connections=20,
        )
        try:
            await client.ping()
            self._client = client
            logger.info("Connected to Redis successfully.")
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to local WebSocket broadcast.", type(exc).__name__)
            try:
                await client.close()
            except Exception:
                pass
            self._client = None

    async def disconnect(self) -> None:
        if self._client:
            try:
                await self._client.close()
            except Exception:
                pass
            self._client = None
            logger.info("Disconnected from Redis.")

    async def get_client(self) -> Optional[Any]:
        if not self._url or not _REDIS_AVAILABLE:
            return None
        if self._client is None:
            async with self._lock:
                if self._client is None:
                    await self.connect()
        return self._client


def build_redis_client() -> RedisClient:
    return RedisClient(settings.redis_url)


redis_manager = build_redis_client()