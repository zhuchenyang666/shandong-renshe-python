"""山东人社卡商适配服务入口。"""

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from shandong_renshe.api.routers.keys import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """管理共享平台连接池。

    :param app: 当前 FastAPI 应用。
    """
    async with httpx.AsyncClient(timeout=httpx.Timeout(30, connect=5), trust_env=False) as client:
        app.state.platform_client = client
        yield


app = FastAPI(lifespan=lifespan)
app.include_router(router, prefix="/api")


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    """返回脱敏校验错误，避免框架回显凭证和密钥数据。

    :param request: 当前 HTTP 请求。
    :param exc: 包含原始输入的校验异常。
    :return: 不含原始输入的错误响应。
    """
    return JSONResponse(status_code=422, content={"detail": "请求参数校验失败"})
