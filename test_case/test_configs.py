import pytest
from fastapi.testclient import TestClient
from main import app
import uuid
from config.settings import settings

# 使用 pytest fixture 来管理 TestClient 的生命周期
# 这确保了 lifespan 事件（如 Redis 连接）被正确触发
@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c

# 辅助函数：生成唯一的 key name
def generate_key():
    return f"test_key_{uuid.uuid4().hex[:8]}"

def test_health_check(client):
    """测试健康检查接口"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "FastAPI Web Backend"}

def test_create_string_config_persistence(client):
    """测试创建持久化配置"""
    key_name = generate_key()
    payload = {
        "key_name": key_name,
        "persistence_state": 1,
        "data": "test_data_persistence",
        "timeout_time": None
    }
    
    # 1. 创建配置
    response = client.post("/api/v1/configs/string", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 0
    assert data["data"]["key"] == f"{settings.CONFIG_PREFIX}{key_name}"
    
    # 2. 查询配置
    response = client.get(f"/api/v1/configs/string?key_name={key_name}")
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 0
    assert data["data"]["data"] == "test_data_persistence"
    assert data["data"]["persist"] is True
    
    # 3. 清理（删除配置）
    response = client.delete(f"/api/v1/configs/string?key_name={key_name}")
    assert response.status_code == 200

def test_create_string_config_ttl(client):
    """测试创建带 TTL 的配置"""
    key_name = generate_key()
    payload = {
        "key_name": key_name,
        "persistence_state": 0,
        "data": "test_data_ttl",
        "timeout_time": 60
    }
    
    # 1. 创建配置
    response = client.post("/api/v1/configs/string", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 0
    assert data["data"]["ttl"] == 60
    
    # 2. 查询配置
    response = client.get(f"/api/v1/configs/string?key_name={key_name}")
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 0
    assert data["data"]["persist"] is False
    assert data["data"]["ttl"] > 0
    
    # 3. 清理
    client.delete(f"/api/v1/configs/string?key_name={key_name}")

def test_create_duplicate_config(client):
    """测试创建重复配置"""
    key_name = generate_key()
    payload = {
        "key_name": key_name,
        "persistence_state": 1,
        "data": "test_data_duplicate"
    }
    
    # 1. 第一次创建
    client.post("/api/v1/configs/string", json=payload)
    
    # 2. 第二次创建（应失败）
    response = client.post("/api/v1/configs/string", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 1002  # 预期错误码：配置已存在
    
    # 清理
    client.delete(f"/api/v1/configs/string?key_name={key_name}")

def test_update_config(client):
    """测试更新配置"""
    key_name = generate_key()
    payload = {
        "key_name": key_name,
        "persistence_state": 1,
        "data": "original_data"
    }
    
    # 1. 创建
    client.post("/api/v1/configs/string", json=payload)
    
    # 2. 更新
    payload["data"] = "updated_data"
    response = client.put("/api/v1/configs/string", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 0
    
    # 3. 查询验证
    response = client.get(f"/api/v1/configs/string?key_name={key_name}")
    data = response.json()
    assert data["data"]["data"] == "updated_data"
    
    # 清理
    client.delete(f"/api/v1/configs/string?key_name={key_name}")

def test_update_non_existent_config(client):
    """测试更新不存在的配置"""
    key_name = generate_key()
    payload = {
        "key_name": key_name,
        "persistence_state": 1,
        "data": "updated_data"
    }
    
    response = client.put("/api/v1/configs/string", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 1004  # 预期错误码：配置不存在

def test_delete_config(client):
    """测试删除配置"""
    key_name = generate_key()
    payload = {
        "key_name": key_name,
        "persistence_state": 1,
        "data": "to_be_deleted"
    }
    
    # 1. 创建
    client.post("/api/v1/configs/string", json=payload)
    
    # 2. 删除
    response = client.delete(f"/api/v1/configs/string?key_name={key_name}")
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 0
    
    # 3. 查询（应失败）
    response = client.get(f"/api/v1/configs/string?key_name={key_name}")
    data = response.json()
    assert data["errCode"] == 1004 # 预期错误码：配置不存在

def test_delete_non_existent_config(client):
    """测试删除不存在的配置"""
    key_name = generate_key()
    response = client.delete(f"/api/v1/configs/string?key_name={key_name}")
    assert response.status_code == 200
    data = response.json()
    assert data["errCode"] == 1004 # 预期错误码：配置不存在
