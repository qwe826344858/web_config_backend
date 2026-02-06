import hashlib
import logging
import asyncio
from sqlalchemy import select
from models.redis_sync import RedisSyncData
from utils.redis_client import redis_client
from utils.database import AsyncSessionLocal
from config.settings import settings

logger = logging.getLogger(__name__)

def calculate_hash(content: str) -> str:
    """Calculate MD5 hash of content"""
    return hashlib.md5(content.encode("utf-8")).hexdigest()

async def perform_consistency_check(should_close_connections: bool = False):
    """
    Perform Redis-MySQL consistency check.
    
    Args:
        should_close_connections: If True, will close Redis connection after check.
                                  Useful for standalone scripts. 
                                  For app usage, set to False as connection is managed globally.
    """
    logger.info("Starting Redis-MySQL consistency check...")
    
    # Ensure Redis is connected (if not already)
    # Note: redis_client.client raises RuntimeError if not connected.
    # We try to use it, if it fails, we assume we need to connect.
    # However, redis_client singleton might be shared.
    # In script mode, we connect. In app mode, it's already connected.
    
    local_redis_connected = False
    try:
        # Check if we can access the client. If not, this property access raises RuntimeError
        _ = redis_client.client
    except RuntimeError:
        try:
            await redis_client.connect()
            local_redis_connected = True
            logger.info("Connected to Redis.")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            return

    lock_key = settings.CONSISTENCY_CHECK_LOCK_KEY
    lock_acquired = False

    try:
        # Try to acquire lock: 1 hour expiration
        lock_acquired = await redis_client.client.set(lock_key, "1", nx=True, ex=3600)
        
        if not lock_acquired:
            logger.warning(f"Skipping consistency check: Lock '{lock_key}' is held by another process.")
            return

        async with AsyncSessionLocal() as db:
            try:
                # Fetch all records from MySQL
                result = await db.execute(select(RedisSyncData))
                records = result.scalars().all()
                
                logger.info(f"Found {len(records)} records in MySQL.")
                
                inconsistent_count = 0
                
                for record in records:
                    redis_key = record.redis_key
                    db_hash = record.hash_value
                    
                    # Get value from Redis
                    try:
                        redis_val = await redis_client.get_value(redis_key)
                    except Exception as e:
                        logger.error(f"Error fetching key {redis_key} from Redis: {e}")
                        continue
                    
                    if redis_val is None:
                        # Inconsistency: In DB but not in Redis
                        logger.warning(
                            f"INCONSISTENCY: Key '{redis_key}' exists in MySQL but NOT in Redis. "
                            f"Model: {RedisSyncData.__module__}"
                        )
                        inconsistent_count += 1
                        continue
                    
                    # Calculate hash of Redis value
                    redis_hash = calculate_hash(redis_val)
                    
                    if redis_hash != db_hash:
                        # Inconsistency: Hash mismatch
                        logger.warning(
                            f"INCONSISTENCY: Hash mismatch for key '{redis_key}'. "
                            f"MySQL hash: {db_hash}, Redis hash: {redis_hash}. "
                            f"Model: {RedisSyncData.__module__}"
                        )
                        inconsistent_count += 1
                    else:
                        logger.debug(f"Key '{redis_key}' is consistent.")
                
                if inconsistent_count == 0:
                    logger.info("Consistency check passed. No issues found.")
                else:
                    logger.info(f"Consistency check completed. Found {inconsistent_count} inconsistencies.")
                    
            except Exception as e:
                logger.error(f"An error occurred during consistency check: {e}")
    except Exception as e:
        logger.error(f"An error occurred during consistency check execution: {e}")
    finally:
        if lock_acquired:
            try:
                await redis_client.delete(lock_key)
                logger.debug("Lock released.")
            except Exception as e:
                logger.error(f"Failed to release lock: {e}")

        if should_close_connections and local_redis_connected:
            await redis_client.disconnect()
            logger.info("Redis connection closed.")
