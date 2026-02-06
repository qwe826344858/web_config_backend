from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func
from utils.database import Base

class RedisSyncData(Base):
    __tablename__ = "redis_sync_data"

    id = Column(Integer, primary_key=True, autoincrement=True)
    redis_key = Column(String(255), unique=True, index=True, nullable=False)
    content = Column(Text, nullable=True)
    hash_value = Column(String(64), nullable=True)
    update_time = Column(DateTime, server_default=func.now(), onupdate=func.now())
