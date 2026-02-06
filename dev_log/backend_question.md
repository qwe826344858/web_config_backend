# 后端开发与运行问题记录

## 2026-02-04

### 1. `RuntimeError: Event loop is closed`

- **问题描述**: 
  在运行 `script/sync_check.py` 脚本结束时，控制台抛出 `RuntimeError: Event loop is closed` 异常。
- **原因分析**: 
  脚本使用了 `aiomysql` (通过 SQLAlchemy 异步引擎)。当 `asyncio.run(main())` 结束并关闭事件循环时，`aiomysql` 的连接池清理工作仍在尝试进行（例如 `__del__` 析构函数中尝试关闭连接），但此时 Event Loop 已经关闭，导致无法执行异步清理操作。
- **解决方式**: 
  在脚本的 `finally` 块中显式执行资源清理：
  1. 调用 `await engine.dispose()` 主动关闭数据库引擎。
  2. 调用 `gc.collect()` 强制回收资源。
  3. 增加 `await asyncio.sleep(0.2)` 给底层连接关闭留出缓冲时间。

### 2. 控制台 SQL 日志过多

- **问题描述**: 
  运行一致性检查脚本时，控制台输出了大量 SQL 执行日志（`SELECT ...`），导致关键的业务日志（如“一致性检查通过”）被淹没。
- **原因分析**: 
  `config/settings.py` 中的 `DEBUG` 默认为 `True`，导致 SQLAlchemy 的 `create_async_engine` 初始化时开启了 `echo=True`。
- **解决方式**: 
  1. 在 `script/sync_check.py` 引入 `settings` 后，立即强制设置 `settings.DEBUG = False`。
  2. 后续将 `config/settings.py` 中的默认 `DEBUG` 值调整为 `False`。

### 3. `Address already in use` (端口冲突)

- **问题描述**: 
  尝试启动 Uvicorn 服务时失败，提示端口 8000 被占用。
- **原因分析**: 
  之前的服务进程没有正常退出，或者在后台残留了 Python 进程（PID 30571, 30577）。
- **解决方式**: 
  1. 使用 `lsof -i :8000` 查找占用端口的进程 PID。
  2. 使用 `kill -9 <PID>` 强制终止旧进程。

### 4. `AttributeError: module pytest has no attribute time`

- **问题描述**: 
  运行 `pytest test_case/test_consistency_check.py` 时报错。
- **原因分析**: 
  测试代码中错误地使用了 `pytest.time.time()`，混淆了 `pytest` 模块和 Python 标准库 `time` 模块。
- **解决方式**: 
  导入标准 `time` 模块，并修正调用为 `time.time()`。

### 5. 并发一致性检查风险

- **问题描述**: 
  如果是多实例部署，或者定时任务间隔小于执行时间，可能会导致多个检查任务同时运行，增加数据库压力。
- **原因分析**: 
  原设计缺乏互斥机制。
- **解决方式**: 
  引入 Redis 分布式锁 (`CONSISTENCY_CHECK_LOCK`)，在执行检查前尝试 `SET nx ex`，确保同一时刻只有一个任务在运行。
