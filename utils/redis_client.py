import redis.asyncio as redis
from config.settings import settings
from typing import Optional, Any, List, Dict, Union, Set

class RedisClient:
    def __init__(self):
        self._redis: Optional[redis.Redis] = None

    async def connect(self):
        """Initialize Redis connection"""
        self._redis = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            db=settings.REDIS_DB,
            password=settings.REDIS_PASSWORD,
            username=settings.REDIS_USERNAME,
            encoding="utf-8",
            decode_responses=True
        )
        # Test connection
        await self._redis.ping()
        print(f"Connected to Redis at {settings.REDIS_HOST}:{settings.REDIS_PORT}")

    async def disconnect(self):
        """Close Redis connection"""
        if self._redis:
            await self._redis.close()
            print("Redis connection closed")

    @property
    def client(self) -> redis.Redis:
        """Get Redis client instance"""
        if self._redis is None:
            raise RuntimeError("Redis client is not initialized. Call connect() first.")
        return self._redis

    # --- Generic Key Operations ---
    async def delete(self, *keys: str) -> int:
        """Delete one or more keys"""
        return await self.client.delete(*keys)

    async def exists(self, key: str) -> bool:
        """Check if a key exists"""
        return await self.client.exists(key) > 0

    async def expire(self, key: str, seconds: int) -> bool:
        """Set a timeout on key"""
        return await self.client.expire(key, seconds)

    async def ttl(self, key: str) -> int:
        """Get the time to live for a key (seconds). -1 means no expiry, -2 means key does not exist."""
        return await self.client.ttl(key)

    # --- String Operations ---
    async def set_value(self, key: str, value: Any, ex: Optional[int] = None) -> bool:
        """Set the string value of a key"""
        return await self.client.set(key, value, ex=ex)

    async def get_value(self, key: str) -> Optional[str]:
        """Get the value of a key"""
        return await self.client.get(key)

    # --- List Operations ---
    async def lpush(self, key: str, *values: Any) -> int:
        """Prepend one or multiple values to a list"""
        return await self.client.lpush(key, *values)

    async def rpush(self, key: str, *values: Any) -> int:
        """Append one or multiple values to a list"""
        return await self.client.rpush(key, *values)

    async def lpop(self, key: str) -> Optional[str]:
        """Remove and get the first element in a list"""
        return await self.client.lpop(key)

    async def rpop(self, key: str) -> Optional[str]:
        """Remove and get the last element in a list"""
        return await self.client.rpop(key)

    async def lrange(self, key: str, start: int = 0, end: int = -1) -> List[str]:
        """Get a range of elements from a list"""
        return await self.client.lrange(key, start, end)
    
    async def lrem(self, key: str, count: int, value: Any) -> int:
        """Remove elements from a list"""
        return await self.client.lrem(key, count, value)

    # --- Hash Operations ---
    async def hset(self, name: str, key: str = None, value: Any = None, mapping: Dict = None) -> int:
        """Set the string value of a hash field"""
        return await self.client.hset(name, key=key, value=value, mapping=mapping)

    async def hget(self, name: str, key: str) -> Optional[str]:
        """Get the value of a hash field"""
        return await self.client.hget(name, key)

    async def hgetall(self, name: str) -> Dict[str, str]:
        """Get all the fields and values in a hash"""
        return await self.client.hgetall(name)

    async def hdel(self, name: str, *keys: str) -> int:
        """Delete one or more hash fields"""
        return await self.client.hdel(name, *keys)

    # --- Set Operations ---
    async def sadd(self, name: str, *values: Any) -> int:
        """Add one or more members to a set"""
        return await self.client.sadd(name, *values)

    async def smembers(self, name: str) -> Set[str]:
        """Get all the members in a set"""
        return await self.client.smembers(name)

    async def srem(self, name: str, *values: Any) -> int:
        """Remove one or more members from a set"""
        return await self.client.srem(name, *values)

    # --- Sorted Set Operations ---
    async def zadd(self, name: str, mapping: Dict[Any, float]) -> int:
        """Add one or more members to a sorted set, or update its score if it's already a member"""
        return await self.client.zadd(name, mapping)

    async def zrange(self, name: str, start: int, end: int, desc: bool = False, withscores: bool = False) -> List[Any]:
        """Return a range of members in a sorted set, by index"""
        return await self.client.zrange(name, start, end, desc=desc, withscores=withscores)

    async def zrem(self, name: str, *values: Any) -> int:
        """Remove one or more members from a sorted set"""
        return await self.client.zrem(name, *values)

redis_client = RedisClient()

async def get_redis() -> redis.Redis:
    """Dependency for getting Redis client"""
    return redis_client.client
