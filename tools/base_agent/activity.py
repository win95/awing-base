"""Activity (lịch hẹn) workflows: compact lookup, list, upsert, free-slot suggestions.

Built on the generic record helpers in ``core`` / ``records``. Everything a chat
bot needs comes back with labels (names), not bare ``rec…`` ids:

- ``crm_lookup``: find deal / contact / client / staff by name (or email for staff).
- ``activity_list``: an owner's activities in a date range, Client derived from
  Deal (``Client Name``) or else Contact (``Client``): the Activity table has no
  Client link.
- ``activity_upsert``: validate, scope-check, detect time conflicts, preview
  (``dry_run``) or write, then read back.
- ``activity_suggest_slots`` (tool ``activity_list(mode="free_slots")``): free working-hour slots from the owner's open
  activities.

Scope: a requester always sees/edits their own activities. Anyone else's are
decided by user-service, the CRM authorization center (``authz.py``; rule there:
BU leader + same ``Dept`` or listed in ``CRM · Leader BU``). No answer from it
= own data only. The requester is the email/open_id the bot passes, so this is
a soft check (no per-user auth on the MCP yet).
"""
from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Callable

from . import authz
from .records import fetch_record_row
from .table_ref import resolve_table_ref

TZ = timezone(timedelta(hours=7))  # Asia/Saigon, no DST
WORK_BLOCKS: tuple[tuple[time, time], ...] = (
    (time(8, 30), time(12, 0)),
    (time(13, 30), time(17, 30)),
)
WORK_DAYS = {0, 1, 2, 3, 4}  # Mon–Fri
DEFAULT_DURATION_MIN = 60
MAX_LIST = 200
WEEKDAY_VI = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]

TYPES = ("Task", "Call", "Meeting")
STATUSES = ("Not Started", "In Progress", "Completed")
PRIORITIES = ("Highest", "Normal", "Low")
DONE = "Completed"

T_ACTIVITY = "activity"
T_DEAL = "deal_management"
T_CONTACT = "contact"
T_CLIENT = "client"
T_STAFF = "staff"

# label field, search field per lookup kind
_KINDS = {
    "deal": (T_DEAL, "Deal Name"),
    "contact": (T_CONTACT, "Họ tên"),
    "client": (T_CLIENT, "Tên pháp nhân"),
    "staff": (T_STAFF, "Họ tên"),
}


class ScopeError(ValueError):
    """Requester may not see or edit this owner's activities."""


class LookupError_(ValueError):
    """A name did not resolve to exactly one record."""

    def __init__(self, message: str, kind: str, query: str, candidates: list[dict]):
        super().__init__(message)
        self.kind = kind
        self.query = query
        self.candidates = candidates

    def as_dict(self) -> dict[str, Any]:
        return {
            "error": "ambiguous" if self.candidates else "not_found",
            "message": str(self),
            "kind": self.kind,
            "query": self.query,
            "candidates": self.candidates,
        }


# ---------------------------------------------------------------- lark access
# Indirection so tests can swap the data layer without lark-cli.


@dataclass
class Lark:
    catalog: dict[str, Any]
    list_fn: Callable[..., dict[str, Any]] | None = None
    search_fn: Callable[..., dict[str, Any]] | None = None
    get_fn: Callable[..., dict[str, Any] | None] | None = None
    mutate_fn: Callable[..., Any] | None = None
    # True when list/search/get/mutate already apply the requester's Base
    # role rules (guard.guarded_lark): person checks below are then skipped.
    row_rules: bool = False
    # (table, fields, record_id) -> None or raises: the role write check,
    # also run before a preview so a write that will fail is never proposed.
    write_check: Callable[..., None] | None = None
    _labels: dict[tuple[str, str], dict[str, Any] | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        from . import core  # late: core imports a lot

        self.list_fn = self.list_fn or core.record_list
        self.search_fn = self.search_fn or core.record_search
        self.get_fn = self.get_fn or fetch_record_row
        self.mutate_fn = self.mutate_fn or core.record_mutate

    def list(self, table: str, conditions: list[list[Any]], limit: int = MAX_LIST) -> list[dict]:
        fj = (
            json.dumps({"logic": "and", "conditions": conditions}, ensure_ascii=False)
            if conditions
            else None
        )
        out = self.list_fn(self.catalog, table, limit=limit, filter_json=fj)
        return out.get("records") or []

    def search(self, table: str, keyword: str, search_field: str, limit: int) -> list[dict]:
        out = self.search_fn(
            self.catalog, table, keyword=keyword, limit=limit, search_field=search_field
        )
        return out.get("records") or []

    def get(self, table: str, record_id: str) -> dict[str, Any] | None:
        key = (table, record_id)
        if key not in self._labels:
            try:
                self._labels[key] = self.get_fn(self.catalog, table, record_id)
            except Exception:  # noqa: BLE001 — a dangling link must not break a list
                self._labels[key] = None
        return self._labels[key]

    def prefetch(self, pairs: set[tuple[str, str]]) -> None:
        todo = [p for p in pairs if p not in self._labels]
        if not todo:
            return
        with ThreadPoolExecutor(max_workers=8) as pool:
            for pair, row in zip(todo, pool.map(lambda p: self._safe_get(*p), todo)):
                self._labels[pair] = row

    def _safe_get(self, table: str, record_id: str) -> dict[str, Any] | None:
        try:
            return self.get_fn(self.catalog, table, record_id)
        except Exception:  # noqa: BLE001
            return None

    def table_id(self, table: str) -> str:
        return resolve_table_ref(self.catalog, table)["table_id"]


# ---------------------------------------------------------------- value helpers


def link_ids(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [v["id"] for v in value if isinstance(v, dict) and v.get("id")]


def users(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        return []
    return [
        {"open_id": v["id"], "name": v.get("name") or ""}
        for v in value
        if isinstance(v, dict) and v.get("id")
    ]


def first(value: Any) -> Any:
    if isinstance(value, list):
        return value[0] if value else None
    return value


_MD_LINK = re.compile(r"^\[([^\]]+)\]\((?:mailto:|https?://)[^)]*\)$")


def text(value: Any) -> str:
    v = first(value)
    if v is None:
        return ""
    if isinstance(v, dict):
        return str(v.get("text") or v.get("name") or v.get("id") or "")
    # Bot identity returns email/url text cells as markdown links.
    s = str(v)
    m = _MD_LINK.match(s.strip())
    return m.group(1) if m else s


def parse_dt(value: Any) -> datetime | None:
    """Parse 'YYYY-MM-DD HH:mm', 'YYYY-MM-DD', ISO strings or epoch ms → aware UTC+7."""
    if value in (None, "", []):
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value / 1000, tz=TZ)
    s = str(first(value)).strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=TZ)
        except ValueError:
            pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(
            f"Không hiểu thời gian {s!r}: dùng 'YYYY-MM-DD HH:mm' (giờ Việt Nam)"
        ) from exc
    return dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt.astimezone(TZ)


def fmt_write(dt: datetime) -> str:
    return dt.astimezone(TZ).strftime("%Y-%m-%d %H:%M")


def fmt_show(dt: datetime | None) -> str:
    if dt is None:
        return ""
    local = dt.astimezone(TZ)
    return f"{WEEKDAY_VI[local.weekday()]} {local.strftime('%d/%m/%Y %H:%M')}"


def now() -> datetime:
    return datetime.now(TZ)


def _label(row: dict[str, Any] | None, *names: str) -> str:
    if not row:
        return ""
    fields = row.get("fields") or {}
    for n in names:
        v = text(fields.get(n))
        if v:
            return v
    return ""


# ---------------------------------------------------------------- staff & scope


def staff_slim(rec: dict[str, Any]) -> dict[str, Any]:
    f = rec.get("fields") or {}
    emp = users(f.get("Nhân viên"))
    return {
        "record_id": rec.get("record_id"),
        "name": text(f.get("Họ tên")) or (emp[0]["name"] if emp else ""),
        "open_id": emp[0]["open_id"] if emp else "",
        "email": text(f.get("Email")),
        "dept": text(f.get("Dept")),
        "phong": text(f.get("Phòng")),
        "is_leader": bool(f.get("BU Leader")),
        "leader_open_ids": [u["open_id"] for u in users(f.get("CRM · Leader BU"))],
    }


def staff_find(lark: Lark, who: str, limit: int = 5) -> list[dict[str, Any]]:
    who = (who or "").strip()
    if not who:
        return []
    if "@" in who:
        recs = lark.list(T_STAFF, [["Email", "==", who]], limit=limit)
    elif who.startswith("ou_"):
        recs = lark.list(T_STAFF, [["Nhân viên", "intersects", [who]]], limit=limit)
    else:
        recs = lark.search(T_STAFF, who, "Họ tên", limit)
    return [staff_slim(r) for r in recs]


def resolve_staff(lark: Lark, who: str, role: str) -> dict[str, Any]:
    found = [s for s in staff_find(lark, who) if s["open_id"]]
    if len(found) == 1:
        return found[0]
    if not found:
        raise LookupError_(
            f"Không tìm thấy {role} '{who}' trong bảng Staff (cần email, open_id hoặc họ tên)",
            "staff",
            who,
            [],
        )
    exact = [s for s in found if s["name"].lower() == who.lower() or s["email"].lower() == who.lower()]
    if len(exact) == 1:
        return exact[0]
    raise LookupError_(
        f"'{who}' khớp nhiều nhân viên, cần chọn một",
        "staff",
        who,
        [{k: s[k] for k in ("name", "email", "dept", "open_id")} for s in found],
    )


def require_authz(
    action: str,
    requester: dict[str, Any],
    owner: dict[str, Any] | None = None,
    dept: str | None = None,
) -> None:
    """Ask the authorization center (user-service); raise ScopeError when denied."""
    try:
        verdict = authz.check(action, requester, owner=owner, dept=dept)
    except authz.AuthzUnavailable as exc:
        raise ScopeError(
            "Chưa kiểm tra được quyền (dịch vụ phân quyền không trả lời), thử lại sau. "
            "Dữ liệu của chính bạn vẫn xem/tạo được bình thường."
        ) from exc
    if not verdict.get("allowed"):
        raise ScopeError(verdict.get("reason") or "Không có quyền.")


def check_scope(requester: dict[str, Any], owner: dict[str, Any]) -> None:
    """Own data is always allowed; anything else is decided by user-service."""
    if requester.get("record_id") and requester.get("record_id") == owner.get("record_id"):
        return
    if requester["open_id"] and requester["open_id"] == owner["open_id"]:
        return
    require_authz("access_person", requester, owner=owner)


def resolve_people(lark: Lark, requester: str, owner: str | None) -> tuple[dict, dict]:
    if not requester:
        raise ScopeError("Thiếu requester: truyền email của người dùng hiện tại")
    req = resolve_staff(lark, requester, "người dùng")
    own = req if not owner or owner.strip() in (requester.strip(), req["open_id"]) else resolve_staff(lark, owner, "người phụ trách")
    if not lark.row_rules:
        check_scope(req, own)
    return req, own


# ---------------------------------------------------------------- lookup


def _slim(kind: str, rec: dict[str, Any], lark: Lark) -> dict[str, Any]:
    f = rec.get("fields") or {}
    rid = rec.get("record_id")
    if kind == "deal":
        client_ids = link_ids(f.get("Client Name"))
        brand_ids = link_ids(f.get("Brand Name"))
        return {
            "record_id": rid,
            "name": text(f.get("Deal Name")),
            "stage": text(f.get("Stage")),
            "pic": [u["name"] for u in users(f.get("PIC (Person)"))],
            "client_id": client_ids[0] if client_ids else None,
            "brand_id": brand_ids[0] if brand_ids else None,
            "contact_ids": link_ids(f.get("Contact")),
            "expected_close": fmt_show(parse_dt(f.get("Expected Close Date") or f.get("Expected closing date"))),
        }
    if kind == "contact":
        client_ids = link_ids(f.get("Client"))
        return {
            "record_id": rid,
            "name": text(f.get("Họ tên")),
            "title": text(f.get("Chức vụ")),
            "email": text(f.get("Email")),
            "client_id": client_ids[0] if client_ids else None,
            "client_text": text(f.get("Khách hàng")),
        }
    if kind == "client":
        return {
            "record_id": rid,
            "name": text(f.get("Tên pháp nhân")),
            "code": text(f.get("Mã khách hàng")),
            "type": text(f.get("Client Type")),
        }
    return staff_slim(rec)


def _fill_client_names(lark: Lark, items: list[dict[str, Any]]) -> None:
    ids = {(T_CLIENT, i["client_id"]) for i in items if i.get("client_id")}
    ids |= {("brand", i["brand_id"]) for i in items if i.get("brand_id")}
    lark.prefetch(ids)
    for i in items:
        if "client_id" in i:
            i["client"] = _label(lark.get(T_CLIENT, i["client_id"]), "Tên pháp nhân", "Mã khách hàng") if i.get("client_id") else (i.get("client_text") or "")
        if i.get("brand_id"):
            i["brand"] = _label(lark.get("brand", i["brand_id"]), "name")


def crm_lookup(
    lark: Lark,
    kind: str,
    query: str,
    limit: int = 10,
    row_ok: Callable[[str, dict[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    """Name search. ``row_ok(table, record)`` drops rows outside the
    requester's scope (guard.Gate, Agent_CRM server)."""
    if kind not in _KINDS:
        raise ValueError(f"kind phải là một trong {sorted(_KINDS)}")
    limit = max(1, min(int(limit or 10), 20))
    hidden = 0
    if kind == "staff":
        items = staff_find(lark, query, limit + 1)  # one more tells whether the list is cut
        more, items = len(items) > limit, items[:limit]
    else:
        table, search_field = _KINDS[kind]
        found = lark.search(table, query, search_field, limit + 1)
        more, found = len(found) > limit, found[:limit]
        if row_ok is not None:
            kept = [r for r in found if row_ok(table, r)]
            hidden, found = len(found) - len(kept), kept
        items = [_slim(kind, r, lark) for r in found]
        _fill_client_names(lark, items)
    out = {"kind": kind, "query": query, "count": len(items), "has_more": more, "items": items}
    if hidden:
        out["hidden"] = hidden
        out["authz_note"] = f"{hidden} kết quả nằm ngoài phạm vi dữ liệu của người hỏi đã được bỏ ra."
    return out


def resolve_one(lark: Lark, kind: str, ref: str) -> dict[str, Any]:
    """A record id or a name → one slim record (raises LookupError_ otherwise)."""
    table, _ = _KINDS[kind]
    ref = (ref or "").strip()
    if ref.startswith("rec"):
        row = lark.get(table, ref)
        if not row:
            raise LookupError_(f"Không thấy {kind} {ref}", kind, ref, [])
        item = _slim(kind, row, lark)
        _fill_client_names(lark, [item])
        return item
    found = crm_lookup(lark, kind, ref, 5)["items"]
    if len(found) == 1:
        return found[0]
    exact = [i for i in found if i["name"].strip().lower() == ref.lower()]
    if len(exact) == 1:
        return exact[0]
    if not found:
        raise LookupError_(f"Không tìm thấy {kind} '{ref}'", kind, ref, [])
    raise LookupError_(
        f"'{ref}' khớp {len(found)} {kind}, cần chọn một",
        kind,
        ref,
        [{k: v for k, v in i.items() if k in ("record_id", "name", "client", "stage", "title", "email")} for i in found],
    )


# ---------------------------------------------------------------- list


def _date_conditions(field_name: str, start: datetime | None, end: datetime | None) -> list[list[Any]]:
    """Datetime fields accept only ==, >, <: widen by one minute for inclusive bounds."""
    conds: list[list[Any]] = []
    if start:
        conds.append([field_name, ">", fmt_write(start - timedelta(minutes=1))])
    if end:
        conds.append([field_name, "<", fmt_write(end + timedelta(minutes=1))])
    return conds


def _day_range(from_date: str | None, to_date: str | None, default_days: int) -> tuple[datetime, datetime]:
    start = parse_dt(from_date) if from_date else datetime.combine(now().date(), time(0, 0), TZ)
    if to_date:
        end = parse_dt(to_date)
        if end and len(str(to_date).strip()) <= 10:  # bare date = whole day
            end = end.replace(hour=23, minute=59)
    else:
        end = datetime.combine(start.date() + timedelta(days=default_days), time(23, 59), TZ)
    if end < start:
        raise ValueError("to_date phải sau from_date")
    return start, end


def _activity_view(rec: dict[str, Any], lark: Lark) -> dict[str, Any]:
    f = rec.get("fields") or {}
    deal_ids = link_ids(f.get("Deal"))
    contact_ids = link_ids(f.get("Contact"))
    deals = [lark.get(T_DEAL, d) for d in deal_ids]
    contacts = [lark.get(T_CONTACT, c) for c in contact_ids]
    client_ids: list[str] = []
    for row in deals:  # Deal.Client Name first, then Contact.Client
        client_ids += link_ids((row or {}).get("fields", {}).get("Client Name"))
    if not client_ids:
        for row in contacts:
            client_ids += link_ids((row or {}).get("fields", {}).get("Client"))
    client_ids = list(dict.fromkeys(client_ids))
    start, end = parse_dt(f.get("Bắt đầu")), parse_dt(f.get("Kết thúc"))
    return {
        "record_id": rec.get("record_id"),
        "title": text(f.get("Tiêu đề")),
        "type": text(f.get("Loại")),
        "status": text(f.get("Trạng thái")),
        "priority": text(f.get("Mức độ ưu tiên")),
        "start": fmt_show(start),
        "end": fmt_show(end),
        "start_raw": fmt_write(start) if start else None,
        "end_raw": fmt_write(end) if end else None,
        "owner": [u["name"] for u in users(f.get("Người phụ trách"))],
        "deals": [{"record_id": i, "name": _label(r, "Deal Name")} for i, r in zip(deal_ids, deals)],
        "contacts": [{"record_id": i, "name": _label(r, "Họ tên")} for i, r in zip(contact_ids, contacts)],
        "clients": [
            {"record_id": c, "name": _label(lark.get(T_CLIENT, c), "Tên pháp nhân", "Mã khách hàng")}
            for c in client_ids
        ],
        "description": text(f.get("Mô tả"))[:300],
    }


def _prefetch_links(lark: Lark, recs: list[dict[str, Any]]) -> None:
    pairs: set[tuple[str, str]] = set()
    for r in recs:
        f = r.get("fields") or {}
        pairs |= {(T_DEAL, i) for i in link_ids(f.get("Deal"))}
        pairs |= {(T_CONTACT, i) for i in link_ids(f.get("Contact"))}
    lark.prefetch(pairs)
    clients: set[tuple[str, str]] = set()
    for table, rid in pairs:
        row = lark.get(table, rid) or {}
        fname = "Client Name" if table == T_DEAL else "Client"
        clients |= {(T_CLIENT, c) for c in link_ids((row.get("fields") or {}).get(fname))}
    lark.prefetch(clients)


def owner_activities(
    lark: Lark,
    owner_open_id: str,
    start: datetime | None,
    end: datetime | None,
    extra: list[list[Any]] | None = None,
) -> list[dict[str, Any]]:
    conds: list[list[Any]] = [["Người phụ trách", "intersects", [owner_open_id]]]
    conds += _date_conditions("Bắt đầu", start, end)
    conds += extra or []
    return lark.list(T_ACTIVITY, conds, limit=MAX_LIST)


def activity_list(
    lark: Lark,
    *,
    requester: str,
    owner: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    deal: str | None = None,
    contact: str | None = None,
    status: str | None = None,
    include_completed: bool = True,
    limit: int = 50,
) -> dict[str, Any]:
    req, own = resolve_people(lark, requester, owner)
    start, end = _day_range(from_date, to_date, default_days=7)
    extra: list[list[Any]] = []
    deal_rec = resolve_one(lark, "deal", deal) if deal else None
    contact_rec = resolve_one(lark, "contact", contact) if contact else None
    if deal_rec:
        extra.append(["Deal", "intersects", [deal_rec["record_id"]]])
    if contact_rec:
        extra.append(["Contact", "intersects", [contact_rec["record_id"]]])
    if status:
        if status not in STATUSES:
            raise ValueError(f"status phải là một trong {STATUSES}")
        extra.append(["Trạng thái", "intersects", [status]])
    elif not include_completed:
        extra.append(["Trạng thái", "disjoint", [DONE]])
    recs = owner_activities(lark, own["open_id"], start, end, extra)
    recs.sort(key=lambda r: parse_dt((r.get("fields") or {}).get("Bắt đầu")) or start)
    truncated = len(recs) > limit
    recs = recs[: max(1, min(int(limit or 50), MAX_LIST))]
    _prefetch_links(lark, recs)
    return {
        "owner": {k: own[k] for k in ("name", "email", "dept")},
        "requester": req["name"],
        "range": {"from": fmt_show(start), "to": fmt_show(end)},
        "as_of": fmt_show(now()),
        "count": len(recs),
        "truncated": truncated,
        "items": [_activity_view(r, lark) for r in recs],
    }


# ---------------------------------------------------------------- upsert


def _overlaps(a0: datetime, a1: datetime, b0: datetime, b1: datetime) -> bool:
    return a0 < b1 and b0 < a1


def find_conflicts(
    lark: Lark, owner_open_id: str, start: datetime, end: datetime, ignore_id: str | None = None
) -> list[dict[str, Any]]:
    day0 = datetime.combine(start.date(), time(0, 0), TZ) - timedelta(days=1)
    day1 = datetime.combine(end.date(), time(23, 59), TZ)
    out = []
    for r in owner_activities(lark, owner_open_id, day0, day1, [["Trạng thái", "disjoint", [DONE]]]):
        if r.get("record_id") == ignore_id:
            continue
        f = r.get("fields") or {}
        s, e = parse_dt(f.get("Bắt đầu")), parse_dt(f.get("Kết thúc"))
        if not s:
            continue
        e = e or s + timedelta(minutes=DEFAULT_DURATION_MIN)
        if _overlaps(start, end, s, e):
            out.append({"record_id": r.get("record_id"), "title": text(f.get("Tiêu đề")), "start": fmt_show(s), "end": fmt_show(e)})
    return out


def _choice(value: str | None, allowed: tuple[str, ...], name: str) -> list[str] | None:
    if value in (None, ""):
        return None
    for a in allowed:
        if a.lower() == str(value).strip().lower():
            return [a]
    raise ValueError(f"{name} phải là một trong {allowed}, nhận được {value!r}")


def activity_upsert(
    lark: Lark,
    *,
    requester: str,
    title: str | None = None,
    type: str | None = None,  # noqa: A002 — MCP argument name
    start: str | None = None,
    end: str | None = None,
    duration_min: int | None = None,
    owner: str | None = None,
    deal: str | None = None,
    contact: str | None = None,
    priority: str | None = None,
    status: str | None = None,
    description: str | None = None,
    record_id: str | None = None,
    dry_run: bool = True,
    allow_conflict: bool = False,
) -> dict[str, Any]:
    existing = lark.get(T_ACTIVITY, record_id) if record_id else None
    if record_id and not existing:
        raise ValueError(f"Không thấy activity {record_id}")
    old = (existing or {}).get("fields") or {}

    # Owner: explicit, else the existing one (update), else the requester.
    owner_given = bool(owner)
    if not owner and old:
        cur = users(old.get("Người phụ trách"))
        owner = cur[0]["open_id"] if cur else None
    req, own = resolve_people(lark, requester, owner)

    if not record_id and not (title or "").strip():
        raise ValueError("Thiếu title (Tiêu đề) cho lịch mới")
    if not record_id and not start:
        raise ValueError("Thiếu start: hỏi người dùng giờ bắt đầu, hoặc dùng activity_list(mode='free_slots')")

    fields: dict[str, Any] = {}
    if title:
        fields["Tiêu đề"] = title.strip()
    if description is not None:
        fields["Mô tả"] = description
    for key, val, allowed, name in (
        ("Loại", type or (None if record_id else "Meeting"), TYPES, "type"),
        ("Trạng thái", status or (None if record_id else "Not Started"), STATUSES, "status"),
        ("Mức độ ưu tiên", priority or (None if record_id else "Normal"), PRIORITIES, "priority"),
    ):
        choice = _choice(val, allowed, name)
        if choice:
            fields[key] = choice

    s = parse_dt(start) if start else parse_dt(old.get("Bắt đầu"))
    e = parse_dt(end) if end else None
    if s and not e:
        old_s, old_e = parse_dt(old.get("Bắt đầu")), parse_dt(old.get("Kết thúc"))
        keep = (old_e - old_s) if (start and old_s and old_e) else None
        e = s + (keep or timedelta(minutes=int(duration_min or DEFAULT_DURATION_MIN)))
    if s and e and e <= s:
        raise ValueError("Giờ kết thúc phải sau giờ bắt đầu")
    if start:
        fields["Bắt đầu"] = fmt_write(s)
    if start or end:
        fields["Kết thúc"] = fmt_write(e)

    if owner_given or not record_id:
        fields["Người phụ trách"] = [{"id": own["open_id"]}]

    warnings: list[str] = []
    deal_rec = resolve_one(lark, "deal", deal) if deal else None
    contact_rec = resolve_one(lark, "contact", contact) if contact else None
    if deal_rec:
        fields["Deal"] = [{"id": deal_rec["record_id"]}]
    if contact_rec:
        fields["Contact"] = [{"id": contact_rec["record_id"]}]
    if (
        deal_rec
        and contact_rec
        and deal_rec.get("client_id")
        and contact_rec.get("client_id")
        and deal_rec["client_id"] != contact_rec["client_id"]
    ):
        warnings.append(
            f"Contact {contact_rec['name']} thuộc khách {contact_rec.get('client') or '?'}, "
            f"khác khách của deal {deal_rec['name']} ({deal_rec.get('client') or '?'})"
        )
    if deal_rec and not deal_rec.get("client_id"):
        warnings.append(f"Deal {deal_rec['name']} chưa gắn Client")
    if not deal_rec and not contact_rec and not record_id:
        warnings.append("Lịch chưa gắn Deal hay Contact: sẽ không biết thuộc khách hàng nào")

    conflicts: list[dict[str, Any]] = []
    if s and e and (start or end or owner_given):
        conflicts = find_conflicts(lark, own["open_id"], s, e, ignore_id=record_id)
    if s and s < now() and start:
        warnings.append("Giờ bắt đầu đã qua")

    client = (deal_rec or {}).get("client") or (contact_rec or {}).get("client") or ""
    preview = {
        "action": "update" if record_id else "create",
        "record_id": record_id,
        "title": fields.get("Tiêu đề") or text(old.get("Tiêu đề")),
        "type": first(fields.get("Loại")) or text(old.get("Loại")),
        "start": fmt_show(s),
        "end": fmt_show(e),
        "owner": own["name"],
        "deal": (deal_rec or {}).get("name"),
        "contact": (contact_rec or {}).get("name"),
        "client": client,
        "status": first(fields.get("Trạng thái")) or text(old.get("Trạng thái")),
        "priority": first(fields.get("Mức độ ưu tiên")) or text(old.get("Mức độ ưu tiên")),
    }
    result: dict[str, Any] = {
        "dry_run": dry_run,
        "requester": req["name"],
        "preview": preview,
        "fields": fields,
        "conflicts": conflicts,
        "warnings": warnings,
    }
    if lark.write_check is not None:
        lark.write_check(T_ACTIVITY, fields, record_id)
    if dry_run:
        result["next"] = "Trình bày preview, chờ người dùng xác nhận rồi gọi lại với dry_run=false"
        return result
    if conflicts and not allow_conflict:
        result["written"] = False
        result["error"] = "conflict"
        result["next"] = "Trùng giờ: hỏi người dùng đổi giờ, hoặc gọi lại với allow_conflict=true nếu họ đồng ý"
        return result

    raw = lark.mutate_fn(lark.catalog, T_ACTIVITY, fields, record_id=record_id, dry_run=False)
    new_id = record_id or _created_id(raw)
    result["written"] = True
    result["record_id"] = new_id
    if new_id:
        lark._labels.pop((T_ACTIVITY, new_id), None)
        row = lark.get(T_ACTIVITY, new_id)
        if row:
            _prefetch_links(lark, [row])
            result["saved"] = _activity_view(row, lark)
            from . import calendar_sync

            if calendar_sync.sync_enabled():
                result["calendar"] = calendar_sync.sync_activity(result["saved"], own["open_id"])
    return result


def _created_id(raw: Any) -> str | None:
    """Find the new record id in a +record-batch-create response."""
    if isinstance(raw, dict):
        data = raw.get("data", raw)
        for key in ("record_id_list", "record_ids"):
            ids = data.get(key) if isinstance(data, dict) else None
            if ids:
                return ids[0]
        recs = data.get("records") if isinstance(data, dict) else None
        if isinstance(recs, list) and recs:
            r0 = recs[0]
            return r0.get("record_id") if isinstance(r0, dict) else None
    s = json.dumps(raw, ensure_ascii=False) if not isinstance(raw, str) else raw
    import re

    m = re.search(r"\brec[A-Za-z0-9]{8,}\b", s)
    return m.group(0) if m else None


# ---------------------------------------------------------------- free slots


def free_slots(
    busy: list[tuple[datetime, datetime]],
    start: datetime,
    end: datetime,
    duration: timedelta,
    count: int,
    step: timedelta = timedelta(minutes=30),
    not_before: datetime | None = None,
) -> list[tuple[datetime, datetime]]:
    busy = sorted(busy)
    out: list[tuple[datetime, datetime]] = []
    day: date = start.date()
    floor = max(start, not_before) if not_before else start
    while day <= end.date() and len(out) < count:
        if day.weekday() in WORK_DAYS:
            for b0, b1 in WORK_BLOCKS:
                t = datetime.combine(day, b0, TZ)
                block_end = datetime.combine(day, b1, TZ)
                if t < floor:  # round up to the next step after `floor`
                    gap = (floor - t).total_seconds()
                    n = int(-(-gap // step.total_seconds()))
                    t = t + n * step
                while t + duration <= block_end and len(out) < count:
                    if t + duration > end:
                        break
                    if not any(_overlaps(t, t + duration, s, e) for s, e in busy):
                        out.append((t, t + duration))
                        t = t + duration
                    else:
                        t = t + step
        day += timedelta(days=1)
    return out


def activity_suggest_slots(
    lark: Lark,
    *,
    requester: str,
    owner: str | None = None,
    from_date: str | None = None,
    to_date: str | None = None,
    duration_min: int = DEFAULT_DURATION_MIN,
    count: int = 3,
) -> dict[str, Any]:
    req, own = resolve_people(lark, requester, owner)
    start, end = _day_range(from_date, to_date, default_days=7)
    duration = timedelta(minutes=max(15, min(int(duration_min or DEFAULT_DURATION_MIN), 480)))
    recs = owner_activities(
        lark,
        own["open_id"],
        start - timedelta(days=1),
        end,
        [["Trạng thái", "disjoint", [DONE]]],
    )
    busy = []
    for r in recs:
        f = r.get("fields") or {}
        s = parse_dt(f.get("Bắt đầu"))
        if s:
            busy.append((s, parse_dt(f.get("Kết thúc")) or s + timedelta(minutes=DEFAULT_DURATION_MIN)))
    from . import calendar_sync

    calendar_busy = calendar_sync.busy_intervals(own["open_id"], start, end) if calendar_sync.freebusy_enabled() else []
    busy += calendar_busy
    slots = free_slots(busy, start, end, duration, max(1, min(int(count or 3), 10)), not_before=now())
    return {
        "owner": {k: own[k] for k in ("name", "email", "dept")},
        "requester": req["name"],
        "range": {"from": fmt_show(start), "to": fmt_show(end)},
        "working_hours": "T2–T6 08:30–12:00, 13:30–17:30 (giờ VN)",
        "busy_count": len(busy),
        "slots": [{"start": fmt_write(a), "end": fmt_write(b), "label": f"{fmt_show(a)}–{b.strftime('%H:%M')}"} for a, b in slots],
        "calendar_busy_count": len(calendar_busy),
        "note": (
            "Dựa trên bảng Activity và lịch bận trên Lark Calendar."
            if calendar_sync.freebusy_enabled()
            else "Chỉ dựa trên bảng Activity, chưa đọc Lark Calendar."
        ),
    }
