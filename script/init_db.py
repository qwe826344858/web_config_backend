import asyncio
import sys
import os
from pathlib import Path

# Add project root to sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

from utils.database import engine, Base
# Import all models here to ensure they are registered with Base.metadata
from models.redis_sync import RedisSyncData 

async def init_models():
    print("Creating database tables...")
    try:
        async with engine.begin() as conn:
            # Drop tables is optional, usually we just create if not exists
            # await conn.run_sync(Base.metadata.drop_all) 
            await conn.run_sync(Base.metadata.create_all)
        print("Tables created successfully.")
    except Exception as e:
        print(f"Error creating tables: {e}")
    finally:
        await engine.dispose()

if __name__ == "__main__":
    asyncio.run(init_models())
