# awing-base MCP server

MCP server + **`lark-cli base`** (không gọi Open API trực tiếp). **Gói tự chứa:** `tools/base_agent`, `config/bases` — không cần monorepo bên ngoài.

**Người dùng:** [HUONG-DAN-SU-DUNG.md](HUONG-DAN-SU-DUNG.md) · **Triển khai:** [DEPLOY.md](DEPLOY.md)

## Yêu cầu

- Python 3.11+
- `lark-cli` + `lark-cli auth login`
- OpenSSL (tạo JWT key)

## Cài đặt (một thư mục, máy mới)

```bash
cd awing-base   # clone git@github.com:win95/awing-base.git
cp config/awing-base.env.example config/awing-base.env   # sửa token Base
python3 -m venv .venv && .venv/bin/pip install -e .
./scripts/gen-jwt-key.sh          # tùy chọn, cho HTTP
lark-cli auth login
```

## Chạy HTTP (+ Lark tools bot)

```bash
# Cả CRM (8008) + mcp_tools_bot Docker (3003)
./scripts/start-all.sh

# Chỉ CRM
./scripts/run-local-http.sh

./scripts/stop-all.sh          # dừng cả hai (khi đã chạy -d)
```

| MCP | URL |
|-----|-----|
| awing-base | `http://127.0.0.1:8008/mcp` (bind `0.0.0.0:8008`) |
| mcp_tools_bot | `http://127.0.0.1:3003/mcp` (bind `0.0.0.0:3003`) |

Từ container: `http://host.docker.internal:<port>/mcp` (xem `DEPLOY.md`).

Cấu hình tools bot: `mcp-tools-bot/config/` (xem [mcp-tools-bot/README.md](mcp-tools-bot/README.md)).

## Chạy stdio (Cursor spawn)

```bash
.venv/bin/awing-base-mcp
```

Tuỳ chỉnh: `AWING_MCP_HOST` (mặc định `0.0.0.0`), `AWING_MCP_PORT` (mặc định `8008` qua `run-local-http.sh`).

```bash
.venv/bin/python -m awing_base.server --transport streamable-http --host 127.0.0.1 --port 8765
# SSE (legacy): --transport sse  → /sse + /messages/
```

**Client MCP** trỏ URL: `http://127.0.0.1:8765/mcp` (streamable-http).

## Biến môi trường

File: `config/awing-base.env` (copy từ [config/awing-base.env.example](config/awing-base.env.example)).

| Biến | Mặc định | Ý nghĩa |
|------|----------|---------|
| `AWING_REPO` | thư mục `awing-base` | Chỉ override khi đặt gói lạ chỗ |
| `AWING_BASE_CATALOG` | `sales-crm-full` | `config/bases/<alias>.json` |
| **`AWING_BASE_TOKEN`** | (trong catalog JSON) | **Đổi Lark Base** — ghi đè `base_token` |
| **`AWING_BASE_URL`** | — | URL base; resolve token qua `lark-cli` nếu không set token |
| `AWING_LARK_IDENTITY` | `bot` (catalog) | `lark-cli --as`: bot của app phải được chia sẻ Base; `user` = chạy bằng tài khoản cá nhân |
| `LARKSUITE_CLI_PROFILE` | profile đang dùng của lark-cli | Profile riêng cho app CRM, để không đụng phiên đăng nhập cá nhân |
| `AWING_MCP_HOST` / `AWING_MCP_PORT` | `0.0.0.0` / `8008` | HTTP MCP |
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