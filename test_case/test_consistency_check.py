import pytest
import logging
import time
from services.consistency_checker import perform_consistency_check
from config.settings import settings
from utils.redis_client import redis_client
from utils.database import AsyncSessionLocal
from models.redis_sync import RedisSyncData
from sqlalchemy import select, delete
import hashlib

# Configure pytest-asyncio
pytest_plugins = ('pytest_asyncio',)

def calculate_hash(content: str) -> str:
    return hashlib.md5(content.encode("utf-8")).hexdigest()

@pytest.mark.asyncio
async def test_consistency_check_logic(caplog):
    """
    Test the consistency check logic by artificially creating an inconsistency.
    """
    caplog.set_level(logging.WARNING, logger="services.consistency_checker")
    
    # Generate a unique test key
    test_key = f"CONSISTENCY_TEST_{int(time.time())}"
    db_content = "content_in_db"
    redis_content = "content_in_redis_mismatch" # Different content
    
    # Ensure Redis is connected
    try:
        _ = redis_client.client
    except RuntimeError:
        await redis_client.connect()

    # 1. Setup: Insert Record into MySQL
    async with AsyncSessionLocal() as db:
        new_record = RedisSyncData(
            redis_key=test_key,
            content=db_content,
            hash_value=calculate_hash(db_content)
        )
        db.add(new_record)
        await db.commit()
    
    # 2. Setup: Insert Mismatched Record into Redis
    # We manually set the lock key to ensure the check runs (in case a previous run stuck)
    # But actually, perform_consistency_check acquires the lock. 
    # We should make sure the lock is NOT present before starting.
    await redis_client.delete(settings.CONSISTENCY_CHECK_LOCK_KEY)
    
    await redis_client.set_value(test_key, redis_content)
    
    try:
        # 3. Run Consistency Check
        # This scans ALL records, but should find our test_key mismatch
        await perform_consistency_check(should_close_connections=False)
        
        # 4. Verify Logs
        # We look for the specific inconsistency message for our key
        expected_log_fragment = f"INCONSISTENCY: Hash mismatch for key '{test_key}'"
        
        found = False
        for record in caplog.records:
            if expected_log_fragment in record.message:
                found = True
                break
        
        assert found, f"Did not find expected inconsistency log for key {test_key}"
        
    finally:
        # 5. Cleanup
        async with AsyncSessionLocal() as db:
            await db.execute(delete(RedisSyncData).where(RedisSyncData.redis_key == test_key))
            await db.commit()
        
        await redis_client.delete(test_key)
        await redis_client.delete(settings.CONSISTENCY_CHECK_LOCK_KEY)

@pytest.mark.asyncio
async def test_consistency_check_lock(caplog):
    """
    Test that consistency check respects the Redis lock.
    """
    caplog.set_level(logging.WARNING, logger="services.consistency_checker")
    
    # Ensure Redis is connected
    try:
        _ = redis_client.client
    except RuntimeError:
        await redis_client.connect()
        
    # 1. Manually acquire the lock
    lock_key = settings.CONSISTENCY_CHECK_LOCK_KEY
    await redis_client.set_value(lock_key, "1", ex=300)
    
    try:
        # 2. Run Consistency Check
        await perform_consistency_check(should_close_connections=False)
        
        # 3. Verify it skipped
        expected_msg = f"Skipping consistency check: Lock '{lock_key}' is held by another process."
        
        found = False
        for record in caplog.records:
            if expected_msg in record.message:
                found = True
                break
        
        assert found, "Consistency check did not skip when lock was held"
        
    finally:
        await redis_client.delete(lock_key)
