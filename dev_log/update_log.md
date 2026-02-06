# 更新日志

## 2026-02-04: Redis-MySQL 数据一致性检查与后台任务机制更新

### 1. 核心变更摘要
本次更新主要引入了**数据一致性保障机制**，通过后台定时任务周期性比对 MySQL 持久化数据与 Redis 缓存数据，确保系统数据的完整性。同时重构了任务调度逻辑，支持分布式锁和参数配置化。

### 2. 详细逻辑分析

#### 2.1 架构设计
- **服务层解耦**: 将一致性检查的核心逻辑封装在 `services.consistency_checker.perform_consistency_check` 中，实现了业务逻辑与调用入口（API Server / 脚本）的解耦。
- **双模式运行**:
  - **后台驻守模式**: 集成在 FastAPI `lifespan` 生命周期中，随服务启动，低开销运行。
  - **独立脚本模式**: 提供 `script/sync_check.py`，用于运维手动触发或 CI/CD 流程集成。

#### 2.2 一致性检查流程
1. **分布式锁抢占**: 
   - 使用 Redis `SET nx ex` 实现分布式锁（Key: `CONSISTENCY_CHECK_LOCK`）。
   - 默认锁过期时间 1 小时，防止死锁。
   - 确保多实例部署时，同一时间只有一个节点执行检查任务。
2. **全量比对**:
   - 从 MySQL `redis_sync_data` 表加载所有配置记录。
   - 遍历记录，从 Redis 获取对应 Key 的实时 Value。
3. **哈希校验**:
   - 计算 Redis Value 的 MD5 哈希值。
   - 与数据库中存储的 `hash_value` 进行比对。
   - **异常捕获**:
     - Key 丢失 (In DB but not in Redis)。
     - 内容不一致 (Hash Mismatch)。
4. **日志审计**: 仅在发现不一致时输出 `WARNING` 级别日志，正常情况保持静默（`INFO/DEBUG`），减少日志噪音。

#### 2.3 配置化管理
相关参数已移至 `config/settings.py` 统一维护：
- `CONSISTENCY_CHECK_LOCK_KEY`: 锁名称 (默认: `CONSISTENCY_CHECK_LOCK`)
- `CONSISTENCY_CHECK_INTERVAL_SECONDS`: 检查周期 (默认: 1800s / 30分钟)

### 3. 文件变更列表

#### 新增文件
- `services/consistency_checker.py`: 核心业务逻辑实现。
- `test_case/test_consistency_check.py`: 针对一致性逻辑和锁机制的单元测试。
- `dev_log/update_log.md`: 本更新日志。

#### 修改文件
- `main.py`: 
  - 引入 `lifespan` 上下文管理器。
  - 注册后台异步定时任务。
  - 增加全局日志配置。
- `config/settings.py`: 新增一致性检查相关配置项。
- `script/sync_check.py`: 重构为调用 Service 层接口，移除冗余逻辑，优化数据库连接释放。
- `README.md`: 补充“定时任务与一致性检查”章节说明。

### 4. 测试验证
- **单元测试**: `pytest test_case/test_consistency_check.py` 通过，覆盖了数据不一致告警和锁互斥场景。
- **集成测试**: 服务启动后自动触发首次检查，日志显示 `Consistency check passed`。
- **手动脚本**: 运行 `python script/sync_check.py` 成功执行并正常退出。
