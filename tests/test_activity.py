"""Activity tools: scope, client derivation, conflicts, free slots, dry-run.

Run: .venv/bin/python -m unittest discover -s tests -v
The data layer (lark-cli) is replaced by an in-memory fake.
"""
from __future__ import annotations

import json
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.base_agent import activity as act  # noqa: E402

TZ = act.TZ
NOW = datetime(2026, 12, 18, 10, 0, tzinfo=TZ)  # Friday


def staff(rid, name, email, ou, dept, leader=False, leaders=()):
    return {
        "record_id": rid,
        "fields": {
            "Họ tên": name,
            "Email": email,
            "Nhân viên": [{"id": ou, "name": name}],
            "Dept": [dept],
            "Phòng": [f"Phòng {dept}"],
            "BU Leader": leader,
            "CRM · Leader BU": [{"id": x, "name": ""} for x in leaders],
        },
    }


class FakeBase:
    """Tables as lists of records; understands the filter shapes the module emits."""

    def __init__(self):
        self.tables = {
            "staff": [
                staff("recS1", "An Nguyen", "an@awing.vn", "ou_an", "GBP"),
                staff("recS2", "Binh Le", "binh@awing.vn", "ou_binh", "GBP", leader=True),
                staff("recS3", "Chi Tran", "chi@awing.vn", "ou_chi", "SBP"),
                staff("recS4", "Dung Pham", "dung@awing.vn", "ou_dung", "SBP", leaders=["ou_binh"]),
            ],
            "client": [
                {"record_id": "recC1", "fields": {"Tên pháp nhân": "Honda Việt Nam"}},
                {"record_id": "recC2", "fields": {"Tên pháp nhân": "Vinamilk"}},
            ],
            "brand": [],
            "contact": [
                {"record_id": "recK1", "fields": {"Họ tên": "Mai", "Client": [{"id": "recC1"}]}},
                {"record_id": "recK2", "fields": {"Họ tên": "Mai Anh", "Client": [{"id": "recC2"}]}},
                {"record_id": "recK3", "fields": {"Họ tên": "Lan", "Client": [{"id": "recC2"}]}},
            ],
            "deal_management": [
                {"record_id": "recD1", "fields": {"Deal Name": "Honda Oto Tết", "Client Name": [{"id": "recC1"}], "Stage": ["MEETING"]}},
                {"record_id": "recD2", "fields": {"Deal Name": "Jira deal", "Client Name": None}},
            ],
            "activity": [
                {"record_id": "recA1", "fields": {
                    "Tiêu đề": "Gọi Honda", "Loại": ["Call"], "Trạng thái": ["Not Started"],
                    "Bắt đầu": "2026-12-21T09:00:00.000+07:00", "Kết thúc": "2026-12-21T10:00:00.000+07:00",
                    "Người phụ trách": [{"id": "ou_an", "name": "An Nguyen"}],
                    "Deal": [{"id": "recD1"}], "Contact": None}},
                {"record_id": "recA2", "fields": {
                    "Tiêu đề": "Gặp Lan", "Loại": ["Meeting"], "Trạng thái": ["Not Started"],
                    "Bắt đầu": "2026-12-21T14:00:00.000+07:00", "Kết thúc": "2026-12-21T15:00:00.000+07:00",
                    "Người phụ trách": [{"id": "ou_an", "name": "An Nguyen"}],
                    "Deal": [], "Contact": [{"id": "recK3"}]}},
                {"record_id": "recA3", "fields": {
                    "Tiêu đề": "Xong rồi", "Loại": ["Task"], "Trạng thái": ["Completed"],
                    "Bắt đầu": "2026-12-21T10:00:00.000+07:00", "Kết thúc": "2026-12-21T11:00:00.000+07:00",
                    "Người phụ trách": [{"id": "ou_an", "name": "An Nguyen"}]}},
                {"record_id": "recA4", "fields": {
                    "Tiêu đề": "Của Chi", "Loại": ["Task"], "Trạng thái": ["Not Started"],
                    "Bắt đầu": "2026-12-21T09:00:00.000+07:00",
                    "Người phụ trách": [{"id": "ou_chi", "name": "Chi Tran"}]}},
            ],
        }
        self.mutations = []
        self.filters = []

    # -- filter evaluation
    def _match(self, rec, cond):
        name, op, *rest = cond
        val = rec["fields"].get(name)
        arg = rest[0] if rest else None
        if op in ("intersects", "disjoint"):
            have = set()
            for v in val or []:
                have.add(v["id"] if isinstance(v, dict) else v)
            if isinstance(val, str):
                have.add(val)
            hit = bool(have & set(arg if isinstance(arg, list) else [arg]))
            return hit if op == "intersects" else not hit
        if op == "==":
            return val == arg or (isinstance(val, list) and val and (val[0] == arg or val == arg))
        if op in (">", "<"):
            dt = act.parse_dt(val)
            if dt is None:
                return False
            bound = act.parse_dt(arg)
            return dt > bound if op == ">" else dt < bound
        raise AssertionError(f"unexpected op {op}")

    def list_fn(self, catalog, table, *, limit=10, filter_json=None, view_id=None):
        conds = json.loads(filter_json)["conditions"] if filter_json else []
        self.filters.append((table, conds))
        recs = [r for r in self.tables[table] if all(self._match(r, c) for c in conds)]
        return {"records": recs[:limit]}

    def search_fn(self, catalog, table, *, keyword, limit=20, search_field=None):
        recs = [r for r in self.tables[table] if keyword.lower() in str(r["fields"].get(search_field, "")).lower()]
        return {"records": recs[:limit]}

    def get_fn(self, catalog, table, record_id):
        return next((r for r in self.tables[table] if r["record_id"] == record_id), None)

    def mutate_fn(self, catalog, table, fields, *, record_id=None, dry_run=False):
        self.mutations.append((table, fields, record_id))
        rid = record_id or "recNEW1"
        if not record_id:
            self.tables[table].append({"record_id": rid, "fields": {
                **fields,
                "Bắt đầu": fields.get("Bắt đầu"),
                "Người phụ trách": [{"id": fields["Người phụ trách"][0]["id"], "name": ""}],
            }})
        return {"data": {"record_id_list": [rid]}}

    def lark(self):
        return act.Lark({}, list_fn=self.list_fn, search_fn=self.search_fn, get_fn=self.get_fn, mutate_fn=self.mutate_fn)


class Base(unittest.TestCase):
    def setUp(self):
        self.db = FakeBase()
        p = mock.patch.object(act, "now", lambda: NOW)
        p.start()
        self.addCleanup(p.stop)


def _center_rule(action, requester, owner=None, dept=None):
    """Stand-in for user-service /authz/crm/check (rule: crm_authz.py there)."""
    lead = requester["is_leader"] and (
        (requester["dept"] and requester["dept"] == owner["dept"])
        or requester["open_id"] in owner["leader_open_ids"]
    )
    return {"allowed": bool(lead), "reason": "denied by center"}


class TestScope(Base):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(act.authz, "check", side_effect=_center_rule)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_own_activities(self):
        out = act.activity_list(self.db.lark(), requester="an@awing.vn", from_date="2026-12-21", to_date="2026-12-21")
        self.assertEqual([i["title"] for i in out["items"]], ["Gọi Honda", "Xong rồi", "Gặp Lan"])

    def test_member_cannot_see_others(self):
        with self.assertRaises(act.ScopeError):
            act.activity_list(self.db.lark(), requester="an@awing.vn", owner="chi@awing.vn")

    def test_leader_sees_same_dept(self):
        out = act.activity_list(self.db.lark(), requester="binh@awing.vn", owner="an@awing.vn", from_date="2026-12-21", to_date="2026-12-21")
        self.assertEqual(out["owner"]["name"], "An Nguyen")

    def test_leader_sees_report_listed_in_leader_field(self):
        act.activity_list(self.db.lark(), requester="binh@awing.vn", owner="dung@awing.vn")

    def test_leader_cannot_see_other_dept(self):
        with self.assertRaises(act.ScopeError):
            act.activity_list(self.db.lark(), requester="binh@awing.vn", owner="chi@awing.vn")

    def test_unknown_requester(self):
        with self.assertRaises(act.LookupError_):
            act.activity_list(self.db.lark(), requester="x@awing.vn")

    def test_missing_requester(self):
        with self.assertRaises(act.ScopeError):
            act.activity_list(self.db.lark(), requester="")


class TestList(Base):
    def test_date_filter_uses_strict_ops_widened(self):
        act.activity_list(self.db.lark(), requester="an@awing.vn", from_date="2026-12-21", to_date="2026-12-21")
        conds = [c for t, cs in self.db.filters if t == "activity" for c in cs]
        self.assertIn(["Bắt đầu", ">", "2026-12-20 23:59"], conds)
        self.assertIn(["Bắt đầu", "<", "2026-12-22 00:00"], conds)

    def test_client_derived_from_deal_then_contact(self):
        out = act.activity_list(self.db.lark(), requester="an@awing.vn", from_date="2026-12-21", to_date="2026-12-21")
        by = {i["title"]: i for i in out["items"]}
        self.assertEqual(by["Gọi Honda"]["clients"][0]["name"], "Honda Việt Nam")
        self.assertEqual(by["Gọi Honda"]["deals"][0]["name"], "Honda Oto Tết")
        self.assertEqual(by["Gặp Lan"]["clients"][0]["name"], "Vinamilk")
        self.assertEqual(by["Gặp Lan"]["contacts"][0]["name"], "Lan")
        self.assertTrue(by["Gọi Honda"]["start"].startswith("T2 21/12/2026 09:00"))

    def test_exclude_completed(self):
        out = act.activity_list(self.db.lark(), requester="an@awing.vn", from_date="2026-12-21", to_date="2026-12-21", include_completed=False)
        self.assertNotIn("Xong rồi", [i["title"] for i in out["items"]])

    def test_filter_by_deal_name(self):
        out = act.activity_list(self.db.lark(), requester="an@awing.vn", from_date="2026-12-21", to_date="2026-12-21", deal="Honda Oto")
        self.assertEqual([i["title"] for i in out["items"]], ["Gọi Honda"])


class TestLookup(Base):
    def test_lookup_deal_has_client_name(self):
        out = act.crm_lookup(self.db.lark(), "deal", "Honda")
        self.assertEqual(out["items"][0]["client"], "Honda Việt Nam")

    def test_ambiguous_contact(self):
        with self.assertRaises(act.LookupError_) as ctx:
            act.resolve_one(self.db.lark(), "contact", "Ma")
        self.assertEqual(ctx.exception.as_dict()["error"], "ambiguous")
        self.assertEqual(len(ctx.exception.candidates), 2)

    def test_exact_name_breaks_tie(self):
        self.assertEqual(act.resolve_one(self.db.lark(), "contact", "Mai")["record_id"], "recK1")

    def test_not_found(self):
        with self.assertRaises(act.LookupError_) as ctx:
            act.resolve_one(self.db.lark(), "deal", "Không có")
        self.assertEqual(ctx.exception.as_dict()["error"], "not_found")


class TestUpsert(Base):
    def test_dry_run_preview_does_not_write(self):
        out = act.activity_upsert(self.db.lark(), requester="an@awing.vn", title="Meeting Honda",
                                  start="2026-12-22 09:00", deal="Honda Oto", contact="Mai")
        self.assertTrue(out["dry_run"])
        self.assertEqual(self.db.mutations, [])
        p = out["preview"]
        self.assertEqual((p["deal"], p["contact"], p["client"], p["owner"]), ("Honda Oto Tết", "Mai", "Honda Việt Nam", "An Nguyen"))
        self.assertEqual(out["fields"]["Kết thúc"], "2026-12-22 10:00")
        self.assertEqual(out["fields"]["Loại"], ["Meeting"])
        self.assertEqual(out["fields"]["Deal"], [{"id": "recD1"}])
        self.assertEqual(out["warnings"], [])

    def test_conflict_detected_and_write_refused(self):
        lark = self.db.lark()
        out = act.activity_upsert(lark, requester="an@awing.vn", title="Trùng", start="2026-12-21 09:30", deal="Honda Oto", dry_run=False)
        self.assertEqual([c["title"] for c in out["conflicts"]], ["Gọi Honda"])
        self.assertFalse(out["written"])
        self.assertEqual(self.db.mutations, [])

    def test_completed_activity_is_not_a_conflict(self):
        out = act.activity_upsert(self.db.lark(), requester="an@awing.vn", title="x", start="2026-12-21 10:00", deal="Honda Oto")
        self.assertEqual(out["conflicts"], [])

    def test_write_and_read_back(self):
        out = act.activity_upsert(self.db.lark(), requester="an@awing.vn", title="Meeting Honda", start="2026-12-22 09:00", deal="Honda Oto", dry_run=False)
        self.assertTrue(out["written"])
        self.assertEqual(out["record_id"], "recNEW1")
        self.assertEqual(self.db.mutations[0][1]["Người phụ trách"], [{"id": "ou_an"}])
        self.assertEqual(out["saved"]["clients"][0]["name"], "Honda Việt Nam")

    def test_contact_of_other_client_warns(self):
        out = act.activity_upsert(self.db.lark(), requester="an@awing.vn", title="x", start="2026-12-22 09:00", deal="Honda Oto", contact="Lan")
        self.assertTrue(any("khác khách" in w for w in out["warnings"]))

    def test_deal_without_client_warns(self):
        out = act.activity_upsert(self.db.lark(), requester="an@awing.vn", title="x", start="2026-12-22 09:00", deal="Jira deal")
        self.assertTrue(any("chưa gắn Client" in w for w in out["warnings"]))

    def test_bad_values(self):
        lark = self.db.lark()
        with self.assertRaises(ValueError):
            act.activity_upsert(lark, requester="an@awing.vn", title="x", start="2026-12-22 09:00", type="Lunch")
        with self.assertRaises(ValueError):
            act.activity_upsert(lark, requester="an@awing.vn", title="x", start="2026-12-22 09:00", end="2026-12-22 08:00")
        with self.assertRaises(ValueError):
            act.activity_upsert(lark, requester="an@awing.vn", title="x")  # no start

    def test_member_cannot_create_for_other(self):
        with self.assertRaises(act.ScopeError):
            act.activity_upsert(self.db.lark(), requester="an@awing.vn", owner="chi@awing.vn", title="x", start="2026-12-22 09:00")

    def test_update_status_only(self):
        out = act.activity_upsert(self.db.lark(), requester="an@awing.vn", record_id="recA1", status="Completed", dry_run=False)
        table, fields, rid = self.db.mutations[0]
        self.assertEqual((rid, fields), ("recA1", {"Trạng thái": ["Completed"]}))
        self.assertTrue(out["written"])

    def test_update_moves_time_keeping_duration(self):
        out = act.activity_upsert(self.db.lark(), requester="an@awing.vn", record_id="recA2", start="2026-12-22 15:00")
        self.assertEqual(out["fields"]["Kết thúc"], "2026-12-22 16:00")
        self.assertEqual(out["conflicts"], [])


class TestSlots(Base):
    def test_free_slots_skip_busy_lunch_weekend_and_past(self):
        out = act.activity_suggest_slots(self.db.lark(), requester="an@awing.vn", from_date="2026-12-18", to_date="2026-12-21", count=6)
        starts = [s["start"] for s in out["slots"]]
        # Fri 18/12 from 10:00 (now), skip weekend, Mon 21/12 09:00–10:00 busy
        self.assertEqual(starts[:4], ["2026-12-18 10:00", "2026-12-18 11:00", "2026-12-18 13:30", "2026-12-18 14:30"])
        self.assertNotIn("2026-12-21 09:00", starts)
        self.assertFalse(any(s.startswith("2026-12-19") or s.startswith("2026-12-20") for s in starts))
        self.assertTrue(all(not ("12:00" <= s[11:] < "13:30") for s in starts))

    def test_completed_does_not_block(self):
        busy = []
        slots = act.free_slots(busy, datetime(2026, 12, 21, 0, 0, tzinfo=TZ), datetime(2026, 12, 21, 23, 59, tzinfo=TZ),
                               timedelta(minutes=60), 1)
        self.assertEqual(slots[0][0].strftime("%H:%M"), "08:30")

    def test_parse_formats(self):
        self.assertEqual(act.fmt_write(act.parse_dt("2026-11-22T08:50:00.000+07:00")), "2026-11-22 08:50")
        self.assertEqual(act.fmt_write(act.parse_dt("2026-11-22T01:50:00Z")), "2026-11-22 08:50")
        self.assertEqual(act.fmt_write(act.parse_dt(1797415829500)), act.fmt_write(datetime.fromtimestamp(1797415829.5, TZ)))


if __name__ == "__main__":
    unittest.main()
