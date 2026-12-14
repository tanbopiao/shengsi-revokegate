# -*- coding: utf-8 -*-
"""生死簿 · 事实状态正本。

一物一页，生死可查：每条事实在簿上占一页，登记即入册；
勾名（撤销）只改状态、不毁原文——簿在名亡，页仍在册。
读取闸（ShengsiGate）放行前先查此簿。
"""

from __future__ import annotations

from typing import Any, Dict, Optional

STATUS_ACTIVE = "active"
STATUS_REVOKED = "revoked"


class FactEntry:
    """簿上一页：一条事实的状态记录。"""

    __slots__ = (
        "fact_id",
        "content",
        "meta",
        "status",
        "revoke_reason",
        "enroll_seq",
        "revoke_seq",
    )

    def __init__(self, fact_id: str, content: Any, meta: Optional[Dict[str, Any]], enroll_seq: int) -> None:
        self.fact_id = fact_id
        self.content = content
        self.meta = meta or {}
        self.status = STATUS_ACTIVE
        self.revoke_reason = ""
        self.enroll_seq = enroll_seq
        self.revoke_seq = 0

    def to_dict(self) -> Dict[str, Any]:
        page = {
            "fact_id": self.fact_id,
            "status": self.status,
            "enroll_seq": self.enroll_seq,
            "meta": dict(self.meta),
        }
        if self.status == STATUS_REVOKED:
            page["revoke_reason"] = self.revoke_reason
            page["revoke_seq"] = self.revoke_seq
        return page


class FactLedger:
    """生死簿正本：登记（入册）/ 勾名（撤销）/ 复名 / 查页。

    纪律：勾名不毁页——撤销只改状态，原文与页码保留，随时可查
    「这条事实何时被勾、为何被勾」。
    """

    def __init__(self) -> None:
        self._pages: Dict[str, FactEntry] = {}
        self._seq = 0

    def _next_seq(self) -> int:
        self._seq += 1
        return self._seq

    def enroll(self, content: Any, fact_id: str = "", meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """入册：一条事实登记入簿，默认在生册（active）。

        fact_id 缺省时自动编号；重复入册同一 fact_id 拒绝（一物一页）。
        """
        fid = str(fact_id) if fact_id else "fact-%d" % self._next_seq()
        if fid in self._pages:
            raise ValueError("already_enrolled: %s" % fid)
        page = FactEntry(fid, content, meta, self._next_seq())
        self._pages[fid] = page
        return page.to_dict()

    def revoke(self, fact_id: str, reason: str = "") -> Dict[str, Any]:
        """勾名：撤销一条事实。簿上无名可勾时 ok=False 并附 reason=not_enrolled。"""
        page = self._pages.get(fact_id)
        if page is None:
            return {"ok": False, "fact_id": fact_id, "reason": "not_enrolled"}
        page.status = STATUS_REVOKED
        page.revoke_reason = reason
        page.revoke_seq = self._next_seq()
        return {"ok": True, "fact_id": fact_id, "page": page.to_dict()}

    def restore(self, fact_id: str) -> Dict[str, Any]:
        """复名：撤销撤销（勾错名时用）。无页或本就在生册时 ok=False 并附 reason。"""
        page = self._pages.get(fact_id)
        if page is None:
            return {"ok": False, "fact_id": fact_id, "reason": "not_enrolled"}
        if page.status != STATUS_REVOKED:
            return {"ok": False, "fact_id": fact_id, "reason": "not_revoked"}
        page.status = STATUS_ACTIVE
        page.revoke_reason = ""
        page.revoke_seq = 0
        return {"ok": True, "fact_id": fact_id, "page": page.to_dict()}

    def status(self, fact_id: str) -> Optional[str]:
        """查生死：返回 active / revoked；簿上无此页返回 None。"""
        page = self._pages.get(fact_id)
        return page.status if page else None

    def entry(self, fact_id: str) -> Optional[Dict[str, Any]]:
        """查页：返回该页状态记录（不含原文内容），无页返回 None。"""
        page = self._pages.get(fact_id)
        return page.to_dict() if page else None

    def content(self, fact_id: str) -> Any:
        """查原文：勾名不毁页，撤销后原文仍可由有权方回查。"""
        page = self._pages.get(fact_id)
        return page.content if page else None

    def roster(self) -> Dict[str, int]:
        """在册清点：总数 / 在生 / 已勾。"""
        total = len(self._pages)
        revoked = sum(1 for p in self._pages.values() if p.status == STATUS_REVOKED)
        return {"total": total, "active": total - revoked, "revoked": revoked}
