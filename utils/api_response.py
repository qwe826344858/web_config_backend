from typing import Any, Dict, Optional


def ok(data: Optional[Any] = None) -> Dict[str, Any]:
    return {"errCode": 0, "errMsg": "", "data": {} if data is None else data}


def fail(err_code: int, err_msg: str, data: Optional[Any] = None) -> Dict[str, Any]:
    return {"errCode": err_code, "errMsg": err_msg, "data": {} if data is None else data}

