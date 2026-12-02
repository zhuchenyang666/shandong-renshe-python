"""平台信封：请求头与响应头。

来源：《卡商与数据共享平台数据交换技术规范 V0.5》3.1 节。

尚未确认的部分（不要在这里猜）：
- 请求报文顶层是 ``{"header": ..., "body": ...}`` 还是字段平铺——文档只描述了
  两段，没给完整 JSON；
- 加密后 body 是 dict 还是密文字符串。
因此本模块只定义 header 本身，不负责组装整包。组装逻辑留到契约确认后写。
"""

import re
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from .enums import ApiCode, ResStatus

# 服务流水号：3 位系统代码 + 8 位日期 + 9 位流水，共 20 位，全局不可重复。
SERVICE_REQ_ID_RE = re.compile(r"\d{3}\d{8}\d{9}")
# 业务时间：yyyyMMddHHmmssSSS，17 位，与平台时差不得超 5 分钟。
SERVICE_TIME_RE = re.compile(r"\d{17}")
# 业务响应状态：00 表示成功，否则为异常码。
# 异常码规则原文写 E+XXX+YYYY，但紧随其后的"第 5-7 位为序列号"和
# busResStatus 长度 7 都指向 E + 3 位系统码 + 3 位序列，即 7 位。
# 这里按 7 位实现，原文的 YYYY 视为笔误（已记入待确认清单）。
BUS_ERROR_CODE_RE = re.compile(r"E\d{6}")


def _to_str(value: object) -> object:
    """有些实现会把 errflag / resStatus 当数字返回，统一转成字符串再校验。"""

    if isinstance(value, bool):  # bool 是 int 子类，先挡掉
        raise ValueError("布尔值不能作为状态字段")
    if isinstance(value, int):
        return str(value)
    return value


def _to_status(value: object) -> object:
    """状态字段可能是数字（0 / 99），补足两位再按枚举校验。"""
    if isinstance(value, bool):
        raise ValueError("布尔值不能作为状态字段")
    if isinstance(value, int):
        return f"{value:02d}"
    return value


DigitString20 = Annotated[str, BeforeValidator(_to_str)]
DigitString17 = Annotated[str, BeforeValidator(_to_str)]
# 平台可能把状态码当数字返回（0 而不是 "00"），先补齐两位再按枚举校验。
ResStatusValue = Annotated[ResStatus, BeforeValidator(_to_status)]


class RequestHeader(BaseModel):
    """请求报文头。字段顺序与文档一致。"""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    license_key: str = Field(alias="licenseKey", min_length=1, max_length=36)
    app_code: str = Field(alias="appCode", min_length=1, max_length=12)
    api_code: ApiCode = Field(alias="apiCode")
    service_req_id: DigitString20 = Field(alias="serviceReqId")
    service_req_time: DigitString17 = Field(alias="serviceReqTime")
    # 数字签名：255 位。是否与数字信封内的签名重复，待信安确认。
    signature: str | None = Field(default=None, max_length=255)

    @field_validator("service_req_id")
    @classmethod
    def _check_req_id(cls, value: str) -> str:
        if not SERVICE_REQ_ID_RE.fullmatch(value):
            raise ValueError("serviceReqId 必须为 3 位系统码 + 8 位日期 + 9 位流水，共 20 位数字")
        return value

    @field_validator("service_req_time")
    @classmethod
    def _check_req_time(cls, value: str) -> str:
        if not SERVICE_TIME_RE.fullmatch(value):
            raise ValueError("serviceReqTime 必须为 17 位 yyyyMMddHHmmssSSS")
        return value


class ResponseHeader(BaseModel):
    """响应报文头。比请求多出服务方流水号、时间与两级状态。"""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    license_key: str = Field(alias="licenseKey", min_length=1, max_length=36)
    app_code: str = Field(alias="appCode", min_length=1, max_length=12)
    api_code: ApiCode = Field(alias="apiCode")
    service_req_id: DigitString20 = Field(alias="serviceReqId")
    service_req_time: DigitString17 = Field(alias="serviceReqTime")
    service_res_id: DigitString20 = Field(alias="serviceResId")
    service_res_time: DigitString17 = Field(alias="serviceResTime")
    res_status: ResStatusValue = Field(alias="resStatus")
    res_message: str | None = Field(default=None, alias="resMessage", max_length=50)
    bus_res_status: str = Field(alias="busResStatus")
    bus_res_message: str | None = Field(default=None, alias="busResMessage", max_length=100)
    signature: str | None = Field(default=None, max_length=255)

    @field_validator("bus_res_status", mode="before")
    @classmethod
    def _coerce_bus_status(cls, value: object) -> object:
        return _to_status(value)

    @field_validator("bus_res_status")
    @classmethod
    def _check_bus_status(cls, value: str) -> str:
        if value == ResStatus.OK:
            return value
        if not BUS_ERROR_CODE_RE.fullmatch(value):
            raise ValueError("busResStatus 应为 00 或 E+3 位系统码+3 位序列（共 7 位）")
        return value

    @property
    def call_ok(self) -> bool:
        """平台是否成功受理。注意不代表业务成功。"""
        return self.res_status is ResStatus.OK

    @property
    def business_ok(self) -> bool:
        """平台侧业务是否成功。仍需再查 body 里的 errflag。"""
        return self.bus_res_status == ResStatus.OK


def format_req_time(moment: datetime | None = None) -> str:
    """生成 17 位业务时间，精确到毫秒。"""
    now = moment or datetime.now()
    return f"{now:%Y%m%d%H%M%S}{now.microsecond // 1000:03d}"


def build_req_id(system_code: str, seq: int, moment: datetime | None = None) -> str:
    """生成 20 位服务流水号。

    system_code：平台分配的 3 位系统代码；
    seq：当日流水，0-999999999。无数据库时由进程内计数器保证唯一。
    """
    now = moment or datetime.now()
    if len(system_code) != 3 or not system_code.isdigit():
        raise ValueError("system_code 必须是 3 位数字")
    if not 0 <= seq <= 999_999_999:
        raise ValueError("seq 必须在 0-999999999 之间")
    return f"{system_code}{now:%Y%m%d}{seq:09d}"
