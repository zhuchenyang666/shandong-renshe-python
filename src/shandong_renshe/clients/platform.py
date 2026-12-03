"""150-0254 的 V1.1 外部系统调用。"""

import base64
import hmac
import os

import httpx
from cryptokit import Direction, SM4Crypto, sm3
from fastapi import HTTPException

from ..models.business import AppMasterKeyRequest, AppMasterKeyResponse
from ..models.enums import ApiCode, ErrorFlag
from ..models.envelope import RequestHeader, ResponseHeader
from ..models.esb import build_req_id, format_req_time


def parse_hsmout(value: str | None) -> None:
    """按其他卡商回包暂定识别 HSM 帧，保留原始出参供卡商处理。

    :param value: 十六进制出参，允许字节间含空格。
    """
    try:
        frame = bytes.fromhex(value or "")
    except ValueError:
        frame = b""
    if len(frame) < 2:
        raise HTTPException(502, "HSM 回包为空或格式错误")
    if frame[0] == 0x45:
        if frame[-1] == 0x52:
            raise HTTPException(502, "HSM 0x52：次主密钥读取失败")
        raise HTTPException(502, "HSM 返回错误帧")
    if frame[0] != 0x41:
        raise HTTPException(502, "未知 HSM 回包类型")


async def fetch_app_master_key(body: AppMasterKeyRequest, client: httpx.AsyncClient) -> AppMasterKeyResponse:
    """加密并提交 0254 请求，逐层核验响应。

    :param body: 已校验的卡商业务参数。
    :param client: 用于向共享平台发起 POST 的 HTTP 客户端。
    :return: 含原始 HSM 成功帧的卡管响应。
    """
    try:
        url = httpx.URL(os.environ["SD_RENSHE_BASE_URL"])
        if url.scheme not in {"https", "http"} or not url.host:
            raise ValueError("平台地址无效")
        key = base64.b64decode(os.environ["SD_RENSHE_SM4_KEY_B64"], validate=True)
        if len(key) != 16:
            raise ValueError("通讯密钥长度错误")
        header = RequestHeader(
            licenseKey=os.environ["SD_RENSHE_LICENSE_KEY"], appCode=os.environ["SD_RENSHE_APP_CODE"],
            apiCode=ApiCode.APP_MASTER_KEY, serviceReqId=build_req_id(), serviceReqTime=format_req_time(),
        )
    except (KeyError, ValueError, OSError, OverflowError):
        raise HTTPException(503, "平台配置或请求流水不可用") from None

    cipher = SM4Crypto(key)
    encrypted = cipher.ecb(Direction.ENCRYPT, body.model_dump_json().encode("utf-8"))
    ciphertext = base64.b64encode(encrypted).decode("ascii")
    prefix = header.licenseKey + header.appCode + header.apiCode
    signed = prefix + header.serviceReqId + header.serviceReqTime + ciphertext
    headers = header.model_dump(mode="json", exclude_none=True)
    headers["signature"] = sm3(signed.encode("utf-8")).hex()
    headers["Content-Type"] = "text/plain; charset=UTF-8"
    try:
        response = await client.post(url.join("/tyzc-share-backend/invokeService"),
                                     headers=headers, content=ciphertext)
    except httpx.TimeoutException:
        raise HTTPException(504, "共享平台请求超时") from None
    except (httpx.HTTPError, UnicodeError):
        raise HTTPException(502, "共享平台连接失败") from None
    if response.status_code != 200:
        raise HTTPException(502, f"平台 HTTP 状态 {response.status_code}")
    if response.headers.get("resStatus") != "00":
        raise HTTPException(502, "平台受理失败或缺少受理状态")
    if response.headers.get("busResStatus") != "00":
        raise HTTPException(502, "平台业务失败或缺少业务状态")

    try:
        reply = ResponseHeader.model_validate({
            name: response.headers[name] for name in ResponseHeader.model_fields if name in response.headers
        })
        raw = response.content.decode("ascii")
    except ValueError:
        raise HTTPException(502, "平台成功响应头或密文格式错误") from None
    if any(getattr(reply, name) != getattr(header, name)
           for name in ("licenseKey", "appCode", "apiCode", "serviceReqId", "serviceReqTime")):
        raise HTTPException(502, "平台响应与请求不匹配")
    # 暂定成功回包必须有正确签名。平台错误响应只报告失败。
    digest = sm3((prefix + reply.serviceResId + reply.serviceResTime + raw).encode("utf-8")).hex()
    if not reply.signature or not hmac.compare_digest(reply.signature.lower(), digest):
        raise HTTPException(502, "平台响应缺签名或验签失败")
    try:
        encrypted = base64.b64decode(raw, validate=True)
        plaintext = cipher.ecb(Direction.DECRYPT, encrypted)
        result = AppMasterKeyResponse.model_validate_json(plaintext)
    except ValueError:
        raise HTTPException(502, "平台密文或卡管响应格式错误") from None
    if result.errflag != ErrorFlag.OK:
        raise HTTPException(502, "卡管取应用主控密钥失败")
    parse_hsmout(result.hsmout)
    return result
