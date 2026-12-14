# -*- coding: utf-8 -*-
"""生死簿 selftest：11 项自检，全绿方可发布。"""

from __future__ import annotations

import sys

from shengsi_revokegate import FactLedger, ShengsiGate

FAILURES = []


def check(name, cond):
    mark = "PASS" if cond else "FAIL"
    print("[%s] %s" % (mark, name))
    if not cond:
        FAILURES.append(name)


def main():
    # t1 入册默认在生
    ledger = FactLedger()
    page = ledger.enroll("用户对花生过敏", fact_id="f1")
    check("t1 入册默认 active", page["status"] == "active" and ledger.status("f1") == "active")

    # t2 重复入册拒绝
    try:
        ledger.enroll("重复", fact_id="f1")
        dup = False
    except ValueError:
        dup = True
    check("t2 一物一页，重复入册拒绝", dup)

    # t3 勾名后状态 revoked，原文仍在（勾名不毁页）
    ledger.revoke("f1", reason="用户已澄清不再过敏")
    check("t3 勾名后 revoked 且原文可回查",
          ledger.status("f1") == "revoked" and ledger.content("f1") == "用户对花生过敏")

    # t4 无名可勾 ok=False 附 reason=not_enrolled
    res = ledger.revoke("ghost")
    check("t4 勾无名 ok=False reason=not_enrolled",
          res["ok"] is False and res["reason"] == "not_enrolled")

    # t5 读取闸：勾名者不放行
    gate = ShengsiGate(ledger)
    out = gate.admit([{"id": "f1", "content": "用户对花生过敏"}])
    check("t5 已勾名事实读取被扣留",
          out["admitted"] == [] and out["withheld"][0]["reason"] == "revoked")

    # t6 未入簿 fail-closed 扣留
    out = gate.admit([{"id": "nope", "content": "来历不明"}])
    check("t6 未入簿 fail-closed 扣留",
          out["admitted"] == [] and out["withheld"][0]["reason"] == "unregistered")

    # t7 fail_open 模式下未入簿放行
    gate_open = ShengsiGate(ledger, fail_closed=False)
    out = gate_open.admit([{"id": "nope"}])
    check("t7 fail_open 模式未入簿放行", len(out["admitted"]) == 1)

    # t8 在生事实放行
    ledger.enroll("用户喜欢咖啡", fact_id="f2")
    out = gate.admit([{"id": "f2", "content": "用户喜欢咖啡"}])
    check("t8 在生事实正常放行", len(out["admitted"]) == 1 and out["withheld"] == [])

    # t9 成对矛盾扣后留先
    def conflicts(a, b):
        return isinstance(a, str) and isinstance(b, str) and a and b and a != b and (
            ("喜欢" in a and "讨厌" in b) or ("讨厌" in a and "喜欢" in b)
        )

    gate_c = ShengsiGate(ledger, conflict_fn=conflicts)
    ledger.enroll("用户讨厌咖啡", fact_id="f3")
    out = gate_c.admit([
        {"id": "f2", "content": "用户喜欢咖啡"},
        {"id": "f3", "content": "用户讨厌咖啡"},
    ])
    check("t9 成对矛盾扣后留先",
          len(out["admitted"]) == 1 and out["admitted"][0]["id"] == "f2"
          and out["withheld"][0]["reason"] == "conflict")

    # t10 复名后重新放行
    ledger.revoke("f2", reason="误勾")
    out = gate.admit([{"id": "f2"}])
    check("t10a 误勾后扣留", out["admitted"] == [])
    ledger.restore("f2")
    out = gate.admit([{"id": "f2"}])
    check("t10b 复名后重新放行", len(out["admitted"]) == 1)

    # t11 guard 包装检索函数 + 留痕
    ledger.revoke("f3", reason="口径更新")

    def my_retrieve(query):
        return [
            {"id": "f2", "content": "用户喜欢咖啡"},
            {"id": "f3", "content": "用户讨厌咖啡"},
            {"id": "f1", "content": "用户对花生过敏"},
        ]

    guarded = gate.guard(my_retrieve)
    out = guarded("diet")
    audit = gate.audit_log()
    check("t11 guard 包装后只出炉在生事实且逐条留痕",
          [r["id"] for r in out["admitted"]] == ["f2"]
          and len(audit) > 0 and all("verdict" in a for a in audit))

    print()
    if FAILURES:
        print("SELFTEST FAILED: %d 项未过" % len(FAILURES))
        return 1
    print("SELFTEST OK: 11/11")
    return 0


if __name__ == "__main__":
    sys.exit(main())
