# awing-base MCP server

MCP server bọc `tools/base_agent` + **`lark-cli base`** (không gọi Open API trực tiếp).

**Cài trên máy khác:** [DEPLOY.md](DEPLOY.md) · `./scripts/package-awing-base.sh` · `./scripts/install-awing-base-mcp.sh`

## Yêu cầu

- Python 3.11+
- `lark-cli` trên `PATH` và đã `lark-cli auth login` (user)
- Repo `Lark-awing` với `config/bases/sales-crm-cbc.json`

## Cài đặt

```bash
cd mcp-servers/awing-base
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Chạy stdio (client spawn process)

```bash
export AWING_REPO=/home/ductn/Awing/Lark-awing
.venv/bin/awing-base-mcp
```

## Chạy HTTP trên localhost (Streamable HTTP)

```bash
export AWING_REPO=/home/ductn/Awing/Lark-awing
./scripts/run-local-http.sh
# → http://127.0.0.1:8765/mcp
```

Tuỳ chỉnh: `AWING_MCP_HOST`, `AWING_MCP_PORT` (mặc định `8765`).

```bash
.venv/bin/python -m awing_base.server --transport streamable-http --host 127.0.0.1 --port 8765
# SSE (legacy): --transport sse  → /sse + /messages/
```

**Client MCP** trỏ URL: `http://127.0.0.1:8765/mcp` (streamable-http).

## Biến môi trường

File mẫu: [`config/awing-base.env.example`](../../config/awing-base.env.example) → copy `config/awing-base.env`.

Script `scripts/load-awing-base-env.sh` được gọi từ `run-local-http.sh` và `base-agent.sh`.

| Biến | Mặc định | Ý nghĩa |
|------|----------|---------|
| `AWING_ENV_FILE` | `config/awing-base.env` | File env tuỳ chỉnh |
| `AWING_REPO` | auto | Root repo |
| `AWING_BASE_CATALOG` | `sales-crm-cbc` (script) / `sales-crm-full` (code MCP) | `config/bases/<alias>.json` |
| **`AWING_BASE_TOKEN`** | (trong catalog JSON) | **Đổi Lark Base** — ghi đè `base_token` |
| **`AWING_BASE_URL`** | — | URL base; resolve token qua `lark-cli` nếu không set token |
| `AWING_LARK_IDENTITY` | `user` trong catalog | `lark-cli --as` |
| `AWING_MCP_HOST` / `AWING_MCP_PORT` | `127.0.0.1` / `8765` | HTTP MCP |
| `AWING_JWT_KEY_FILE` | `config/jwt/key` | Secret HS256 (nếu dùng) |

Alias tương thích: `LARK_BASE_CATALOG`, `LARK_BASE_TOKEN`, `LARK_BASE_URL`, `LARK_IDENTITY`.

**Ưu tiên target Base:** tham số tool `base_token` / `base_url` → biến môi trường → giá trị trong catalog JSON.

Catalog giữ **schema bảng** (`table_id`, writable); khi đổi Base cùng cấu trúc (clone/staging) chỉ cần đổi token/URL. Base khác schema → chạy `base_explore(refresh=true)` hoặc catalog/inventory mới.

## Resources

| URI | Nội dung |
|-----|----------|
| `awing-base://skill` | Playbook `SKILL.md` (bảng, định dạng giá trị, quy trình ghi) |
| `awing-base://skill/{name}` | Tham khảo: `tables` / `tools` / `recipes` |
| `awing-base://manager` | Playbook điều hành `awing-manager/SKILL.md` |
| `awing-base://manager/{name}` | Tham khảo quản lý: `metrics` / `reports` / `interventions` |
| `awing-base://catalog/{alias}` | catalog JSON (vd. `sales-crm-full`) |
| `awing-base://inventory/sales-crm` | inventory 18 bảng |

## Tools (10)

| Tool | `mode` / tham số | MCP hints |
|------|------------------|-----------|
| `base_skill` | `name`: `""` \| `tables` \| `tools` \| `recipes` | readOnly |
| `base_manager_skill` | `name`: `""` \| `metrics` \| `reports` \| `interventions` | readOnly |
| `base_inventory` | — | readOnly |
| `base_cbc_guide` | — | readOnly |
| `base_schema` | `table`, `sync_from_api` | readOnly |
| `base_record_read` | `mode`: `list` \| `get` \| `search` | readOnly |
| `base_record_relations` | `mode`: `graph` \| `cbc` \| `cluster` \| `label` | readOnly |
| `base_record_mutate` | `dry_run` trước khi ghi | write, non-destructive |
| `base_record_delete` | `confirm=true` bắt buộc | destructive |
| `base_analytics` | `mode`: `views` \| `data_query` | readOnly |
| `base_explore` | `target`: `inventory` \| `blocks`, `refresh` | admin (ghi file repo khi refresh) |

## Skill

Playbook nằm tại `skills/awing-base/` và `skills/awing-manager/`, được phục vụ qua MCP để mọi agent kết nối đều đọc được:

- Vận hành dữ liệu: `awing-base://skill` (tool `base_skill`)
- Điều hành/quản lý: `awing-base://manager` (tool `base_manager_skill`)

```
skills/awing-base/
├── SKILL.md
└── references/
    ├── tables.md
    ├── tools.md
    └── recipes.md

skills/awing-manager/
├── SKILL.md
└── references/
    ├── metrics.md
    ├── reports.md
    └── interventions.md
```

Gộp từ 16 tool cũ; phân quyền host: đọc `readOnlyHint` / `destructiveHint` trên `tools/list`.

Default catalog: **`sales-crm-full`** (`AWING_BASE_CATALOG`).

## Client MCP (ví dụ cấu hình)

```json
{
  "mcpServers": {
    "awing-base": {
      "command": "/path/to/Lark-awing/mcp-servers/awing-base/.venv/bin/awing-base-mcp",
      "env": {
        "AWING_REPO": "/path/to/Lark-awing",
        "AWING_BASE_CATALOG": "sales-crm-cbc"
      }
    }
  }
}
```

## Kiểm thử nhanh

```bash
export AWING_REPO=...
.venv/bin/python -c "
from awing_base.server import mcp
names = [t.name for t in mcp._tool_manager.list_tools()]
print(sorted(names))
"
```