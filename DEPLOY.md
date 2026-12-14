# Triển khai `awing-base` MCP trên máy khác

MCP server đọc **metadata** trong `config/bases/` và gọi **Lark qua `lark-cli`** trên máy chạy server. Agent kết nối qua **stdio** hoặc **HTTP** (`/mcp`).

## Yêu cầu

| Thành phần | Ghi chú |
|------------|---------|
| Python | **3.11+** |
| `lark-cli` | Trên `PATH`, đã `lark-cli auth login` (user có quyền Base) |
| Mạng | Ra Lark Suite (máy chạy server) |
| Repo / tarball | `tools/base_agent`, `config/bases`, `mcp-servers/awing-base` |

## Cách 1 — Git clone (khuyến nghị)

```bash
git clone <url-repo> Lark-awing
cd Lark-awing
./scripts/install-awing-base-mcp.sh install
```

Chỉnh `config/awing-base.env` (tạo tự động từ `.example`):

```bash
AWING_REPO=/path/to/Lark-awing
AWING_BASE_CATALOG=sales-crm-full
AWING_BASE_TOKEN=<base_token>          # hoặc AWING_BASE_URL=https://.../base/TOKEN
AWING_MCP_PORT=8008                    # tùy client
```

```bash
lark-cli auth login
./scripts/install-awing-base-mcp.sh verify
```

## Cách 2 — Tarball (không cần git trên máy đích)

Trên máy nguồn:

```bash
./scripts/package-awing-base.sh
# → dist/lark-awing-awing-base-YYYYMMDD.tar.gz
```

Copy file sang máy đích, giải nén **giữ cấu trúc thư mục** (tar chứa path từ root repo):

```bash
mkdir -p ~/Lark-awing
cd ~/Lark-awing
tar -xzf /path/to/lark-awing-awing-base-*.tar.gz
./scripts/install-awing-base-mcp.sh install
# chỉnh config/awing-base.env → AWING_REPO=$PWD
```

## Chạy server

### HTTP (OpenCode / client remote)

```bash
cd /path/to/Lark-awing
./scripts/gen-jwt-key.sh                    # 1 lần
AWING_MCP_PORT=8008 ./mcp-servers/awing-base/scripts/run-local-http.sh
# → http://127.0.0.1:8008/mcp
```

**JWT (Bearer):** Khi có `config/jwt/key` hoặc `AWING_MCP_JWT_SECRET`, HTTP bật auth (`AWING_MCP_JWT_ENABLED=1` mặc định trong `run-local-http.sh`). Client gửi header:

```http
Authorization: Bearer <token>
```

Tạo token:

```bash
./scripts/mint-mcp-jwt.sh my-client
```

`stdio` transport **không** dùng JWT. `POST /mcp` trả **200** kể cả lỗi tool; **401** khi thiếu/sai Bearer.

Chạy nền + log:

```bash
mkdir -p /tmp/opencode
nohup env AWING_MCP_PORT=8008 ./mcp-servers/awing-base/scripts/run-local-http.sh \
  >> /tmp/opencode/awing-base.log 2>&1 &
```

### stdio (Cursor / Claude Desktop spawn process)

```json
{
  "mcpServers": {
    "awing-base": {
      "command": "/path/to/Lark-awing/mcp-servers/awing-base/.venv/bin/awing-base-mcp",
      "env": {
        "AWING_REPO": "/path/to/Lark-awing",
        "AWING_BASE_CATALOG": "sales-crm-full",
        "AWING_BASE_TOKEN": "<token>"
      }
    }
  }
}
```

### systemd (user service, tùy chọn)

```bash
cp mcp-servers/awing-base/deploy/awing-base-mcp.service.example \
   ~/.config/systemd/user/awing-base-mcp.service
# Sửa WorkingDirectory và EnvironmentFile trong file
systemctl --user daemon-reload
systemctl --user enable --now awing-base-mcp.service
```

## Đổi Lark Base (staging / production)

Không sửa JSON catalog nếu **cùng schema** (clone):

```bash
export AWING_BASE_TOKEN=OtherBaseToken
# hoặc trong config/awing-base.env
```

Base **khác cấu trúc bảng** → cần catalog/inventory mới (`base_explore` + `refresh` hoặc copy `config/bases/*.json`).

## Kiểm tra sau cài

```bash
./scripts/install-awing-base-mcp.sh verify
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8008/mcp   # khi HTTP đang chạy
```

Agent: đọc playbook `awing-base://skill` và (quản lý) `awing-base://manager`.

## Khắc sự cố

| Triệu chứng | Xử lý |
|-------------|--------|
| `No module named tools.base_agent` | `AWING_REPO` trỏ đúng root repo |
| `missing base_token` | `AWING_BASE_TOKEN` hoặc token trong catalog |
| `write_policy=null` | Dùng `AWING_BASE_CATALOG=sales-crm-full` hoặc `catalog_alias` trên tool |
| MCP cũ / thiếu tool | Restart server sau khi cập nhật code |
| `lark-cli` lỗi quyền | `lark-cli doctor`, login lại user đúng tenant |

Chi tiết tool: [README.md](README.md) · [skills/awing-base/SKILL.md](skills/awing-base/SKILL.md).