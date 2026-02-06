# Web Config Backend (配置中心后台)

本项目是一个基于 FastAPI 的现代化配置管理后台系统，提供高性能的配置读写能力，并设计了 Redis 到 MySQL 的数据同步机制以保障数据持久化和审计需求。

## 核心功能

### 1. 配置管理服务
提供基于 HTTP 的 RESTful API，支持配置的增删改查操作。
- **高性能读写**: 优先使用 Redis 作为主存储，确保极低的延迟。
- **灵活的过期策略**: 支持设置配置项的 TTL (Time To Live) 或永久存储。
- **命名空间管理**: 自动管理 Key 前缀 (`CONFIG_CENTER_STRING_`)，避免 Key 冲突。

### 2. 数据一致性与持久化 (设计中)
为了防止 Redis 数据丢失并提供数据审计能力，系统设计了 Redis 到 MySQL 的同步链路。
- **双写/同步机制**: 关键配置数据在写入 Redis 的同时，会异步/同步记录到 MySQL 数据库中。
- **一致性校验**: 数据库表中包含 `hash_value` 字段，用于比对 Redis 与 MySQL 中数据的一致性。
- **数据模型**: 使用 `redis_sync_data` 表存储全量配置快照。

### 3. 企业级特性
- **统一响应格式**: 所有 API 返回标准化的 JSON 结构 (`code`, `message`, `data`)。
- **全局异常处理**: 捕获系统级和业务级异常，防止堆栈信息泄露，并记录详细的错误日志。
- **请求审计**: 中间件层自动捕获请求 Body，便于故障排查和审计。

## 技术栈

- **Web 框架**: FastAPI (Python 3.10+)
- **缓存/主存**: Redis (Asyncio)
- **数据库**: MySQL 8.0 (SQLAlchemy + aiomysql 异步驱动)
- **数据验证**: Pydantic v2
- **部署**: Docker / Docker Compose

## 系统流程设计

### 1. 配置写入链路
```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI Server
    participant Redis
    participant MySQL

    Client->>API: POST /config/string (key, value, ttl)
    API->>API: 参数校验 & 生成 Key
    API->>Redis: EXISTS key
    alt Key 已存在
        API-->>Client: 返回错误 (配置已存在)
    else Key 不存在
        API->>Redis: SET key value (EX ttl)
        Note right of API: 下一步为数据同步流程
        API->>MySQL: INSERT into redis_sync_data
        API-->>Client: 返回成功
    end
```

### 2. 配置更新链路
```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI Server
    participant Redis
    participant MySQL

    Client->>API: PUT /config/string (key, value, ttl, persist)
    API->>API: 参数校验 & 生成 Key
    API->>Redis: EXISTS key
    alt Key 不存在
        API-->>Client: 返回错误 (配置不存在)
    else Key 存在
        API->>MySQL: UPDATE redis_sync_data
        API->>Redis: SET key value (EX ttl or PERSIST)
        API-->>Client: 返回成功
    end
```

### 3. 配置读取链路
```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI Server
    participant Redis

    Client->>API: GET /config/string?key_name=xxx
    API->>Redis: EXISTS key
    alt Key 不存在
        API-->>Client: 返回错误 (配置不存在)
    else Key 存在
        API->>Redis: GET key & TTL key
        API-->>Client: 返回配置数据 & 过期时间
    end
```

### 4. 定时任务与一致性检查
系统内置了后台任务，定期检查 Redis 与 MySQL 数据的一致性。

- **检查机制**:
  - 每隔一定时间（默认30分钟），后台任务会自动启动。
  - 使用 Redis 分布式锁 (`CONSISTENCY_CHECK_LOCK`) 防止多实例并发执行。
  - 遍历 `redis_sync_data` 表中的所有记录，获取 Redis 中对应的 Key。
  - 计算 Redis 值的 MD5 哈希并与数据库中的 `hash_value` 比对。
  - 发现不一致（Hash 不匹配或 Redis 中 Key 丢失）时，会记录 `WARNING` 级别日志。

- **配置项** (在 `.env` 或 `config/settings.py` 中设置):
  - `CONSISTENCY_CHECK_INTERVAL_SECONDS`: 检查间隔时间（秒），默认 1800 (30分钟)。
  - `CONSISTENCY_CHECK_LOCK_KEY`: 分布式锁 Key 名称，默认 `CONSISTENCY_CHECK_LOCK`。

- **手动执行**:
  也可以通过脚本手动触发一次性检查：
  ```bash
  python script/sync_check.py
  ```

## 数据库设计

### Redis Sync Table (`redis_sync_data`)
用于存储 Redis 数据的持久化备份。

| 字段名 | 类型 | 说明 |
| :--- | :--- | :--- |
| `id` | Integer | 主键 ID (自增) |
| `redis_key` | Varchar(255) | Redis 完整 Key (唯一索引) |
| `content` | Text | 配置内容 |
| `hash_value` | Varchar(64) | 内容哈希值 (用于一致性比对) |
| `update_time` | DateTime | 最后更新时间 |

## 快速开始

### 1. 环境准备
确保本地或服务器已安装 Python 3.10+, Redis 和 MySQL。

### 2. 安装依赖
```bash
pip install -r requirements.txt
```

### 3. 配置环境
修改 `.env` 文件，配置 Redis 和 MySQL 连接信息：
```ini
# Redis Config
REDIS_HOST=39.108.212.56
REDIS_PORT=6379
...

# Mysql Config
MYSQL_HOST=47.107.241.253
MYSQL_PORT=3306
...
```

### 4. 初始化数据库
运行脚本创建数据表：
```bash
python create_tables.py
```

### 5. 启动服务
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```
或者使用 Docker Compose:
```bash
docker-compose up -d
```

## 项目结构

```
.
├── config/             # 全局配置 (Settings)
├── routers/            # API 路由定义 (configs.py)
├── models/             # SQLAlchemy ORM 模型 (redis_sync.py)
├── schemas/            # Pydantic 数据模型
├── utils/              # 工具类 (Redis 客户端, 响应封装)
├── static/             # 静态文件 (前端测试页面)
├── database.py         # 数据库连接组件
├── main.py             # 应用入口
├── test_case/          # 自动化测试用例
└── requirements.txt    # 项目依赖

## 自动化测试

本项目包含完整的自动化测试套件，用于验证配置管理接口的功能和稳定性。测试基于 `pytest` 和 `TestClient`，覆盖了正常的 CRUD 流程以及异常边界情况。

### 1. 测试环境准备
测试脚本会自动读取项目根目录下的 `.env` 配置连接 Redis 和 MySQL。请确保在运行测试前，开发环境的数据库连接正常。

### 2. 运行测试
在项目根目录下执行以下命令：

```bash
# 设置 PYTHONPATH 并运行测试
export PYTHONPATH=$PYTHONPATH:.
pytest test_case/
```

### 3. 测试覆盖范围
- **健康检查**: `/health` 接口可用性。
- **持久化配置**: 创建 `persistence_state=1` 的配置，验证 Redis 写入和 MySQL 同步。
- **TTL 配置**: 创建带过期时间的配置，验证 Redis TTL 设置，确保持久化标志为 False。
- **重复创建**: 验证创建已存在的 Key 时是否返回正确错误码 (1002)。
- **配置列表与搜索**:
  - 验证 `/list` 接口的分页、模糊搜索功能。
  - 验证 API 自动过滤 Key 前缀 (`CONFIG_CENTER_STRING_`) 的逻辑。
  - 验证数据一致性状态 (`consistent`, `redis_missing` 等) 的计算。
- **配置更新 (New)**:
  - 验证 `PUT` 接口修改配置内容。
  - 验证持久化状态切换（从持久化改为 TTL，或反之）。
  - 验证 TTL 更新逻辑。
- **前端交互验证**:
  - 模拟前端从列表页跳转到查询页的参数传递逻辑。
  - 验证 URL 参数 (`?key=xxx`) 的解析与自动查询。
- **异常处理**: 验证操作不存在的配置时是否返回正确错误码 (1004)。

### 4. 目录结构
```
test_case/
├── __init__.py
├── test_configs.py        # 核心 CRUD 测试
├── test_config_list.py    # 列表与搜索测试
├── test_config_update.py  # 更新功能测试
└── test_ui_interaction.py # 前端交互逻辑测试
```
```
