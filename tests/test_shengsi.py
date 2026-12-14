# -*- coding: utf-8 -*-
"""生死簿单测。"""

from __future__ import annotations

import unittest

from shengsi_revokegate import (
    FactLedger,
    ShengsiGate,
    REASON_CONFLICT,
    REASON_MALFORMED,
    REASON_REVOKED,
    REASON_UNREGISTERED,
)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.ledger = FactLedger()

    def test_enroll_default_active(self):
        page = self.ledger.enroll("a", fact_id="f1")
        self.assertEqual(page["status"], "active")
        self.assertEqual(self.ledger.status("f1"), "active")

    def test_enroll_auto_id(self):
        page = self.ledger.enroll("a")
        self.assertTrue(page["fact_id"])

    def test_duplicate_enroll_rejected(self):
        self.ledger.enroll("a", fact_id="f1")
        with self.assertRaises(ValueError):
            self.ledger.enroll("b", fact_id="f1")

    def test_revoke_changes_status_keeps_content(self):
        self.ledger.enroll("a", fact_id="f1")
        res = self.ledger.revoke("f1", reason="r")
        self.assertTrue(res["ok"])
        self.assertEqual(self.ledger.status("f1"), "revoked")
        self.assertEqual(self.ledger.content("f1"), "a")

    def test_revoke_unknown(self):
        res = self.ledger.revoke("ghost")
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], "not_enrolled")

    def test_revoke_page_records_reason(self):
        self.ledger.enroll("a", fact_id="f1")
        self.ledger.revoke("f1", reason="why")
        page = self.ledger.entry("f1")
        self.assertEqual(page["revoke_reason"], "why")
        self.assertIn("revoke_seq", page)

    def test_restore(self):
        self.ledger.enroll("a", fact_id="f1")
        self.ledger.revoke("f1")
        res = self.ledger.restore("f1")
        self.assertTrue(res["ok"])
        self.assertEqual(self.ledger.status("f1"), "active")

    def test_restore_active_rejected(self):
        self.ledger.enroll("a", fact_id="f1")
        res = self.ledger.restore("f1")
        self.assertFalse(res["ok"])
        self.assertEqual(res["reason"], "not_revoked")

    def test_restore_unknown_rejected(self):
        res = self.ledger.restore("ghost")
        self.assertFalse(res["ok"])

    def test_roster(self):
        self.ledger.enroll("a", fact_id="f1")
        self.ledger.enroll("b", fact_id="f2")
        self.ledger.revoke("f2")
        self.assertEqual(self.ledger.roster(), {"total": 2, "active": 1, "revoked": 1})

    def test_meta_roundtrip(self):
        self.ledger.enroll("a", fact_id="f1", meta={"src": "user"})
        self.assertEqual(self.ledger.entry("f1")["meta"]["src"], "user")


class GateTests(unittest.TestCase):
    def setUp(self):
        self.ledger = FactLedger()
        self.ledger.enroll("keep", fact_id="f1")
        self.ledger.enroll("drop", fact_id="f2")
        self.ledger.revoke("f2", reason="stale")

    def test_admit_active(self):
        gate = ShengsiGate(self.ledger)
        out = gate.admit([{"id": "f1", "content": "keep"}])
        self.assertEqual(len(out["admitted"]), 1)
        self.assertEqual(out["withheld"], [])

    def test_withhold_revoked(self):
        gate = ShengsiGate(self.ledger)
        out = gate.admit([{"id": "f2", "content": "drop"}])
        self.assertEqual(out["admitted"], [])
        self.assertEqual(out["withheld"][0]["reason"], REASON_REVOKED)
        self.assertEqual(out["withheld"][0]["detail"], "stale")

    def test_fail_closed_unregistered(self):
        gate = ShengsiGate(self.ledger)
        out = gate.admit([{"id": "nope"}])
        self.assertEqual(out["admitted"], [])
        self.assertEqual(out["withheld"][0]["reason"], REASON_UNREGISTERED)

    def test_fail_open_unregistered(self):
        gate = ShengsiGate(self.ledger, fail_closed=False)
        out = gate.admit([{"id": "nope"}])
        self.assertEqual(len(out["admitted"]), 1)

    def test_malformed_record(self):
        gate = ShengsiGate(self.ledger)
        out = gate.admit(["not-a-dict", {"content": "no id"}])
        self.assertEqual(out["admitted"], [])
        self.assertEqual([w["reason"] for w in out["withheld"]], [REASON_MALFORMED, REASON_MALFORMED])

    def test_pairwise_conflict_keep_first(self):
        def conflicts(a, b):
            return a is not None and b is not None and a != b

        self.ledger.enroll("x", fact_id="f3")
        gate = ShengsiGate(self.ledger, conflict_fn=conflicts)
        out = gate.admit([
            {"id": "f1", "content": "keep"},
            {"id": "f3", "content": "x"},
        ])
        self.assertEqual([r["id"] for r in out["admitted"]], ["f1"])
        self.assertEqual(out["withheld"][0]["reason"], REASON_CONFLICT)
        self.assertEqual(out["withheld"][0]["detail"], "f1")

    def test_no_conflict_fn_no_withhold(self):
        self.ledger.enroll("x", fact_id="f3")
        gate = ShengsiGate(self.ledger)
        out = gate.admit([
            {"id": "f1", "content": "keep"},
            {"id": "f3", "content": "x"},
        ])
        self.assertEqual(len(out["admitted"]), 2)

    def test_guard_wrapper(self):
        gate = ShengsiGate(self.ledger)

        def retrieve(q):
            return [{"id": "f1"}, {"id": "f2"}, {"id": "ghost"}]

        out = gate.guard(retrieve)("q")
        self.assertEqual([r["id"] for r in out["admitted"]], ["f1"])
        self.assertEqual(len(out["withheld"]), 2)

    def test_audit_log_order(self):
        gate = ShengsiGate(self.ledger)
        gate.admit([{"id": "f1"}, {"id": "f2"}])
        audit = gate.audit_log()
        self.assertEqual(len(audit), 2)
        self.assertEqual([a["verdict"] for a in audit], ["admit", "withhold"])
        self.assertEqual([a["seq"] for a in audit], [1, 2])

    def test_withhold_does_not_touch_ledger(self):
        gate = ShengsiGate(self.ledger)
        gate.admit([{"id": "f2", "content": "drop"}])
        self.assertEqual(self.ledger.status("f2"), "revoked")
        self.assertEqual(self.ledger.content("f2"), "drop")


if __name__ == "__main__":
    unittest.main()
