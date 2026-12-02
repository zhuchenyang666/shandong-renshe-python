"""接口文档里的代码表。

值直接对齐平台报文，不做大小写规范化——卡商编号 869B 这类含字母的编号
如果被转成小写，平台会判为非法。
"""

from enum import StrEnum


class City(StrEnum):
    """所属地市 ssds：6 位行政区划代码。

    取自文档 4.2 节。注意没有 371200（莱芜已并入济南），
    因此校验必须用白名单，不能用 370000-379999 这种区间判断。
    """

    JINAN = "370100"
    QINGDAO = "370200"
    ZIBO = "370300"
    ZAOZHUANG = "370400"
    DONGYING = "370500"
    YANTAI = "370600"
    WEIFANG = "370700"
    JINING = "370800"
    TAIAN = "370900"
    WEIHAI = "371000"
    RIZHAO = "371100"
    LINYI = "371300"
    DEZHOU = "371400"
    LIAOCHENG = "371500"
    BINZHOU = "371600"
    HEZE = "371700"
    PROVINCE = "379900"


class KS(StrEnum):
    """卡商编号 ksbh：4 位，允许字母（东港为 869B）。"""

    CHUTIANLONG = "8684"
    DESHENG = "8649"
    DONGGANG = "869B"
    DONGXIN_HEPING = "8660"
    TIANCI = "8639"
    ZHONGCHAO = "8697"
    YINENGDA = "8651"
    HENGBAO = "8653"  # 恒宝


class ApiCode(StrEnum):
    """接口编号 apiCode，即平台信封里的服务编码。"""

    APP_MASTER_KEY = "150-0254"  # 加密机 取应用主控密钥
    SECURITY_DOMAIN_KEY = "150-0255"  # 加密机 取安全域密钥
    CA_CERT = "150-0257"  # 获取CA证书信息
    CA_BATCH_UPLOAD = "150-0258"  # CA报盘文件上传
    CA_BATCH_RESULT = "150-0259"  # CA回盘文件获取
    


class ResStatus(StrEnum):
    """平台响应状态 resStatus：仅表示调用是否成功，不代表业务结果。"""

    OK = "00"
    ERROR = "99"


class ErrorFlag(StrEnum):
    """卡管业务状态 errflag：0 成功、1 失败。

    注意这是第四层状态，位于 errflag → 平台 busResStatus 之下，
    与 resStatus 不是一回事。
    """

    OK = "0"
    FAIL = "1"

    @property
    def is_ok(self) -> bool:
        return self is ErrorFlag.OK
