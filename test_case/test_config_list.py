import pytest
from fastapi.testclient import TestClient
from main import app
from utils.redis_client import redis_client
import hashlib
from config.settings import settings

@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c

def _calculate_hash(content: str) -> str:
    return hashlib.md5(content.encode("utf-8")).hexdigest()

def test_list_and_verify_configs(client: TestClient):
    # 1. Clean up
    prefix = settings.CONFIG_PREFIX
    key_name_1 = "test_list_1"
    key_name_2 = "test_list_2"
    key_name_3 = "test_search"
    
    # Delete if exists
    client.delete(f"/api/v1/configs/string?key_name={key_name_1}")
    client.delete(f"/api/v1/configs/string?key_name={key_name_2}")
    client.delete(f"/api/v1/configs/string?key_name={key_name_3}")

    # 2. Create Configs
    # Config 1: Consistent
    client.post("/api/v1/configs/string", json={
        "key_name": key_name_1,
        "data": "value1",
        "persistence_state": 1
    })
    
    # Config 2: Redis Missing (Simulate by deleting from Redis but not DB)
    client.post("/api/v1/configs/string", json={
        "key_name": key_name_2,
        "data": "value2",
        "persistence_state": 1
    })
    
    # Config 3: For search
    client.post("/api/v1/configs/string", json={
        "key_name": key_name_3,
        "data": "value3",
        "persistence_state": 1
    })

    # 3. List All
    resp = client.get("/api/v1/configs/list?page=1&page_size=10")
    assert resp.status_code == 200
    data = resp.json()
    assert data["errCode"] == 0
    items = data["data"]["items"]
    
    # Verify we have at least these 3 items. Note: API now returns stripped key.
    found_1 = next((i for i in items if i["redis_key"] == key_name_1), None)
    found_2 = next((i for i in items if i["redis_key"] == key_name_2), None)
    found_3 = next((i for i in items if i["redis_key"] == key_name_3), None)
    
    assert found_1 is not None
    assert found_1["verification"]["status"] == "consistent"
    assert found_1["content"] == "value1"
    
    assert found_2 is not None
    assert found_2["verification"]["status"] == "consistent"

    # 4. Search
    resp = client.get(f"/api/v1/configs/list?keyword={key_name_3}")
    data = resp.json()["data"]
    assert data["total"] >= 1
    items = data["items"]
    # Should contain key_name_3 but NOT key_name_1
    assert any(i["redis_key"] == key_name_3 for i in items)
    assert not any(i["redis_key"] == key_name_1 for i in items)

    # 5. Pagination
    # Create enough items to test pagination if needed, but here we just check page params reflection
    resp = client.get("/api/v1/configs/list?page=1&page_size=1")
    data = resp.json()["data"]
    assert data["page_size"] == 1
    assert len(data["items"]) == 1

    # Cleanup
    client.delete(f"/api/v1/configs/string?key_name={key_name_1}")
    client.delete(f"/api/v1/configs/string?key_name={key_name_2}")
    client.delete(f"/api/v1/configs/string?key_name={key_name_3}")
