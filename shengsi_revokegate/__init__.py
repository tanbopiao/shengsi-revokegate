# -*- coding: utf-8 -*-
"""生死簿 · 记忆读取撤销闸门（shengsi-revokegate）。

读取路径的有效性闸门：撤销在读取时强制执行——勾名者不放行、
未入簿 fail-closed、成对矛盾扣后留先、只扣不删、验放留痕。
纯标准库，零第三方依赖。
"""

from .ledger import FactEntry, FactLedger, STATUS_ACTIVE, STATUS_REVOKED
from .gate import (
    REASON_CONFLICT,
    REASON_MALFORMED,
    REASON_REVOKED,
    REASON_UNREGISTERED,
    ShengsiGate,
)

__version__ = "0.1.0"

__all__ = [
    "FactEntry",
    "FactLedger",
    "ShengsiGate",
    "STATUS_ACTIVE",
    "STATUS_REVOKED",
    "REASON_REVOKED",
    "REASON_UNREGISTERED",
    "REASON_CONFLICT",
    "REASON_MALFORMED",
    "__version__",
]
