from pydantic import BaseModel
from typing import Optional

class ConfigCreateRequest(BaseModel):
    key_name: str
    persistence_state: int
    timeout_time: Optional[int] = None
    data: str

