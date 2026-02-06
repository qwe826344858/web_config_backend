from fastapi import APIRouter, Request, Depends
from schemas.config import ConfigCreateRequest
from utils.api_response import ok, fail
from utils.redis_client import redis_client
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, update, func
from utils.database import get_db
from models.redis_sync import RedisSyncData
import hashlib
from config.settings import settings

router = APIRouter()


def _body_to_text(body_bytes: bytes) -> str:
    try:
        text = body_bytes.decode("utf-8", errors="replace")
    except Exception:
        return "<unavailable>"
    if len(text) > 4096:
        return text[:4096] + "...(truncated)"
    return text


def _log_business_error(request: Request, resp: dict) -> None:
    body_bytes = getattr(request.state, "body_bytes", b"")
    body_text = _body_to_text(body_bytes)
    print(
        f"BUSINESS_ERROR {request.method} {request.url.path} "
        f"query={dict(request.query_params)} body={body_text} "
        f"errCode={resp.get('errCode')} errMsg={resp.get('errMsg')}"
    )


def _calculate_hash(content: str) -> str:
    """Calculate MD5 hash of content"""
    return hashlib.md5(content.encode("utf-8")).hexdigest()


@router.post("/string", response_model=dict, status_code=200)
async def create_string_config(
    payload: ConfigCreateRequest, 
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    prefix = settings.CONFIG_PREFIX
    if not payload.key_name:
        resp = fail(1001, "key_name不能为空")
        _log_business_error(request, resp)
        return resp

    key = prefix + payload.key_name

    try:
        exists = await redis_client.exists(key)
    except Exception as e:
        resp = fail(2001, f"Redis连接不可用: {e}")
        _log_business_error(request, resp)
        return resp

    if exists:
        resp = fail(1002, "配置已存在")
        _log_business_error(request, resp)
        return resp
    
    # 1. Save to Database first
    try:
        hash_value = _calculate_hash(payload.data)
        db_item = RedisSyncData(
            redis_key=key,
            content=payload.data,
            hash_value=hash_value
        )
        db.add(db_item)
        await db.commit()
        await db.refresh(db_item)
    except Exception as e:
        await db.rollback()
        resp = fail(2005, f"数据库写入失败: {e}")
        _log_business_error(request, resp)
        return resp

    # 2. Save to Redis
    if payload.persistence_state == 1:
        try:
            await redis_client.set_value(key, payload.data)
        except Exception as e:
            # Rollback DB if Redis fails? 
            # Ideally yes, but here we just report failure. 
            # Depending on consistency requirements, we might want to delete from DB.
            # For now, following simple logic: if Redis fails, return error.
            resp = fail(2002, f"Redis写入失败: {e}")
            _log_business_error(request, resp)
            return resp
        ttl: int | None = None
    else:
        if not payload.timeout_time or payload.timeout_time <= 0:
            resp = fail(1003, "timeout_time必须为正整数")
            _log_business_error(request, resp)
            return resp
        try:
            await redis_client.set_value(key, payload.data, ex=payload.timeout_time)
        except Exception as e:
            resp = fail(2002, f"Redis写入失败: {e}")
            _log_business_error(request, resp)
            return resp
        ttl = payload.timeout_time

    return ok({"message": "配置创建成功", "key": key, "persist": payload.persistence_state == 1, "ttl": ttl})


@router.put("/string", response_model=dict, status_code=200)
async def update_string_config(
    payload: ConfigCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Update existing config"""
    prefix = settings.CONFIG_PREFIX
    if not payload.key_name:
        resp = fail(1001, "key_name不能为空")
        _log_business_error(request, resp)
        return resp

    key = prefix + payload.key_name

    # 1. Query Key and Check existence
    try:
        exists = await redis_client.exists(key)
    except Exception as e:
        resp = fail(2001, f"Redis连接不可用: {e}")
        _log_business_error(request, resp)
        return resp

    if not exists:
        resp = fail(1004, "配置不存在")
        _log_business_error(request, resp)
        return resp

    # 2. Update Database
    try:
        hash_value = _calculate_hash(payload.data)
        
        # Check if record exists in DB
        result = await db.execute(select(RedisSyncData).where(RedisSyncData.redis_key == key))
        db_item = result.scalar_one_or_none()
        
        if db_item:
            db_item.content = payload.data
            db_item.hash_value = hash_value
        else:
            # If not in DB but in Redis (inconsistent state), create it
            db_item = RedisSyncData(
                redis_key=key,
                content=payload.data,
                hash_value=hash_value
            )
            db.add(db_item)
            
        await db.commit()
    except Exception as e:
        await db.rollback()
        resp = fail(2005, f"数据库更新失败: {e}")
        _log_business_error(request, resp)
        return resp

    # 3. Update Redis
    if payload.persistence_state == 1:
        try:
            await redis_client.set_value(key, payload.data)
        except Exception as e:
            resp = fail(2002, f"Redis写入失败: {e}")
            _log_business_error(request, resp)
            return resp
        ttl: int | None = None
    else:
        if not payload.timeout_time or payload.timeout_time <= 0:
            resp = fail(1003, "timeout_time必须为正整数")
            _log_business_error(request, resp)
            return resp

        try:
            await redis_client.set_value(key, payload.data, ex=payload.timeout_time)
        except Exception as e:
            resp = fail(2002, f"Redis写入失败: {e}")
            _log_business_error(request, resp)
            return resp
        ttl = payload.timeout_time

    return ok({
        "key": key,
        "persist": payload.persistence_state == 1,
        "ttl": ttl
    })


@router.put("/string", response_model=dict, status_code=200)
async def update_string_config(
    payload: ConfigCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    更新配置
    支持修改: persistence_state, timeout_time, data
    """
    prefix = settings.CONFIG_PREFIX
    if not payload.key_name:
        resp = fail(1001, "key_name不能为空")
        _log_business_error(request, resp)
        return resp

    key = prefix + payload.key_name

    # 1. Check existence in Redis (and preferably DB)
    try:
        exists = await redis_client.exists(key)
    except Exception as e:
        resp = fail(2001, f"Redis连接不可用: {e}")
        _log_business_error(request, resp)
        return resp

    if not exists:
        # Check DB to be sure? Or just rely on Redis as the source of truth for "active" configs?
        # If it's not in Redis, we can't update it "in place" in Redis context usually, 
        # but here we treat it as "Modify existing". If it's gone, return error.
        resp = fail(1004, "配置不存在")
        _log_business_error(request, resp)
        return resp

    # 2. Update Database
    try:
        hash_value = _calculate_hash(payload.data)
        # Check if record exists in DB
        stmt = select(RedisSyncData).where(RedisSyncData.redis_key == key)
        result = await db.execute(stmt)
        db_item = result.scalar_one_or_none()

        if db_item:
            db_item.content = payload.data
            db_item.hash_value = hash_value
            # We don't store persistence state/TTL in DB currently, only content.
        else:
            # If not in DB but in Redis (inconsistent state), create it.
            db_item = RedisSyncData(
                redis_key=key,
                content=payload.data,
                hash_value=hash_value
            )
            db.add(db_item)
        
        await db.commit()
    except Exception as e:
        await db.rollback()
        resp = fail(2005, f"数据库更新失败: {e}")
        _log_business_error(request, resp)
        return resp

    # 3. Update Redis
    if payload.persistence_state == 1:
        try:
            # Set without TTL (persist)
            await redis_client.set_value(key, payload.data)
            # Ensure TTL is removed if it had one
            await redis_client.persist(key)
        except Exception as e:
            resp = fail(2002, f"Redis更新失败: {e}")
            _log_business_error(request, resp)
            return resp
        ttl: int | None = None
    else:
        if not payload.timeout_time or payload.timeout_time <= 0:
            resp = fail(1003, "timeout_time必须为正整数")
            _log_business_error(request, resp)
            return resp
        
        try:
            await redis_client.set_value(key, payload.data, ex=payload.timeout_time)
        except Exception as e:
            resp = fail(2002, f"Redis更新失败: {e}")
            _log_business_error(request, resp)
            return resp
        ttl = payload.timeout_time

    return ok({
        "key": key,
        "persist": payload.persistence_state == 1,
        "ttl": ttl,
        "message": "更新成功"
    })


@router.get("/string", response_model=dict, status_code=200)
async def query_string_config(request: Request, key_name: str | None = None):
    prefix = settings.CONFIG_PREFIX
    if not key_name or not key_name.strip():
        resp = fail(1001, "key_name不能为空")
        _log_business_error(request, resp)
        return resp

    key_name = key_name.strip()
    key = prefix + key_name

    try:
        exists = await redis_client.exists(key)
    except Exception as e:
        resp = fail(2001, f"Redis连接不可用: {e}")
        _log_business_error(request, resp)
        return resp

    if not exists:
        resp = fail(1004, "配置不存在")
        _log_business_error(request, resp)
        return resp

    try:
        value = await redis_client.get_value(key)
        ttl = await redis_client.ttl(key)
    except Exception as e:
        resp = fail(2003, f"Redis读取失败: {e}")
        _log_business_error(request, resp)
        return resp

    persist = ttl == -1
    return ok({"key_name": key_name, "key": key, "data": value, "ttl": ttl, "persist": persist})


@router.delete("/string", response_model=dict, status_code=200)
async def delete_string_config(
    request: Request, 
    key_name: str | None = None,
    db: AsyncSession = Depends(get_db)
):
    prefix = settings.CONFIG_PREFIX
    if not key_name or not key_name.strip():
        resp = fail(1001, "key_name不能为空")
        _log_business_error(request, resp)
        return resp

    key_name = key_name.strip()
    key = prefix + key_name

    try:
        exists = await redis_client.exists(key)
    except Exception as e:
        resp = fail(2001, f"Redis连接不可用: {e}")
        _log_business_error(request, resp)
        return resp

    if not exists:
        resp = fail(1004, "配置不存在")
        _log_business_error(request, resp)
        return resp

    # 1. Delete from Database first
    try:
        await db.execute(delete(RedisSyncData).where(RedisSyncData.redis_key == key))
        await db.commit()
    except Exception as e:
        await db.rollback()
        resp = fail(2006, f"数据库删除失败: {e}")
        _log_business_error(request, resp)
        return resp

    # 2. Delete from Redis
    try:
        await redis_client.delete(key)
    except Exception as e:
        resp = fail(2004, f"Redis删除失败: {e}")
        _log_business_error(request, resp)
        return resp

    return ok({"message": "配置删除成功", "key_name": key_name, "key": key})


@router.get("/list", response_model=dict, status_code=200)
async def list_and_verify_configs(
    request: Request,
    page: int = 1,
    page_size: int = 10,
    keyword: str | None = None,
    db: AsyncSession = Depends(get_db)
):
    """
    分页查询数据库中的配置，并与 Redis 进行一致性校验
    """
    if page < 1:
        page = 1
    if page_size < 1:
        page_size = 10
    if page_size > 100:
        page_size = 100

    query = select(RedisSyncData)
    count_query = select(func.count()).select_from(RedisSyncData)

    if keyword:
        # 模糊查询
        search_filter = RedisSyncData.redis_key.like(f"%{keyword}%")
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)

    # 获取总数
    total_res = await db.execute(count_query)
    total = total_res.scalar_one()

    # 获取分页数据
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    items = result.scalars().all()

    data_list = []
    for item in items:
        # Verify with Redis
        redis_val = None
        redis_hash = None
        status = "consistent"
        
        try:
            # Check existence and value
            if not await redis_client.exists(item.redis_key):
                status = "redis_missing"
            else:
                redis_val = await redis_client.get_value(item.redis_key)
                if redis_val is None:
                     status = "redis_missing"
                else:
                    redis_hash = _calculate_hash(redis_val)
                    
                    if redis_hash != item.hash_value:
                        status = "hash_mismatch"
                    elif redis_val != item.content:
                        status = "content_mismatch" 
        except Exception as e:
            status = f"error: {str(e)}"

        data_list.append({
            "id": item.id,
            "redis_key": item.redis_key[len(settings.CONFIG_PREFIX):] if item.redis_key.startswith(settings.CONFIG_PREFIX) else item.redis_key,
            "content": item.content,
            "hash_value": item.hash_value,
            "update_time": item.update_time.isoformat() if item.update_time else None,
            "verification": {
                "status": status,
                "redis_content": redis_val,
                "redis_hash": redis_hash
            }
        })

    return ok({
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": data_list
    })
