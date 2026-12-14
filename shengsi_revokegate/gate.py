# -*- coding: utf-8 -*-
"""生死簿 · 记忆读取闸门。

读取路径的有效性闸门：检索结果在呈给智能体之前先过此闸——
  1. 勾名者不放行（已撤销事实在读取时强制执行，而非只在写入时登记）；
  2. 未入簿者 fail-closed 扣留（默认；无据可查时不臆断放行）；
  3. 成对矛盾者扣后留先（同批中与已放行事实矛盾的扣留）；
  4. 只扣不删：扣留不影响簿上原文，扣留决定全部留痕可回查。

每次验放逐条留痕（audit），可回查「当时为什么放行/扣留」。
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from .ledger import FactLedger, STATUS_ACTIVE, STATUS_REVOKED

REASON_REVOKED = "revoked"
REASON_UNREGISTERED = "unregistered"
REASON_CONFLICT = "conflict"
REASON_MALFORMED = "malformed"


class ShengsiGate:
    """读取闸：admit() 验放一批检索结果，guard() 包装任意检索函数。"""

    def __init__(
        self,
        ledger: FactLedger,
        conflict_fn: Optional[Callable[[Any, Any], bool]] = None,
        fail_closed: bool = True,
    ) -> None:
        self._ledger = ledger
        self._conflict_fn = conflict_fn
        self._fail_closed = fail_closed
        self._audit: List[Dict[str, Any]] = []
        self._seq = 0

    # ---- 内部 ----

    def _log(self, fact_id: str, verdict: str, reason: str, detail: str = "") -> None:
        self._seq += 1
        self._audit.append(
            {
                "seq": self._seq,
                "fact_id": fact_id,
                "verdict": verdict,
                "reason": reason,
                "detail": detail,
            }
        )

    def _conflicts_with_admitted(self, record: Dict[str, Any], admitted: List[Dict[str, Any]]) -> str:
        """成对矛盾检测：与已放行事实矛盾时返回对方 id，否则返回空串。"""
        if self._conflict_fn is None:
            return ""
        for kept in admitted:
            if self._conflict_fn(record.get("content"), kept.get("content")):
                return str(kept.get("id", ""))
        return ""

    # ---- 对外 ----

    def admit(self, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """验放一批检索结果。

        records：检索层返回的事实列表，每条至少含 {"id": 簿上编号}，
        建议带 {"content": 原文} 供成对矛盾检测。
        返回 {"admitted": [...], "withheld": [{"record", "reason", "detail"}]}。
        """
        admitted: List[Dict[str, Any]] = []
        withheld: List[Dict[str, Any]] = []

        for record in records:
            if not isinstance(record, dict) or "id" not in record:
                self._log("", "withhold", REASON_MALFORMED, "record must be dict with id")
                withheld.append({"record": record, "reason": REASON_MALFORMED, "detail": ""})
                continue

            fid = str(record["id"])
            status = self._ledger.status(fid)

            if status is None:
                # 簿上无名：闸门不认没登记过的东西
                if self._fail_closed:
                    self._log(fid, "withhold", REASON_UNREGISTERED)
                    withheld.append({"record": record, "reason": REASON_UNREGISTERED, "detail": ""})
                else:
                    self._log(fid, "admit", "fail_open")
                    admitted.append(record)
                continue

            if status == STATUS_REVOKED:
                # 勾名者不放行：撤销在读取时强制执行
                page = self._ledger.entry(fid) or {}
                detail = page.get("revoke_reason", "")
                self._log(fid, "withhold", REASON_REVOKED, detail)
                withheld.append({"record": record, "reason": REASON_REVOKED, "detail": detail})
                continue

            counterpart = self._conflicts_with_admitted(record, admitted)
            if counterpart:
                self._log(fid, "withhold", REASON_CONFLICT, counterpart)
                withheld.append({"record": record, "reason": REASON_CONFLICT, "detail": counterpart})
                continue

            self._log(fid, "admit", STATUS_ACTIVE)
            admitted.append(record)

        return {"admitted": admitted, "withheld": withheld}

    def guard(self, retrieval_fn: Callable[..., List[Dict[str, Any]]]) -> Callable[..., Dict[str, Any]]:
        """stale-retrieval guard：包装任意检索函数，其返回结果先过闸再出炉。

        wrapped = gate.guard(my_retrieve)
        result = wrapped(query)   # result = {"admitted": [...], "withheld": [...]}
        """
        def wrapper(*args: Any, **kwargs: Any) -> Dict[str, Any]:
            records = retrieval_fn(*args, **kwargs)
            return self.admit(records)

        wrapper.__name__ = getattr(retrieval_fn, "__name__", "retrieval") + "_guarded"
        return wrapper

    def audit_log(self) -> List[Dict[str, Any]]:
        """验放留痕：每次放行/扣留的逐条记录，按发生顺序。"""
        return list(self._audit)
