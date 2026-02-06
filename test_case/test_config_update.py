import pytest
from fastapi.testclient import TestClient
from main import app
from config.settings import settings
import uuid
import time

@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

def generate_key():
    return f"test_update_{uuid.uuid4().hex[:8]}"

def test_update_config_flow(client):
    key_name = generate_key()
    prefix = settings.CONFIG_PREFIX
    
    # 1. Create Initial Config (Persistent)
    resp = client.post("/api/v1/configs/string", json={
        "key_name": key_name,
        "data": "initial_data",
        "persistence_state": 1
    })
    assert resp.status_code == 200
    assert resp.json()["errCode"] == 0
    
    # 2. Update Data Only
    resp = client.put("/api/v1/configs/string", json={
        "key_name": key_name,
        "data": "updated_data_1",
        "persistence_state": 1
    })
    assert resp.status_code == 200
    assert resp.json()["errCode"] == 0
    assert resp.json()["data"]["key"] == prefix + key_name
    
    # Verify
    resp = client.get(f"/api/v1/configs/string?key_name={key_name}")
    data = resp.json()["data"]
    assert data["data"] == "updated_data_1"
    assert data["persist"] is True
    
    # 3. Update to TTL (60s)
    resp = client.put("/api/v1/configs/string", json={
        "key_name": key_name,
        "data": "updated_data_ttl",
        "persistence_state": 0,
        "timeout_time": 60
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["ttl"] == 60
    assert resp.json()["data"]["persist"] is False
    
    # Verify
    resp = client.get(f"/api/v1/configs/string?key_name={key_name}")
    data = resp.json()["data"]
    assert data["data"] == "updated_data_ttl"
    assert data["persist"] is False
    assert data["ttl"] > 0
    
    # 4. Update back to Persistent
    resp = client.put("/api/v1/configs/string", json={
        "key_name": key_name,
        "data": "updated_data_persist",
        "persistence_state": 1
    })
    assert resp.status_code == 200
    assert resp.json()["data"]["persist"] is True
    
    # Verify
    resp = client.get(f"/api/v1/configs/string?key_name={key_name}")
    data = resp.json()["data"]
    assert data["persist"] is True
    assert data["ttl"] is None or data["ttl"] == -1
    
    # Cleanup
    client.delete(f"/api/v1/configs/string?key_name={key_name}")

def test_update_non_existent(client):
    key_name = generate_key()
    resp = client.put("/api/v1/configs/string", json={
        "key_name": key_name,
        "data": "data",
        "persistence_state": 1
    })
    assert resp.status_code == 200
    assert resp.json()["errCode"] == 1004  # 配置不存在
