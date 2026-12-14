# -*- coding: utf-8 -*-
"""生死簿 · 记忆读取撤销闸门 —— MCP stdio 服务（FastMCP）。

工具：enroll_fact（入册）/ revoke_fact（勾名）/ restore_fact（复名）
/ admit_records（读取闸验放）/ ledger_roster（在册清点）/ audit_log（验放留痕）。

运行：shengsi-mcp-server  或  python shengsi_mcp_server.py
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP

from shengsi_revokegate import FactLedger, ShengsiGate

mcp = FastMCP("shengsi-revokegate")

_ledger = FactLedger()
_gate = ShengsiGate(_ledger)


@mcp.tool()
def enroll_fact(content: Any, fact_id: str = "", meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """入册：一条事实登记入生死簿，默认在生（active）。一物一页，重复入册报错。"""
    page = _ledger.enroll(content, fact_id=fact_id, meta=meta)
    return {"ok": True, "page": page, "roster": _ledger.roster()}


@mcp.tool()
def revoke_fact(fact_id: str, reason: str = "") -> Dict[str, Any]:
    """勾名：撤销一条事实。勾名不毁页，原文保留可回查；无名可勾时 ok=false 附 reason=not_enrolled。"""
    res = _ledger.revoke(fact_id, reason=reason)
    res["roster"] = _ledger.roster()
    return res


@mcp.tool()
def restore_fact(fact_id: str) -> Dict[str, Any]:
    """复名：撤销撤销（勾错名时用）。本就在生册或无名时 ok=false 并附 reason。"""
    return _ledger.restore(fact_id)


@mcp.tool()
def admit_records(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """读取闸验放：检索结果呈给智能体前过闸。勾名者不放行，未入簿 fail-closed 扣留，
    成对矛盾扣后留先；只扣不删，逐条留痕。每条 record 至少含 {"id": 簿上编号}。"""
    return _gate.admit(records)


@mcp.tool()
def ledger_roster() -> Dict[str, Any]:
    """在册清点：总数 / 在生 / 已勾。"""
    return {"ok": True, "roster": _ledger.roster()}


@mcp.tool()
def audit_log() -> Dict[str, Any]:
    """验放留痕：每次放行/扣留的逐条记录，按发生顺序。"""
    return {"ok": True, "audit": _gate.audit_log()}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
