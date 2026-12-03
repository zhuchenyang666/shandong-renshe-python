import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Lock

from pydantic import AliasGenerator, BaseModel, ConfigDict
from pydantic.alias_generators import to_snake


class EsbModel(BaseModel):
    """接收成员名或下划线别名，序列化时使用成员名。"""

    model_config = ConfigDict(
        # 禁止多余字段
        extra="forbid",
        # 序列化的时候以成员变量名
        populate_by_name=True,
        # 自动生成下划线别名
        alias_generator=AliasGenerator(validation_alias=to_snake),
    )

_CHINA_TIME = timezone(timedelta(hours=8))  # 业务时间和发号日期使用北京时间。
_DEFAULT_ID_DIR = Path(__file__).resolve().parents[3] / ".req_id"  # 源码运行时的默认号段目录，部署时可用 SD_RENSHE_ID_DIR 指定
_SYSTEM_CODE = os.environ.get("SD_RENSHE_SYSTEM_CODE", "001")  # 联调暂用的三位系统码。
_BLOCK_SIZE = 1000  # 每次预留的流水号数量。
_MAX_SEQ = 999_999_999  # 九位当日流水号的最大值。
_seq_lock = Lock()  # 保护进程内的号段分配和序号递增。
_active_day = ""  # 当前号段所属日期，格式为 yyyyMMdd。
_next_seq: int = 1  # 下次要分配的序号。
_reserved_end: int = 0  # 当前已预留号段的最后一个序号（含）。


def format_req_time() -> str:
    """按北京时间生成平台业务请求时间。

    :return: yyyyMMddHHmmssSSS 格式的 17 位字符串，末三位为毫秒。
    """
    return datetime.now(_CHINA_TIME).strftime("%Y%m%d%H%M%S%f")[:-3]


def build_req_id() -> str:
    """按系统码、北京时间日期和当日流水分配请求号。

    每次预留一段序号，进程重启后跳过已预留的号段。使用相同系统码的
    本机进程须共用持久目录 SD_RENSHE_ID_DIR（默认使用项目根目录下的 .req_id）。

    :return: 3 位系统码、8 位日期和 9 位流水组成的 20 位数字串。
    """
    global _active_day, _next_seq, _reserved_end

    if len(_SYSTEM_CODE) != 3 or not _SYSTEM_CODE.isascii() or not _SYSTEM_CODE.isdecimal():
        raise ValueError('系统代码必须为三位数字')
    with _seq_lock:
        day = datetime.now(_CHINA_TIME).strftime("%Y%m%d")
        if day != _active_day or _next_seq > _reserved_end:
            root = Path(os.environ.get("SD_RENSHE_ID_DIR", _DEFAULT_ID_DIR))
            directory = root / _SYSTEM_CODE / day
            directory.mkdir(parents=True, exist_ok=True)
            # 空文件名记录号段起点；独占创建成功后才允许使用该段。
            start: int = _reserved_end + 1
            if day != _active_day:
                start = max((int(p.stem) + _BLOCK_SIZE for p in directory.glob("*.block")), default=1)
            while start <= _MAX_SEQ:
                try:
                    (directory / f"{start:09d}.block").touch(exist_ok=False)
                except FileExistsError:
                    start += _BLOCK_SIZE
                    continue
                break
            else:
                raise OverflowError("当日 9 位请求流水号已用尽")
            _active_day = day
            _next_seq = start
            _reserved_end = min(start + _BLOCK_SIZE - 1, _MAX_SEQ)

        seq: int = _next_seq
        _next_seq += 1
        return f"{_SYSTEM_CODE}{day}{seq:09d}"
