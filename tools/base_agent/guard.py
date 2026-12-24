"""Row-level CRM authorization for the tools, from the Lark Base roles.

On when ``AWING_AUTHZ_ENFORCE=1`` (the server Agent_CRM uses); off, every tool
behaves as before (Cursor, scripts).

The rules are the advanced-permission roles set on the CRM Base. lark-frame
copies them into user-service, which turns the roles a person holds into
per-table rules (``authz.scope``: ``tables`` / ``defaults``, see user-service
crm_role_rules.py). This module applies them to rows, by Lark's semantics:

- table   no rule = no access (refused before any Lark call).
- read    a row is kept when one rule reads it: ``read_all``, or one of its
          ``read`` filter groups matches the row.
- columns ``fields`` per rule (edit | create | read | no_perm); columns no
          rule lets the requester see are removed (``hidden_fields``).
- write   update/delete need a rule whose ``edit`` group matches the row
          (``edit_all`` = any row) and, for delete, the ``delete`` operation;
          create needs ``add`` and the new row inside the edit group; every
          written column must be edit (create: edit or create).
- analytics  the read filters are added to the query's filters; when Lark
          cannot take them (more than one person-column condition, nested
          groups) the query runs in awing-base over the readable rows
          (local_query).

Filters on a person column with ``me`` mean the requester (open_id, or
their name for text lookups). ``CreatedUser`` is the table's created_by
column; on tables without one the creator is unknown, so that condition
never matches (the bot then shows less than Lark Base, never more).

No requester, or user-service down: everything is refused (fail closed).
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from typing import Any

from . import authz

NO_REQUESTER = "Thiếu requester: truyền email của người dùng hiện tại (dòng \"Người dùng hiện tại\")."
UNAVAILABLE = "Chưa kiểm tra được quyền (dịch vụ phân quyền không trả lời), thử lại sau."
NO_TABLE = "Role của bạn trên Lark Base không có quyền với bảng {table}."
ANALYTICS_LOCAL = (
    "Truy vấn tổng hợp này dùng thứ chưa tính được trong phạm vi role của bạn ({what}); "
    "bỏ phần đó khỏi dsl_json hoặc dùng base_record_read."
)
ANALYTICS_FIELD = "Role của bạn trên Lark Base không cho xem cột {field} của bảng {table}."
WRITE_FIELD = "Role của bạn trên Lark Base không cho {action} cột {field} của bảng {table}."
NO_OP = "Role của bạn trên Lark Base không cho {action} dòng trong bảng {table}."

SYSTEM_TYPES = {"created_at", "created_by", "updated_at", "modified_at", "updated_by", "modified_by"}
CREATOR_TYPES = {"created_by"}
USER_TYPES = {"user", "created_by", "modified_by", "updated_by"}


class Denied(ValueError):
    """The requester may not read or write this; the message is for the user."""


def enforced() -> bool:
    return (os.environ.get("AWING_AUTHZ_ENFORCE") or "").strip().lower() in ("1", "true", "yes", "on")


# ------------------------------------------------------------ table facts


def table_name(catalog: dict[str, Any], key: str) -> str:
    """Catalog key -> the Lark table name the roles use."""
    from .table_ref import load_inventory

    row = (load_inventory(catalog).get("tables") or {}).get(key) or (catalog.get("tables") or {}).get(key) or {}
    return str(row.get("display_name") or key)


@lru_cache(maxsize=64)
def _field_types(base_token: str, table_id: str, identity: str) -> tuple[tuple[str, str], ...]:
    from .table_ref import live_fields

    fields = live_fields({"base_token": base_token, "identity_default": identity}, table_id)
    return tuple((str(f.get("name") or f.get("field_name") or ""), str(f.get("type") or "")) for f in fields)


def field_types(catalog: dict[str, Any], key: str) -> dict[str, str]:
    """Column name -> Lark type of a table (cached per process)."""
    from .table_ref import resolve_table_ref

    try:
        ref = resolve_table_ref(catalog, key)
        return dict(_field_types(catalog["base_token"], ref["table_id"], catalog.get("identity_default", "bot")))
    except Exception:  # noqa: BLE001 — unknown types only make filters stricter
        return {}


def _cell(value: Any) -> tuple[set[str], set[str]]:
    """Any cell -> (ids, texts). Texts keep their case: Lark compares
    option and text values case-sensitively ("Won" does not match "WON")."""
    ids: set[str] = set()
    texts: set[str] = set()

    def walk(v: Any) -> None:
        if v in (None, "", [], {}):
            return
        if isinstance(v, list):
            for x in v:
                walk(x)
            return
        if isinstance(v, dict):
            for k in ("id", "open_id", "record_id"):
                if v.get(k):
                    ids.add(str(v[k]))
            for k in ("name", "text", "en_name", "email"):
                if v.get(k):
                    texts.add(str(v[k]).strip())
            if "value" in v:
                walk(v["value"])
            return
        texts.add(str(v).strip())

    walk(value)
    return ids, texts


def _number(texts: set[str]) -> float | None:
    for t in texts:
        try:
            return float(t.replace(",", ""))
        except ValueError:
            continue
    return None


# ------------------------------------------------------------ the gate


class Gate:
    """One tool call: the requester's role rules applied to one catalog."""

    def __init__(self, catalog: dict[str, Any], requester: str | None):
        self.catalog = catalog
        self.requester = (requester or "").strip()
        self.on = enforced()
        self._scope: dict[str, Any] | None = None
        self._why_no_scope = ""
        self._types: dict[str, dict[str, str]] = {}
        if self.on:
            if not self.requester:
                self._why_no_scope = NO_REQUESTER
            else:
                try:
                    self._scope = authz.scope(self.requester)
                except authz.AuthzUnavailable:
                    self._why_no_scope = UNAVAILABLE

    def require(self) -> None:
        """Enforcing: refuse when the requester or their rules are unknown."""
        if self.on and self._scope is None:
            raise Denied(self._why_no_scope or NO_REQUESTER)

    # ---------------------------------------------------------- rules

    def rules(self, key: str) -> list[dict[str, Any]]:
        if self._scope is None:
            return []
        name = table_name(self.catalog, key)
        out = list((self._scope.get("tables") or {}).get(name) or [])
        out += [d["rule"] for d in self._scope.get("defaults") or [] if name not in (d.get("except") or [])]
        return out

    def _types_of(self, key: str) -> dict[str, str]:
        if key not in self._types:
            self._types[key] = field_types(self.catalog, key)
        return self._types[key]

    def _creator_cols(self, key: str, rec_types: dict[str, str] | None = None) -> list[str]:
        types = {**self._types_of(key), **(rec_types or {})}
        return [n for n, t in types.items() if t in CREATOR_TYPES]

    def _message(self, key: str) -> str:
        if self._scope is None:
            return self._why_no_scope or NO_REQUESTER
        return self._scope.get(key) or "Không có quyền."

    def needed_fields(self, key: str) -> list[str]:
        """Columns the rules read: fetch them even when the caller projects."""
        names: list[str] = []
        for rule in self.rules(key):
            for g in list(rule.get("read") or []) + ([rule["edit"]] if rule.get("edit") else []):
                for r in g["rules"]:
                    for f in r["filters"]:
                        if f["field"] == "CreatedUser":
                            names += self._creator_cols(key)
                        else:
                            names.append(f["field"])
        return list(dict.fromkeys(n for n in names if n))

    # ---------------------------------------------------------- matching

    def _match(self, key: str, f: dict[str, Any], fields: dict[str, Any], types: dict[str, str], creating: bool) -> bool:
        if f.get("invalid"):
            return False
        op = f.get("op") or ""
        if f["field"] == "CreatedUser":
            if creating:
                return op in ("is", "contains") if f.get("me") else False
            cols = self._creator_cols(key, types)
            if not cols:
                return False  # creator unknown on this table
            cell: Any = [fields.get(c) for c in cols]
        else:
            cell = fields.get(f["field"])
        ids, texts = _cell(cell)
        if op == "isEmpty":
            return not ids and not texts
        if op == "isNotEmpty":
            return bool(ids or texts)
        if f.get("me"):
            me = (self._scope or {}).get("me") or {}
            names = {n.strip().lower() for n in me.get("names") or [] if n}
            if me.get("email"):
                names.add(me["email"].lower())
            # identity, not a value: a lookup shows the person's name in any case
            hit = bool(me.get("open_id") and me["open_id"] in ids) or bool({t.lower() for t in texts} & names)
        else:
            vals = [v.strip() for v in f.get("values") or []]
            raw = set(f.get("values") or [])
            if op in ("is", "isNot"):
                hit = bool(texts & set(vals)) or bool(ids & raw)
            elif op in ("contains", "doesNotContain"):
                hit = any(v and v in t for v in vals for t in texts) or bool(ids & raw)
            elif op in ("isGreater", "isGreaterEqual", "isLess", "isLessEqual"):
                x, y = _number(texts), _number(set(vals))
                if x is None or y is None:
                    return False
                return {"isGreater": x > y, "isGreaterEqual": x >= y, "isLess": x < y, "isLessEqual": x <= y}[op]
            else:
                return False  # unknown operator: no match (fail closed)
        if op in ("isNot", "doesNotContain"):
            return not hit
        if op in ("is", "contains"):
            return hit
        return False

    def _group(self, key: str, g: dict[str, Any] | None, fields: dict[str, Any], types: dict[str, str], creating: bool = False) -> bool:
        if not g:
            return False
        results = []
        for r in g["rules"]:
            hits = [self._match(key, f, fields, types, creating) for f in r["filters"]]
            results.append(all(hits) if r.get("conj") == "and" else any(hits))
        return all(results) if g.get("conj") == "and" else any(results)

    def _readable(self, key: str, rule: dict[str, Any], fields: dict[str, Any], types: dict[str, str]) -> bool:
        return bool(rule.get("read_all")) or any(self._group(key, g, fields, types) for g in rule.get("read") or [])

    def _editable(self, key: str, rule: dict[str, Any], fields: dict[str, Any], types: dict[str, str], creating: bool = False) -> bool:
        if rule.get("perm") not in ("edit", "manage"):
            return False
        return bool(rule.get("edit_all")) or self._group(key, rule.get("edit"), fields, types, creating)

    @staticmethod
    def _field_perm(rule: dict[str, Any], field: str, ftype: str) -> str:
        mode = rule.get("field_mode") or "all_edit"
        if mode == "no_perm":
            return "no_perm"
        if mode == "all_read":
            return "read"
        if mode != "specify":
            return "edit"
        perms = rule.get("fields") or {}
        if field in perms:
            return perms[field]
        return "read" if ftype in SYSTEM_TYPES else "no_perm"

    # ---------------------------------------------------------- reads

    def table(self, key: str) -> None:
        """Refuse a table the requester's roles do not open (before any Lark call)."""
        if not self.on:
            return
        if self._scope is None:
            raise Denied(self._why_no_scope or NO_REQUESTER)
        if not self.rules(key):
            if not self._scope.get("roles"):
                raise Denied(self._message("blocked"))
            raise Denied(NO_TABLE.format(table=table_name(self.catalog, key)))

    def row(self, key: str, rec: dict[str, Any]) -> dict[str, Any] | None:
        """One record -> the record as the requester may see it, or None."""
        if not self.on:
            return rec
        fields = rec.get("fields") if isinstance(rec.get("fields"), dict) else {}
        types = {**self._types_of(key), **(rec.get("field_types") or {})}
        readers = [r for r in self.rules(key) if self._readable(key, r, fields, types)]
        if not readers:
            return None
        hidden = [
            name for name in fields
            if all(self._field_perm(r, name, types.get(name, "")) == "no_perm" for r in readers)
        ]
        if not hidden:
            return rec
        out = dict(rec)
        out["fields"] = {k: v for k, v in fields.items() if k not in hidden}
        if isinstance(rec.get("field_types"), dict):
            out["field_types"] = {k: v for k, v in rec["field_types"].items() if k not in hidden}
        out["hidden_fields"] = hidden
        return out

    def rows(self, key: str, records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
        kept = [r for r in (self.row(key, rec) for rec in records) if r is not None]
        return kept, len(records) - len(kept)

    def note(self, hidden: int) -> str:
        return f"{hidden} dòng nằm ngoài phạm vi role của người hỏi trên Lark Base đã được bỏ ra." if hidden else ""

    def one(self, key: str, rec: dict[str, Any]) -> dict[str, Any]:
        """A single record the caller asked for by id: the record, or Denied."""
        self.table(key)
        out = self.row(key, rec)
        if out is None:
            raise Denied(self._message("read_denied"))
        return out

    # ---------------------------------------------------------- push-down

    def _alternatives(self, key: str) -> tuple[str, list[dict[str, Any]]] | None:
        """The readable rows as one flat condition list (conj, filters);
        ("all", []) = every row; None = not expressible in one level."""
        rules = self.rules(key)
        if any(r.get("read_all") for r in rules):
            return "all", []
        flat: list[dict[str, Any]] = []
        groups = [g for r in rules for g in r.get("read") or []]
        if len(groups) == 1 and len(groups[0]["rules"]) == 1 and groups[0]["rules"][0].get("conj") == "and":
            return "and", list(groups[0]["rules"][0]["filters"])
        for g in groups:
            if g.get("conj") == "or" or len(g["rules"]) == 1:
                for r in g["rules"]:
                    if len(r["filters"]) == 1 or r.get("conj") == "or":
                        flat += r["filters"]
                    else:
                        return None
            else:
                return None
        return "or", flat

    def _conditions(self, key: str, filters: list[dict[str, Any]], dsl: bool) -> list[Any] | None:
        """Role filters -> list-filter tuples / DSL conditions; None = cannot."""
        me = (self._scope or {}).get("me") or {}
        types = self._types_of(key)
        out: list[Any] = []
        for f in filters:
            if f.get("invalid"):
                continue  # never matches: leave it out of an OR
            cols = self._creator_cols(key) if f["field"] == "CreatedUser" else [f["field"]]
            for col in cols:
                ftype = types.get(col, "")
                op = f.get("op")
                if f.get("me"):
                    if ftype in USER_TYPES and me.get("open_id") and op in ("is", "contains"):
                        out.append(
                            {"field_name": col, "operator": "contains", "value": [me["open_id"]]}
                            if dsl
                            else [col, "intersects", [{"id": me["open_id"]}]]
                        )
                        continue
                    return None
                if ftype in ("select", "multi_select") and op in ("is", "contains") and f.get("values"):
                    out.append(
                        {"field_name": col, "operator": op if dsl else "is", "value": list(f["values"])}
                        if dsl
                        else [col, "intersects", list(f["values"])]
                    )
                    continue
                if dsl and op in ("is", "contains", "isEmpty", "isNotEmpty") and ftype in ("lookup", "formula", "text"):
                    out.append({"field_name": col, "operator": op, "value": list(f.get("values") or [])})
                    continue
                return None
        return out

    def list_filter(self, key: str, filter_json: str | None) -> str | None:
        """Push the readable rows into a list filter when it fits one level
        and the caller has no filter (fewer pages to drop); rows are still
        checked after."""
        if not self.on or self._scope is None or filter_json:
            return filter_json
        alt = self._alternatives(key)
        if not alt or alt[0] == "all":
            return filter_json
        conds = self._conditions(key, alt[1], dsl=False)
        if not conds:
            return filter_json
        return json.dumps({"logic": alt[0], "conditions": conds}, ensure_ascii=False)

    def bundle(self, payload: dict[str, Any]) -> dict[str, Any]:
        """cbc / cluster bundle: anchor must be readable; related rows filtered."""
        if not self.on or not isinstance(payload, dict) or "anchor" not in payload:
            return payload
        anchor = payload["anchor"]
        seen = self.one(anchor["table_key"], {"record_id": anchor.get("record_id"), "fields": anchor.get("fields") or {}})
        out = dict(payload)
        out["anchor"] = {**anchor, "fields": seen["fields"], **({"hidden_fields": seen["hidden_fields"]} if "hidden_fields" in seen else {})}
        hidden = 0
        related = {}
        for rkey, items in (payload.get("related") or {}).items():
            if not self.rules(rkey):
                related[rkey] = []
                hidden += len(items or [])
                continue
            kept, n = self.rows(rkey, items or [])
            related[rkey] = kept
            hidden += n
        out["related"] = related
        if hidden:
            out["authz_note"] = self.note(hidden)
        return out

    # ---------------------------------------------------------- analytics

    def analytics(self, key: str, dsl: dict[str, Any]) -> tuple[dict[str, Any], bool]:
        """An aggregate query -> (query, local). Lark runs the query with the
        role filters added (local False); when they cannot be added (more
        than one person-column condition, nested groups, the query's own
        filters in the way) the caller runs it over the readable rows
        (local True, local_query)."""
        if not self.on:
            return dsl, False
        self.table(key)
        name = table_name(self.catalog, key)
        rules = self.rules(key)
        types = self._types_of(key)
        used = set()
        for part in ("dimensions", "measures"):
            for d in dsl.get(part) or []:
                if isinstance(d, dict) and d.get("field_name"):
                    used.add(d["field_name"])
        for c in ((dsl.get("filters") or {}).get("conditions") or []):
            if isinstance(c, dict) and c.get("field_name"):
                used.add(c["field_name"])
        for field in sorted(used):
            if all(self._field_perm(r, field, types.get(field, "")) == "no_perm" for r in rules):
                raise Denied(ANALYTICS_FIELD.format(field=field, table=name))
        alt = self._alternatives(key)
        if alt is not None and alt[0] == "all":
            return dsl, False
        conds = self._conditions(key, alt[1], dsl=True) if alt else None
        if conds is not None and not conds:
            raise Denied(self._message("read_denied"))
        person = sum(1 for c in conds or [] if types.get(c["field_name"]) in USER_TYPES)
        if conds is None or person > 1:
            return dsl, True
        current = dsl.get("filters") or {}
        existing = [c for c in current.get("conditions") or [] if isinstance(c, dict)]
        out = dict(dsl)
        if not existing:
            out["filters"] = {"type": 1, "conjunction": alt[0], "conditions": conds}
            return out, False
        both_and = (current.get("conjunction") or "and") == "and" and (alt[0] == "and" or len(conds) == 1)
        person += sum(1 for c in existing if types.get(c.get("field_name")) in USER_TYPES)
        if not both_and or person > 1:
            return dsl, True
        out["filters"] = {"type": 1, "conjunction": "and", "conditions": existing + conds}
        return out, False

    def local_match(self, key: str) -> Any:
        """A query filter matcher for local_query on this table."""
        types = self._types_of(key)
        return lambda f, fields: self._match(key, f, fields, types, False)

    # ---------------------------------------------------------- writes

    def write(self, key: str, existing: dict[str, Any] | None, new_fields: dict[str, Any] | None) -> None:
        """Create (existing None) / update / delete (new_fields None) one row, or Denied."""
        if not self.on:
            return
        self.table(key)
        name = table_name(self.catalog, key)
        types = {**self._types_of(key), **((existing or {}).get("field_types") or {})}
        rules = self.rules(key)
        if existing is None:
            action, row, creating = "tạo", dict(new_fields or {}), True
            candidates = [r for r in rules if "add" in (r.get("ops") or []) or r.get("perm") == "manage"]
            if not candidates:
                raise Denied(NO_OP.format(action="tạo", table=name))
        else:
            row, creating = dict(existing.get("fields") or {}), False
            if new_fields is None:
                action = "xoá"
                candidates = [r for r in rules if "delete" in (r.get("ops") or []) or r.get("perm") == "manage"]
                if not candidates:
                    raise Denied(NO_OP.format(action="xoá", table=name))
            else:
                action, candidates = "sửa", rules
        allowed = [r for r in candidates if self._editable(key, r, row, types, creating)]
        if not allowed:
            raise Denied(self._message("write_denied"))
        need = ("edit", "create") if creating else ("edit",)
        for field in (new_fields or {}):
            if not any(self._field_perm(r, field, types.get(field, "")) in need for r in allowed):
                raise Denied(WRITE_FIELD.format(action=action, field=field, table=name))


def guarded_lark(catalog: dict[str, Any], gate: Gate, exempt: tuple[str, ...] = ()):
    """An activity.Lark whose list/search/get/mutate apply the gate.

    Rows outside the requester's roles are dropped (a list page reports the
    rows Lark returned as ``raw_count`` so paging goes on); a row that may
    not be read is "not found"; a write is checked first. ``exempt`` tables
    are read as is (Staff, to resolve who asks / for whom).
    """
    from .activity import Lark

    raw = Lark(catalog)
    raw_list, raw_search, raw_get, raw_mutate = raw.list_fn, raw.search_fn, raw.get_fn, raw.mutate_fn

    def keep(table: str, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if table in exempt:
            return records
        if not gate.rules(table):
            return []
        return gate.rows(table, records)[0]

    def list_fn(cat: dict[str, Any], table: str, **kw: Any) -> dict[str, Any]:
        pushed = None if table in exempt or kw.get("filter_json") else gate.list_filter(table, None)
        out = None
        if pushed:
            try:
                out = raw_list(cat, table, **{**kw, "filter_json": pushed})
            except RuntimeError:
                out = None  # Lark refused the role filter: read unfiltered, rows checked below
        if out is None:
            out = raw_list(cat, table, **kw)
        records = out.get("records") or []
        return {**out, "records": keep(table, records), "raw_count": len(records)}

    def search_fn(cat: dict[str, Any], table: str, **kw: Any) -> dict[str, Any]:
        out = raw_search(cat, table, **kw)
        kept = keep(table, out.get("records") or [])
        return {**out, "records": kept, "count": len(kept)}

    def get_fn(cat: dict[str, Any], table: str, record_id: str) -> dict[str, Any] | None:
        row = raw_get(cat, table, record_id)
        if row is None or table in exempt:
            return row
        return gate.row(table, row) if gate.rules(table) else None

    def write_check(table: str, fields: dict[str, Any], record_id: str | None = None) -> None:
        existing = raw_get(catalog, table, record_id) if record_id else None
        if record_id and existing is None:
            raise ValueError(f"record {record_id} not found")
        gate.write(table, existing, fields)

    def mutate_fn(cat: dict[str, Any], table: str, fields: dict[str, Any], record_id: str | None = None, **kw: Any) -> Any:
        write_check(table, fields, record_id)
        return raw_mutate(cat, table, fields, record_id=record_id, **kw)

    return Lark(
        catalog, list_fn=list_fn, search_fn=search_fn, get_fn=get_fn, mutate_fn=mutate_fn,
        row_rules=True, write_check=write_check,
    )
