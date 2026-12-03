"""山东卡商 V0.2 的 150-0254 业务参数。"""

from typing import Literal

from pydantic import Field, field_validator

from .enums import City, ErrorFlag, KS
from .esb import EsbModel


class AppMasterKeyRequest(EsbModel):
    ssds: City = Field(..., description="所属地市，使用省、市代码表")
    xtlb: Literal["69"] = Field(..., description="系统类别，固定为 69")
    jbr: str = Field(..., min_length=1, max_length=50, description="卡商提交的经办人名称")
    ksbh: KS = Field(..., description="代码表中的卡商编号")
    # 暂定校验三段结构。规范和示例对数据段长度的口径不同。
    hsmin: str = Field(..., pattern=r"^07\|A9C0\|[^|\s]+$", repr=False, description="卡商拼装的完整加密机入参串")
    serviceCode: str = Field(..., min_length=1, max_length=10, description="分配给卡商的服务编码")
    credential: str = Field(..., min_length=1, max_length=100, repr=False, description="分配给卡商的服务凭证")

    @field_validator("jbr")
    @classmethod
    def validate_operator(cls, value: str) -> str:
        """校验经办人名称。

        :param value: 卡商提供的经办人名称。
        :return: 原始名称。
        """
        if (any(c.isspace() for c in value) or value.isdecimal()
                or (value.isascii() and value.isalpha()) or not any(c.isalnum() for c in value)):
            raise ValueError("经办人名称格式错误")
        return value


class AppMasterKeyResponse(EsbModel):
    errflag: ErrorFlag = Field(..., description="卡管错误标志")
    errtext: str | None = Field(default=None, max_length=1000, repr=False, description="卡管错误描述")
    hsmout: str | None = Field(default=None, repr=False, description="加密机原始出参串")
