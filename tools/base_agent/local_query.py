"""A data_query DSL run over rows already read (guard: rows the requester's
Base roles let them see).

Used when the role filters cannot be added to the Lark query: Lark's
data_query refuses more than one person-column condition in one filter
("failed to convert user open_id to internal id"), and nested and/or groups
do not fit its one level. Supports dimensions, measures (sum, avg, min, max,
count, count_all, distinct_count), the query's own filters (one level,
is/isNot/contains/doesNotContain/isEmpty/isNotEmpty/comparisons; no date
keywords), sort and pagination.limit. Results have Lark's shape:
``main_data: [{alias: {"value": ...}}]``.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

DATE_KEYWORDS = {"ExactDate", "Today", "Tomorrow", "Yesterday", "CurrentWeek", "LastWeek", "CurrentMonth",
                 "LastMonth", "TheLastWeek", "TheNextWeek", "TheLastMonth", "TheNextMonth"}


class Unsupported(ValueError):
    """The query uses something this runner cannot do faithfully."""


def _display(value: Any) -> str:
    if value in (None, "", [], {}):
        return ""
    if isinstance(value, list):
        return ", ".join(s for s in (_display(v) for v in value) if s)
    if isinstance(value, dict):
        for k in ("name", "text", "value", "id"):
            if value.get(k) not in (None, ""):
                return _display(value[k])
        return ""
    return str(value)


def _numbers(value: Any) -> list[float]:
    if value in (None, "", [], {}):
        return []
    if isinstance(value, list):
        return [n for v in value for n in _numbers(v)]
    if isinstance(value, dict):
        return _numbers(value.get("value"))
    if isinstance(value, bool):
        return [float(value)]
    try:
        return [float(str(value).replace(",", ""))]
    except ValueError:
        return []


def check(dsl: dict[str, Any]) -> None:
    for c in (dsl.get("filters") or {}).get("conditions") or []:
        vals = c.get("value") or []
        if vals and str(vals[0]) in DATE_KEYWORDS:
            raise Unsupported("date keyword filters")
    for m in dsl.get("measures") or []:
        if m.get("aggregation") not in ("sum", "avg", "min", "max", "count", "count_all", "distinct_count"):
            raise Unsupported(f"aggregation {m.get('aggregation')}")


def run(dsl: dict[str, Any], rows: list[dict[str, Any]], match: Callable[[dict[str, Any], dict[str, Any]], bool]) -> dict[str, Any]:
    """``match(filter, fields)``: one guard-style filter on one row."""
    check(dsl)
    flt = dsl.get("filters") or {}
    conds = [
        {"field": c.get("field_name") or "", "op": c.get("operator") or "", "values": [str(v) for v in c.get("value") or []], "me": False}
        for c in flt.get("conditions") or []
        if isinstance(c, dict)
    ]
    conj = (flt.get("conjunction") or "and").lower()
    if conds:
        keep = all if conj == "and" else any
        rows = [r for r in rows if keep(match(c, r.get("fields") or {}) for c in conds)]
    dims = [d for d in dsl.get("dimensions") or [] if isinstance(d, dict)]
    measures = [m for m in dsl.get("measures") or [] if isinstance(m, dict)]
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for r in rows:
        f = r.get("fields") or {}
        groups.setdefault(tuple(_display(f.get(d["field_name"])) for d in dims), []).append(f)
    if not dims and not groups:
        groups[()] = []
    out = []
    for key, members in groups.items():
        row: dict[str, Any] = {}
        for d, v in zip(dims, key):
            row[d.get("alias") or d["field_name"]] = {"value": v}
        for m in measures:
            agg, name = m["aggregation"], m.get("field_name")
            if agg == "count_all":
                val: Any = len(members)
            elif agg == "count":
                val = sum(1 for f in members if _display(f.get(name)) != "")
            elif agg == "distinct_count":
                val = len({_display(f.get(name)) for f in members if _display(f.get(name)) != ""})
            else:
                nums = [n for f in members for n in _numbers(f.get(name))]
                if not nums:
                    val = None
                elif agg == "sum":
                    val = sum(nums)
                elif agg == "avg":
                    val = sum(nums) / len(nums)
                elif agg == "min":
                    val = min(nums)
                else:
                    val = max(nums)
            row[m.get("alias") or f"{agg}_{name}"] = {"value": val}
        out.append(row)
    for s in reversed(dsl.get("sort") or []):
        alias = s.get("field_name")
        desc = (s.get("order") or "asc").lower() == "desc"

        def sort_key(r: dict[str, Any], alias: str = alias) -> tuple:
            v = (r.get(alias) or {}).get("value")
            return (v is None, isinstance(v, str), v if v is not None else 0)

        out.sort(key=sort_key, reverse=desc)
    limit = int(((dsl.get("pagination") or {}).get("limit")) or 5000)
    return {"main_data": out[:limit], "computed_locally": True, "rows_scanned": len(rows)}
