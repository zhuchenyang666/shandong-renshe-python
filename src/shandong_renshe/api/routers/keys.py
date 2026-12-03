"""卡商批次密钥路由。"""

from fastapi import APIRouter, Request, Response

from ...clients.platform import fetch_app_master_key
from ...models.business import AppMasterKeyRequest, AppMasterKeyResponse

router = APIRouter()


@router.post("/150-0254", response_model=AppMasterKeyResponse)
async def app_master_key(body: AppMasterKeyRequest, request: Request, response: Response) -> AppMasterKeyResponse:
    """取应用主控密钥。

    :param body: 卡商提交的完整 0254 业务体。
    :param request: 用于取得共享平台 HTTP 客户端的当前请求。
    :param response: 用于禁止缓存密钥回包的 HTTP 响应。
    :return: 已核验的卡管成功响应。
    """
    response.headers["Cache-Control"] = "no-store"
    return await fetch_app_master_key(body, request.app.state.platform_client)
