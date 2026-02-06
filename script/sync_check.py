import sys
import os
import asyncio
import logging
import gc

# Add project root to path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
sys.path.append(project_root)

# Disable DEBUG before importing database to silence SQLAlchemy echo
from config.settings import settings
settings.DEBUG = False

from utils.database import engine
from services.consistency_checker import perform_consistency_check

# Configure logging
log_dir = os.path.join(project_root, "logs")
if not os.path.exists(log_dir):
    os.makedirs(log_dir)

log_file = os.path.join(log_dir, "sync_check.log")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)

async def main():
    try:
        # should_close_connections=True because this is a standalone script
        await perform_consistency_check(should_close_connections=True)
    finally:
        # Cleanup Database engine
        await engine.dispose()
        logger.info("Database connection closed.")
        
        # Force garbage collection to clean up connections before loop closes
        gc.collect()
        
        # Give some time for async cleanup
        await asyncio.sleep(0.2)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Consistency check interrupted.")
    except Exception as e:
        logger.critical(f"Unhandled exception: {e}")
