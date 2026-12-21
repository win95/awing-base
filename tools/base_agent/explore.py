#!/usr/bin/env python3
"""Scan all tables/fields in a Base; output inventory JSON (read-only)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from tools.base_agent.catalog_io import repo_root

ROOT = repo_root()


def run_json(cmd: list[str]) -> dict[str, Any]:
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    raw = proc.stdout.strip() or proc.stderr.strip()
    data = json.loads(raw)
    if not data.get("ok", True):
        raise RuntimeError(json.dumps(data, ensure_ascii=False))
    return data


def explore_base(base_token: str, identity: str = "user") -> dict[str, Any]:
    tables_raw = run_json(
        ["lark-cli", "base", "+table-list", "--base-token", base_token, "--as", identity]
    )
    tables = tables_raw["data"].get("tables") or tables_raw["data"].get("items") or []
    id_to_name = {t["id"]: t["name"] for t in tables}
    inventory: dict[str, Any] = {}

    for t in tables:
        tid, tname = t["id"], t["name"]
        fields_data = run_json(
            [
                "lark-cli",
                "base",
                "+field-list",
                "--base-token",
                base_token,
                "--table-id",
                tid,
                "--as",
                identity,
            ]
        )
        fields = fields_data["data"]["fields"]
        links = []
        field_names = []
        for f in fields:
            field_names.append(f["name"])
            if f.get("type") == "link" and f.get("link_table"):
                links.append(
                    {
                        "field": f["name"],
                        "target_table_id": f["link_table"],
                        "target_table_name": id_to_name.get(f["link_table"], "?"),
                        "multiple": f.get("multiple", True),
                    }
                )
        key = _slug(tname)
        inventory[key] = {
            "display_name": tname,
            "table_id": tid,
            "records_count": t.get("records_count"),
            "field_count": len(fields),
            "fields": field_names,
            "links": links,
            "purpose_hint": _purpose_hint(tname),
            "cluster": _cluster(tname),
        }

    return {
        "base_token": base_token,
        "table_count": len(tables),
        "clusters": _cluster_summary(inventory),
        "tables": inventory,
    }


def _slug(name: str) -> str:
    import re

    s = name.lower().strip()
    s = re.sub(r"\s*\(mới\)\s*", "", s)
    s = re.sub(r"\s+test\s*$", "_test", s)
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def _cluster(name: str) -> str:
    n = name.lower()
    if "test" in n:
        return "sandbox"
    if any(x in n for x in ("client", "brand", "contact", "brand category")):
        return "master_cbc"
    if any(x in n for x in ("deal management",)):
        return "deal"
    if "pipeline" in n or "kpi" in n or "key performance" in n:
        return "pipeline_kpi"
    if n.startswith("staff"):
        return "staff"
    if "contract" in n or "proposal" in n:
        return "contract"
    if "activity" in n:
        return "activity"
    return "other"


def _purpose_hint(name: str) -> str:
    hints = {
        "Deal Management": "Hồ sơ deal/opportunity trung tâm; link Client, Brand, Contact, Staff.",
        "Client": "Pháp nhân khách hàng / agency; MST, loại, AM.",
        "Brand": "Nhãn quảng cáo; ngành, logo; client chủ hoặc đại lý.",
        "Contact": "Người liên hệ; email/SĐT; gắn Client & Brand.",
        "Brand Category": "Danh mục ngành hàng cho Brand.",
        "Contract": "Hợp đồng đã ký; gắn Client.",
        "Proposals": "Đề xuất / proposal trước hợp đồng.",
        "Activity": "Hoạt động chăm sóc (call, meeting) gắn Contact.",
        "Sale Pipeline (Opp Actual)": "Pipeline doanh số thực tế theo kỳ.",
        "Sale Pipeline (Plan)": "Kế hoạch pipeline.",
        "Key Performance Index": "Chỉ tiêu KPI sale.",
        "Staff (mới)": "Nhân sự sale / AM.",
    }
    for k, v in hints.items():
        if k.lower() in name.lower() or name.lower() in k.lower():
            return v
    if "test" in name.lower():
        return "Bảng sandbox clone schema production."
    return "Xem links trong inventory để suy vai trò."


def _cluster_summary(inventory: dict[str, Any]) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for key, t in inventory.items():
        c = t["cluster"]
        out.setdefault(c, []).append(key)
    return out


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: explore.py <base_token> [out.json]", file=sys.stderr)
        return 2
    base_token = sys.argv[1]
    inv = explore_base(base_token)
    text = json.dumps(inv, ensure_ascii=False, indent=2)
    if len(sys.argv) >= 3:
        out = Path(sys.argv[2])
        if not out.is_absolute():
            out = ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {out}", file=sys.stderr)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())