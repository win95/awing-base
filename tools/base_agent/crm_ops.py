"""CRM follow-up workflows for the Lark bots and the crm-notifier service.

Exposed through four MCP tools only (reuse over new tools):
- ``lookup`` -> ``crm_lookup``: name search; kind=staff without query = staff list.
- ``activity_batch`` -> ``activity_upsert(items=[…])``: several activities in one
  preview / one confirmation ("vừa gọi khách X, hẹn demo thứ 5").
- ``deal_stale`` -> ``crm_report(kind="stale_deals")``.
- ``pipeline_summary`` -> ``crm_report(kind="dept_summary")``.

Scope follows ``activity``: requester = the current user's email; a BU leader
also sees people of their Dept. Soft check (no per-user auth on the MCP yet).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from . import activity as act
from .activity import (
    T_DEAL,
    T_STAFF,
    Lark,
    ScopeError,
    _label,
    fmt_show,
    link_ids,
    now,
    parse_dt,
    resolve_people,
    resolve_staff,
    staff_slim,
    text,
    users,
)

# Deal stages that are finished: never "stale".
CLOSED_STAGE_WORDS = ("WON", "SUCCESS", "LOST", "CLOSED", "CANCEL")
DEFAULT_STALE_DAYS = 14
MAX_STAFF = 500


PAGE = 200


def list_all(lark: Lark, table: str, conditions: list[list[Any]], cap: int = 2000) -> list[dict]:
    """Every matching record, page by page (record-list caps one page at 200)."""
    fj = json.dumps({"logic": "and", "conditions": conditions}, ensure_ascii=False) if conditions else None
    out: list[dict] = []
    seen = 0  # rows Lark returned; a guarded list_fn drops some (raw_count)
    while seen < cap:
        kwargs: dict[str, Any] = {"limit": PAGE, "filter_json": fj}
        if seen:
            kwargs["offset"] = seen
        res = lark.list_fn(lark.catalog, table, **kwargs)
        page = res.get("records") or []
        raw = int(res.get("raw_count", len(page)))
        out += page
        seen += raw
        if raw < PAGE:
            break
    return out[:cap]


def is_open_stage(stage: str) -> bool:
    s = (stage or "").upper()
    return bool(s) and not any(w in s for w in CLOSED_STAGE_WORDS)


def _is_active(rec: dict[str, Any]) -> bool:
    f = rec.get("fields") or {}
    if parse_dt(f.get("Ngày nghỉ việc")):
        return False
    state = text(f.get("Tình trạng")).lower()
    return not any(w in state for w in ("nghỉ", "inactive", "left"))


# ---------------------------------------------------------------- staff


def staff_list(
    lark: Lark,
    *,
    dept: str | None = None,
    leaders_only: bool = False,
    with_email_only: bool = True,
) -> dict[str, Any]:
    recs = list_all(lark, T_STAFF, [], cap=MAX_STAFF)
    items = []
    for r in recs:
        if not _is_active(r):
            continue
        s = staff_slim(r)
        if with_email_only and not s["email"]:
            continue
        if dept and s["dept"] != dept:
            continue
        if leaders_only and not s["is_leader"]:
            continue
        item = {k: s[k] for k in ("record_id", "name", "email", "dept", "phong", "is_leader", "open_id", "leader_open_ids")}
        # The Lark account name (Nhân viên) is what Base reports as PIC/owner
        # in aggregates; it often differs from Họ tên.
        item["lark_name"] = (users((r.get("fields") or {}).get("Nhân viên")) or [{}])[0].get("name", "")
        items.append(item)
    items.sort(key=lambda s: (s["dept"], s["name"]))
    return {"count": len(items), "truncated": len(recs) >= MAX_STAFF, "items": items}


def lookup(
    lark: Lark,
    *,
    kind: str,
    query: str = "",
    limit: int = 10,
    dept: str | None = None,
    leaders_only: bool = False,
    requester: str = "",
    row_ok=None,
) -> dict[str, Any]:
    """crm_lookup: a name search, or (kind=staff, no query) the staff list,
    or (kind=roles) the Base permission roles for the user-service sync.
    On the Agent_CRM server ``lark`` already applies the requester's Base
    role rules (guard.guarded_lark); ``requester`` only selects them."""
    if kind == "roles":
        from tools.base_agent.base_roles import roles_snapshot

        return {"kind": "roles", **roles_snapshot(lark.catalog)}
    if kind == "staff" and not (query or "").strip():
        out = staff_list(lark, dept=dept, leaders_only=leaders_only)
        return {"kind": "staff", "query": "", **out}
    if not (query or "").strip():
        raise ValueError("query bắt buộc trừ khi kind=staff (liệt kê nhân viên)")
    out = act.crm_lookup(lark, kind, query, limit, row_ok=row_ok)
    if kind == "staff" and (dept or leaders_only):
        out["items"] = [
            s for s in out["items"] if (not dept or s["dept"] == dept) and (not leaders_only or s["is_leader"])
        ]
        out["count"] = len(out["items"])
    return out


# ---------------------------------------------------------------- stale deals


def _deal_row(rec: dict[str, Any], as_of: datetime) -> dict[str, Any] | None:
    f = rec.get("fields") or {}
    stage = text(f.get("Stage"))
    if not is_open_stage(stage):
        return None
    modified = parse_dt(f.get("Modified Date")) or parse_dt(f.get("Updated"))
    if modified is None:
        return None
    return {
        "record_id": rec.get("record_id"),
        "name": text(f.get("Deal Name")),
        "stage": stage,
        "days": max(0, (as_of - modified).days),
        "modified": fmt_show(modified),
        "client_id": (link_ids(f.get("Client Name")) or [None])[0],
        "expected_close": fmt_show(parse_dt(f.get("Expected Close Date"))),
    }


def deal_stale(
    lark: Lark,
    *,
    requester: str,
    owner: str | None = None,
    days: int = DEFAULT_STALE_DAYS,
    limit: int = 10,
) -> dict[str, Any]:
    req, own = resolve_people(lark, requester, owner)
    days = max(1, min(int(days or DEFAULT_STALE_DAYS), 365))
    as_of = now()
    recs = list_all(lark, T_DEAL, [["PIC (Person)", "intersects", [own["open_id"]]]], cap=1000)
    rows = [r for r in (_deal_row(x, as_of) for x in recs) if r and r["days"] >= days]
    rows.sort(key=lambda r: -r["days"])
    total = len(rows)
    shown = rows[: max(1, min(int(limit or 10), 50))]
    lark.prefetch({(act.T_CLIENT, r["client_id"]) for r in shown if r["client_id"]})
    for r in shown:
        cid = r.pop("client_id")
        r["client"] = _label(lark.get(act.T_CLIENT, cid), "Tên pháp nhân", "Mã khách hàng") if cid else ""
    return {
        "owner": {k: own[k] for k in ("name", "email", "dept")},
        "requester": req["name"],
        "stale_days": days,
        "as_of": fmt_show(as_of),
        "open_deals_scanned": len(recs),
        "scan_truncated": len(recs) >= 1000,
        "count": total,
        "items": shown,
    }


# ---------------------------------------------------------------- pipeline


def _dq(lark: Lark, table_id: str, dims: list[tuple[str, str]], measure: tuple[str, str], conditions: list[dict] | None = None) -> list[dict]:
    from . import core

    dsl: dict[str, Any] = {
        "datasource": {"type": "table", "table": {"tableId": table_id}},
        "dimensions": [{"field_name": f, "alias": a} for f, a in dims],
        "measures": [{"field_name": measure[0], "aggregation": "count", "alias": measure[1]}],
        "pagination": {"limit": 5000},
        "shaper": {"format": "flat"},
    }
    if conditions:
        dsl["filters"] = {"type": 1, "conjunction": "and", "conditions": conditions}
    query_fn = getattr(lark, "query_fn", None) or core.data_query
    out = query_fn(lark.catalog, json.dumps(dsl, ensure_ascii=False))
    data = out.get("data") or {}
    return data.get("main_data") or []


def _cell(row: dict, alias: str) -> Any:
    v = (row.get(alias) or {}).get("value")
    if isinstance(v, list):
        return ", ".join(str(x.get("name") if isinstance(x, dict) else x) for x in v)
    return v


def _exact_ms(dt: datetime) -> list[str]:
    return ["ExactDate", str(int(dt.timestamp() * 1000))]


def pipeline_summary(
    lark: Lark,
    *,
    requester: str,
    dept: str | None = None,
    stale_days: int = DEFAULT_STALE_DAYS,
) -> dict[str, Any]:
    req = resolve_staff(lark, requester, "người dùng")
    dept = dept or req["dept"]
    if not lark.row_rules:  # with Base role rules the deals below are already limited
        act.require_authz("dept_summary", req, dept=dept)
    team = staff_list(lark, dept=dept, with_email_only=False)["items"]
    # aggregate rows name people by Lark account name; report by Họ tên
    display = {}
    for member in team:
        for alias in (member["lark_name"], member["name"]):
            if alias:
                display[alias] = member["name"]
    names = set(display)
    deal_tid = lark.table_id(T_DEAL)
    as_of = now()

    by_stage: dict[str, int] = {}
    per_pic: dict[str, dict[str, int]] = {}
    for row in _dq(lark, deal_tid, [("PIC (Person)", "pic"), ("Stage", "stage")], ("Deal Name", "n")):
        pic, stage, n = _cell(row, "pic") or "", _cell(row, "stage") or "", int(_cell(row, "n") or 0)
        if pic not in names:
            continue
        pic = display[pic]
        by_stage[stage] = by_stage.get(stage, 0) + n
        p = per_pic.setdefault(pic, {"open": 0, "stale": 0, "activities_7d": 0})
        if is_open_stage(stage):
            p["open"] += n
    cutoff = as_of - timedelta(days=max(1, int(stale_days or DEFAULT_STALE_DAYS)))
    for row in _dq(
        lark,
        deal_tid,
        [("PIC (Person)", "pic"), ("Stage", "stage")],
        ("Deal Name", "n"),
        [{"field_name": "Modified Date", "operator": "isLess", "value": _exact_ms(cutoff)}],
    ):
        pic, stage, n = _cell(row, "pic") or "", _cell(row, "stage") or "", int(_cell(row, "n") or 0)
        if pic in names and is_open_stage(stage):
            per_pic.setdefault(display[pic], {"open": 0, "stale": 0, "activities_7d": 0})["stale"] += n
    act_tid = lark.table_id(act.T_ACTIVITY)
    for row in _dq(
        lark,
        act_tid,
        [("Người phụ trách", "owner")],
        ("Tiêu đề", "n"),
        [{"field_name": "Bắt đầu", "operator": "isGreater", "value": _exact_ms(as_of - timedelta(days=7))}],
    ):
        owner, n = _cell(row, "owner") or "", int(_cell(row, "n") or 0)
        if owner in names:
            per_pic.setdefault(display[owner], {"open": 0, "stale": 0, "activities_7d": 0})["activities_7d"] += n
    people = [{"name": k, **v} for k, v in per_pic.items()]
    people.sort(key=lambda p: (-p["stale"], -p["open"]))
    return {
        "dept": dept,
        "leader": req["name"],
        "as_of": fmt_show(as_of),
        "stale_days": int(stale_days or DEFAULT_STALE_DAYS),
        "team_size": len(team),
        "deals_by_stage": dict(sorted(by_stage.items(), key=lambda kv: -kv[1])),
        "open_total": sum(p["open"] for p in people),
        "stale_total": sum(p["stale"] for p in people),
        "activities_7d_total": sum(p["activities_7d"] for p in people),
        "people": people,
        "no_activity_7d": sorted(s["name"] for s in team if per_pic.get(s["name"], {}).get("activities_7d", 0) == 0),
    }


# ---------------------------------------------------------------- batch


def activity_batch(
    lark: Lark,
    *,
    requester: str,
    items: list[dict[str, Any]],
    dry_run: bool = True,
    allow_conflict: bool = False,
) -> dict[str, Any]:
    """Preview (or write) several activities with one confirmation."""
    if not items:
        raise ValueError("items rỗng")
    if len(items) > 5:
        raise ValueError("Tối đa 5 lịch một lần")
    allowed = {
        "title", "type", "start", "end", "duration_min", "owner", "deal", "contact",
        "priority", "status", "description", "record_id",
    }
    previews = []
    for i, item in enumerate(items, start=1):
        extra = set(item) - allowed
        if extra:
            raise ValueError(f"Lịch {i}: trường không hỗ trợ {sorted(extra)}")
        previews.append(act.activity_upsert(lark, requester=requester, dry_run=True, **item))
    conflicts = [c for p in previews for c in p.get("conflicts") or []]
    result: dict[str, Any] = {
        "dry_run": dry_run,
        "count": len(items),
        "previews": [p["preview"] for p in previews],
        "conflicts": conflicts,
        "warnings": [w for p in previews for w in p.get("warnings") or []],
    }
    if dry_run:
        result["next"] = "Trình bày các preview, chờ người dùng xác nhận một lần rồi gọi lại với dry_run=false"
        return result
    if conflicts and not allow_conflict:
        result["written"] = False
        result["error"] = "conflict"
        return result
    saved = []
    for item in items:
        out = act.activity_upsert(lark, requester=requester, dry_run=False, allow_conflict=allow_conflict, **item)
        saved.append({"record_id": out.get("record_id"), "written": out.get("written"), "saved": out.get("saved")})
    result["written"] = all(s["written"] for s in saved)
    result["saved"] = saved
    return result


__all__ = [
    "activity_batch",
    "deal_stale",
    "is_open_stage",
    "lookup",
    "pipeline_summary",
    "staff_list",
]
