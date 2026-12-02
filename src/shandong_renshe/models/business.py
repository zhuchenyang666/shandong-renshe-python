"""五个接口的业务参数模型（平台层）。

这层是文档字段表的直接映射，字段名保持拼音原文，因为要原样进报文。
不对外暴露——对外 API 收什么、怎么命名是另一件事（对外契约尚未定稿）。

字段依据：主文档第三章。
"""


import base64
import binascii
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from .enums import City, ErrorFlag, KS

# 报盘文件解码后的上限。文档没写限制，这是自我保护值，可配置；超限直接拒绝。
MAX_BATCH_BYTES = 20 * 1024 * 1024

# 报盘文件名：≤100 字符，只允许常见安全字符。
# 文档未规定格式，这里按最小约束校验，具体命名规则待卡商确认。
FILE_NAME_PATTERN = r"^[0-9A-Za-z_.-]{1,100}$"


def _check_operator(value: str) -> str:
    """经办人规则：不得含空格；不得全为数字、英文字母或符号。

    允许纯中文姓名——文档禁止的是「全数字 / 全字母 / 全符号」，中文不在禁止之列。
    """

    if any(ch.isspace() for ch in value) or "\u3000" in value:
        raise ValueError("经办人不得包含空格")
    kinds: set[str] = set()
    for ch in value:
        if ch.isdigit():
            kinds.add("digit")
        elif "\u4e00" <= ch <= "\u9fff":
            kinds.add("cjk")
        elif ch.isascii() and ch.isalpha():
            kinds.add("ascii")
        else:
            kinds.add("other")
    for only, message in (
            ({"digit"}, "经办人不能全为数字"),
            ({"ascii"}, "经办人不能全为英文字母"),
            ({"other"}, "经办人不能全为符号"),
    ):
        if kinds and kinds <= only:
            raise ValueError(message)
    return value


def _coerce_error_flag(value: object) -> object:
    """有些实现会把 errflag 当数字返回，先统一成字符串再校验。"""
    if isinstance(value, bool):
        raise ValueError("errflag 不能是布尔值")
    return str(value) if isinstance(value, int) else value


Operator = Annotated[str, Field(min_length=1, max_length=50)]
DisplayName = Annotated[str, Field(min_length=1, max_length=100)]
ErrorFlagValue = Annotated[ErrorFlag, BeforeValidator(_coerce_error_flag)]


class CommonParams(BaseModel):
    """五个接口共有的前置参数。"""

    model_config = ConfigDict(extra="forbid")

    ssds: City = Field(description="所属地市，6 位行政区划代码")
    xtlb: str = Field(default="69", description="系统类别，固定 69")
    jbr: Operator = Field(description="经办人名称")
    ksbh: KS = Field(description="卡商编号，4 位")

    @field_validator("jbr")
    @classmethod
    def _validate_jbr(cls, value: str) -> str:
        return _check_operator(value)

    @field_validator("xtlb")
    @classmethod
    def _validate_xtlb(cls, value: str) -> str:
        if value != "69":
            raise ValueError("系统类别 xtlb 固定为 69")
        return value


class _KeyRequest(CommonParams):
    """0254 / 0255 的请求体。两个接口字段完全一致，只有取值不同。"""

    hsmin: str = Field(min_length=1, description="加密机入参串，业务编号|命令字|数据")
    service_code: str = Field(alias="serviceCode", min_length=1, max_length=10)
    # 凭证绝不能出现在日志或异常信息里。
    credential: str = Field(alias="credential", min_length=1, max_length=100, repr=False)


class AppMasterKeyRequest(_KeyRequest):
    """150-0254 取应用主控密钥，命令字 A9C0，业务编号 07。"""


class SecurityDomainKeyRequest(_KeyRequest):
    """150-0255 取安全域密钥，命令字 B0C0，业务编号 08。"""


class KeyResponse(BaseModel):
    """0254 / 0255 的返回体。"""

    model_config = ConfigDict(extra="ignore")

    errflag: ErrorFlagValue
    errtext: str | None = Field(default=None, max_length=1000)
    hsmout: str | None = Field(default=None, description="加密机出参串，成功时才有")


class CaCertRequest(CommonParams):
    """150-0257 获取单张卡 CA 数字证书。

    cain 由我方生成（内含签名），不由调用方传入。
    """

    shbzhm: str = Field(min_length=18, max_length=18, description="社会保障号码，18 位")
    xm: DisplayName = Field(description="姓名")
    cain: str = Field(min_length=1, description="CA 接口入参，标签式文本")


class CaCertResponse(BaseModel):
    """0257 的返回体。caout 自带 STATE/ERRORCODE，需与外层 errflag 同时判断。"""

    model_config = ConfigDict(extra="ignore")

    errflag: ErrorFlagValue
    errtext: str | None = Field(default=None, max_length=1000)
    caout: str | None = Field(default=None, description="CA 接口出参，标签式文本")


class BatchUploadRequest(CommonParams):
    """150-0258 CA 报盘文件上传。"""

    wjnr: str = Field(min_length=1, description="报盘文件内容，Base64")
    file_name: str = Field(alias="fileName", pattern=FILE_NAME_PATTERN)

    @field_validator("wjnr")
    @classmethod
    def _check_base64(cls, value: str) -> str:
        try:
            raw = base64.b64decode(value, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError(f"报盘文件内容不是合法 Base64：{exc}") from exc
        if not raw:
            raise ValueError("报盘文件内容为空")
        if len(raw) > MAX_BATCH_BYTES:
            raise ValueError(
                f"报盘文件解码后 {len(raw)} 字节，超过上限 {MAX_BATCH_BYTES} 字节"
            )
        return value


class BatchUploadResponse(BaseModel):
    """0258 的返回体。成功只代表受理，结果要走 0259。"""

    model_config = ConfigDict(extra="ignore")

    errflag: ErrorFlagValue
    errtext: str | None = Field(default=None, max_length=1000)


class BatchResultRequest(CommonParams):
    """150-0259 CA 回盘文件获取。查询键只有文件名。"""

    file_name: str = Field(alias="fileName", pattern=FILE_NAME_PATTERN)


class BatchResultResponse(BatchUploadResponse):
    """0259 的返回体。

    wjnr 为空可能表示「回盘还没生成」，不一定是失败——
    平台的确切语义待确认（待确认清单 A6）。
    """

    wjnr: str | None = Field(default=None, description="回盘文件内容，Base64")

    @property
    def pending(self) -> bool:
        """按当前假设：受理成功但没有内容，视为处理中。"""
        return self.errflag.is_ok and not self.wjnr
