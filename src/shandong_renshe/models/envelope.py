"""平台信封：请求头与响应头。

来源：《卡商与数据共享平台数据交换技术规范 V0.5》3.1 节。

"""

import re
from pydantic import Field

from .enums import ApiCode, ResStatus
from .esb import EsbModel, build_req_id, format_req_time

# req_id 20位数字 req_time 17位数字 忽略严格的日期校验
SERVICE_REQ_ID_RE = re.compile(r"^[0-9]{20}$")
SERVICE_TIME_RE = re.compile(r"^[0-9]{17}$")
# E+XXX+YYYY` 第 1 位固定为：`E 第 2-4 位为应用系统的三位数简写 第 5-7 位为序列号取值 001-999
BUS_ERROR_CODE_RE = re.compile(r"E[0-9]{6}") # 业务响应状态：00 表示成功，否则为异常码。

class RequestHeader(EsbModel):
    """V1.1 外部门系统请求头。"""

    licenseKey: str = Field(..., min_length=36, max_length=36, repr=False, description="平台分配给调用方的授权码")
    appCode: str = Field(..., min_length=12, max_length=12, description="服务调用方应用编码")
    apiCode: ApiCode = Field(..., description="平台服务接口编号")
    serviceReqId: str = Field(..., pattern=SERVICE_REQ_ID_RE.pattern, description="调用方生成的 20 位请求流水号")
    serviceReqTime: str = Field(..., pattern=SERVICE_TIME_RE.pattern, description="业务请求时间，格式为 yyyyMMddHHmmssSSS")
    signature: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$", description="报文的 SM3 十六进制摘要")


class ResponseHeader(RequestHeader):
    """V1.1 外部门系统响应头，含原请求标识和平台处理结果。"""

    serviceResId: str = Field(..., pattern=SERVICE_REQ_ID_RE.pattern, description="服务提供方生成的 20 位响应流水号")
    serviceResTime: str = Field(..., pattern=SERVICE_TIME_RE.pattern, description="业务响应时间，格式为 yyyyMMddHHmmssSSS")
    resStatus: ResStatus = Field(..., description="平台调用状态，00 成功，99 错误")
    resMessage: str | None = Field(default=None, max_length=50, description="平台调用结果说明")
    busResStatus: str = Field(..., pattern=rf"^(00|{BUS_ERROR_CODE_RE.pattern})$", description="业务响应状态，00 成功，否则为 E 加六位数字")
    busResMessage: str | None = Field(default=None, max_length=100, description="业务处理结果说明")


if __name__ == '__main__':
    # 测试20位流水单号
    print(build_req_id())
