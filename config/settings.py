from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # App Config
    APP_NAME: str = "FastAPI Web Backend"
    DEBUG: bool = False
    
    # Redis Config
    # test 
    REDIS_HOST: str = "39.108.212.56"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 1
    REDIS_PASSWORD: Optional[str] = "yunxigu"
    REDIS_USERNAME: Optional[str] = None

    # Mysql Config
    # test 
    MYSQL_HOST: str = "47.107.241.253"
    MYSQL_PORT: int = 3306
    MYSQL_USERNAME: str = "story_baohe"
    MYSQL_PASSWORD: str = "story_baohe123"
    MYSQL_DBNAME: str = "ali_story_test"
    MYSQL_TIMEOUT: str = "10s"
    MYSQL_IDLE: int = 5
    MYSQL_ACTIVE: int = 5

    # Business Config
    CONFIG_PREFIX: str = "CONFIG_CENTER_STRING_"
    
    # Consistency Check Config
    CONSISTENCY_CHECK_LOCK_KEY: str = "CONSISTENCY_CHECK_LOCK"
    CONSISTENCY_CHECK_INTERVAL_SECONDS: int = 30 * 60  # 30 minutes

    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
