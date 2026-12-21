"""Mirror Activity rows to Lark Calendar and read real free/busy. Off by default.

- ``AWING_CALENDAR_SYNC=1``: after ``activity_upsert`` writes, create (or update)
  one calendar event on the app's calendar and invite the activity owner.
- ``AWING_CALENDAR_FREEBUSY=1``: ``activity_list(mode="free_slots")`` also subtracts the
  owner's busy time from Lark Calendar.
- ``AWING_CALENDAR_AS`` (default ``bot``): lark-cli identity for calendar calls.
- ``AWING_CALENDAR_MAP``: JSON file activity record_id -> event_id (the Base is
  not changed: no event-id column). Default ``~/.local/share/awing-base/calendar_map.json``.

Every call is best-effort: a calendar failure never fails the CRM write; it is
reported as ``calendar.error`` in the tool result.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from .activity import TZ, parse_dt

_lock = threading.Lock()


def _flag(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "on")


def sync_enabled() -> bool:
    return _flag("AWING_CALENDAR_SYNC")


def freebusy_enabled() -> bool:
    return _flag("AWING_CALENDAR_FREEBUSY")


def _identity() -> str:
    return os.environ.get("AWING_CALENDAR_AS", "bot").strip() or "bot"


def _map_path() -> Path:
    raw = os.environ.get("AWING_CALENDAR_MAP") or "~/.local/share/awing-base/calendar_map.json"
    return Path(raw).expanduser()


def _load_map() -> dict[str, str]:
    path = _map_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_map(data: dict[str, str]) -> None:
    path = _map_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def event_for(record_id: str) -> str | None:
    with _lock:
        return _load_map().get(record_id)


def _remember(record_id: str, event_id: str) -> None:
    with _lock:
        data = _load_map()
        data[record_id] = event_id
        _save_map(data)


def _find_key(node: Any, key: str) -> Any:
    if isinstance(node, dict):
        if node.get(key):
            return node[key]
        for v in node.values():
            found = _find_key(v, key)
            if found:
                return found
    elif isinstance(node, list):
        for v in node:
            found = _find_key(v, key)
            if found:
                return found
    return None


def _iso(value: str | None) -> str | None:
    dt = parse_dt(value) if value else None
    return dt.astimezone(TZ).isoformat() if dt else None


def _description(view: dict[str, Any]) -> str:
    lines = []
    for label, key in (("Deal", "deals"), ("Người liên hệ", "contacts"), ("Khách hàng", "clients")):
        names = [i.get("name") for i in view.get(key) or [] if i.get("name")]
        if names:
            lines.append(f"**{label}:** {', '.join(names)}")
    if view.get("description"):
        lines.append(view["description"])
    lines.append(f"_Tạo từ CRM Activity {view.get('record_id')}_")
    return "\n\n".join(lines)


def sync_activity(view: dict[str, Any], owner_open_id: str, run: Callable[..., dict] | None = None) -> dict[str, Any]:
    """Create or update the event mirroring one saved activity view."""
    from .lark_io import run_lark_cli

    run = run or run_lark_cli
    record_id = view.get("record_id") or ""
    start, end = _iso(view.get("start_raw")), _iso(view.get("end_raw"))
    if not record_id or not start or not end:
        return {"synced": False, "reason": "thiếu record_id hoặc giờ"}
    title = f"[{view.get('type') or 'CRM'}] {view.get('title') or ''}".strip()
    event_id = event_for(record_id)
    common = ["--as", _identity(), "--summary", title, "--start", start, "--end", end, "--description", _description(view), "--json"]
    try:
        if event_id:
            run("calendar", "+update", "--event-id", event_id, *common)
            return {"synced": True, "action": "updated", "event_id": event_id}
        out = run("calendar", "+create", "--attendee-ids", owner_open_id, *common)
        new_id = _find_key(out, "event_id")
        if new_id:
            _remember(record_id, str(new_id))
        return {"synced": bool(new_id), "action": "created", "event_id": new_id}
    except Exception as exc:  # noqa: BLE001 — never fail the CRM write
        return {"synced": False, "error": str(exc)[:300]}


def busy_intervals(
    owner_open_id: str, start: datetime, end: datetime, run: Callable[..., dict] | None = None
) -> list[tuple[datetime, datetime]]:
    """The owner's merged busy blocks from Lark Calendar ([] on any failure)."""
    from .lark_io import run_lark_cli

    run = run or run_lark_cli
    try:
        out = run(
            "calendar", "+freebusy", "--as", _identity(), "--user-id", owner_open_id,
            "--start", start.astimezone(TZ).isoformat(), "--end", end.astimezone(TZ).isoformat(),
            "--type", "busy", "--json",
        )
    except Exception:  # noqa: BLE001
        return []
    found: list[tuple[datetime, datetime]] = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            s = node.get("start_time") or node.get("start")
            e = node.get("end_time") or node.get("end")
            if isinstance(s, (str, int)) and isinstance(e, (str, int)):
                try:
                    ds, de = _to_dt(s), _to_dt(e)
                    if ds and de and de > ds:
                        found.append((ds, de))
                        return
                except ValueError:
                    pass
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(out)
    return found


def _to_dt(value: str | int) -> datetime | None:
    if isinstance(value, int) or (isinstance(value, str) and value.isdigit()):
        n = int(value)
        return datetime.fromtimestamp(n / 1000 if n > 10**11 else n, tz=TZ)
    return parse_dt(value)
