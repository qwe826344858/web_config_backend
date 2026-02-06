from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
import uvicorn
import os
import logging
from dotenv import load_dotenv
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


from routers import configs
from utils.redis_client import redis_client, get_redis
from utils.api_response import ok, fail
from config.settings import settings
import redis.asyncio as redis
import asyncio
from services.consistency_checker import perform_consistency_check

load_dotenv()

def _body_to_text(body_bytes: bytes) -> str:
    try:
        text = body_bytes.decode("utf-8", errors="replace")
    except Exception:
        return "<unavailable>"
    if len(text) > 4096:
        return text[:4096] + "...(truncated)"
    return text

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Connect to Redis
    try:
        await redis_client.connect()
    except Exception as e:
        print(f"Failed to connect to Redis: {e}")

    # Start consistency check background task
    async def periodic_consistency_check():
        while True:
            try:
                # Perform check without closing connections (as they are shared/managed by app)
                await perform_consistency_check(should_close_connections=False)
            except Exception as e:
                print(f"Error in periodic consistency check: {e}")
            
            # Wait for configured interval
            await asyncio.sleep(settings.CONSISTENCY_CHECK_INTERVAL_SECONDS)

    # Create background task
    task = asyncio.create_task(periodic_consistency_check())
    
    yield
    
    # Shutdown: Cancel background task
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass

    # Shutdown: Close Redis connection
    await redis_client.disconnect()

app = FastAPI(
    title=settings.APP_NAME,
    description="一个现代化的FastAPI网页后台项目",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"]
)

@app.middleware("http")
async def capture_request_body(request: Request, call_next):
    try:
        body_bytes = await request.body()
    except Exception:
        body_bytes = b""

    request.state.body_bytes = body_bytes

    async def receive():
        return {"type": "http.request", "body": body_bytes, "more_body": False}

    request._receive = receive
    return await call_next(request)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    body_bytes = getattr(request.state, "body_bytes", b"")
    body_text = _body_to_text(body_bytes)
    print(
        f"ERROR {request.method} {request.url.path} "
        f"query={dict(request.query_params)} body={body_text} exc={repr(exc)}"
    )
    return JSONResponse(
        status_code=200,
        content=fail(9999, "服务内部错误")
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    body_bytes = getattr(request.state, "body_bytes", b"")
    body_text = _body_to_text(body_bytes)
    print(
        f"HTTP_ERROR {request.method} {request.url.path} status={exc.status_code} "
        f"query={dict(request.query_params)} body={body_text} detail={exc.detail}"
    )

    if isinstance(exc.detail, dict) and "errCode" in exc.detail and "errMsg" in exc.detail and "data" in exc.detail:
        return JSONResponse(
            status_code=200,
            content=exc.detail,
            headers=exc.headers,
        )

    err_msg = exc.detail if isinstance(exc.detail, str) else str(exc.detail)
    err_code = 9000 + int(exc.status_code)
    return JSONResponse(
        status_code=200,
        content=fail(err_code, err_msg),
        headers=exc.headers,
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    body_bytes = getattr(request.state, "body_bytes", b"")
    body_text = _body_to_text(body_bytes)
    print(
        f"VALIDATION_ERROR {request.method} {request.url.path} status=422 "
        f"query={dict(request.query_params)} body={body_text} errors={exc.errors()}"
    )
    return JSONResponse(
        status_code=200,
        content=fail(1000, "参数校验失败", {"errors": exc.errors()}),
    )

@app.get("/")
async def root():
    return {"message": "欢迎使用FastAPI网页后台项目", "version": "1.0.0"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": "FastAPI Web Backend"}

@app.get("/ui")
async def ui():
    return RedirectResponse(url="/ui/create", status_code=307)

@app.get("/ui/create")
async def ui_create():
    return FileResponse(STATIC_DIR / "create.html")

@app.get("/ui/query")
async def ui_query():
    return FileResponse(STATIC_DIR / "query.html")

@app.get("/ui/list")
async def ui_list():
    return FileResponse(STATIC_DIR / "list.html")

@app.get("/redis-test")
async def redis_test(redis: redis.Redis = Depends(get_redis)):
    try:
        await redis.set("test_key", "Hello Redis!")
        value = await redis.get("test_key")
        return ok({"redis_value": value})
    except Exception as e:
        return fail(2003, f"Redis操作失败: {e}")

@app.get("/redis-ops-test")
async def redis_ops_test():
    """Test all implemented Redis operations"""
    results = {}
    try:
        # 1. String
        await redis_client.set_value("test:str", "test_value")
        results["string_get"] = await redis_client.get_value("test:str")
        
        # 2. List
        await redis_client.delete("test:list")
        await redis_client.lpush("test:list", "v1", "v2")
        await redis_client.rpush("test:list", "v3")
        results["list_range"] = await redis_client.lrange("test:list")
        
        # 3. Hash
        await redis_client.hset("test:hash", mapping={"f1": "v1", "f2": "v2"})
        results["hash_all"] = await redis_client.hgetall("test:hash")
        
        # 4. Set
        await redis_client.delete("test:set")
        await redis_client.sadd("test:set", "m1", "m2", "m1")
        results["set_members"] = list(await redis_client.smembers("test:set"))
        
        # 5. ZSet
        await redis_client.delete("test:zset")
        await redis_client.zadd("test:zset", {"m1": 10.5, "m2": 5.0})
        results["zset_range"] = await redis_client.zrange("test:zset", 0, -1, withscores=True)
        
        # Cleanup
        await redis_client.delete("test:str", "test:list", "test:hash", "test:set", "test:zset")
        
        return ok({"results": results})
    except Exception as e:
        return fail(2003, f"Redis操作失败: {e}")

# app.include_router(users.router, prefix="/api/v1/users", tags=["users"])
# app.include_router(items.router, prefix="/api/v1/items", tags=["items"])
app.include_router(configs.router, prefix="/api/v1/configs", tags=["configs"])

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    host = os.getenv("HOST", "0.0.0.0")
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=settings.DEBUG,
        log_level="info"
    )
