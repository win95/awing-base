# Chọn `mcp-tools-bot` vs `awing-base`

| Tiêu chí | awing-base | mcp-tools-bot |
|----------|------------|----------------|
| Runtime | Python + `lark-cli` **user** | Node official + **tenant app** |
| Auth | `lark-cli auth login` trên host | LARK_APP_ID + secret (Docker) |
| CRM Sale 14 bảng | Có (inventory, schema, mutate) | Không |
| Ghi dữ liệu CRM | Có (policy + dry-run) | Không |
| Lark Task / tasklist | Không | Có (3 tool) |
| Group chat / messages | Không | Có (2 tool) |
| Bitable | Qua CRM + analytics | `appTable_list` + `record_search` thô |
| Skill loader | `base_skill`, resources `awing-base://*` | `mcp_tools_bot_skill`, `awing-base://mcp-tools-bot/*` |
| JWT HTTP | Thường có (8008) | Không (3003) |

**Quy tắc nhanh:** Câu hỏi sale/deal/KPI/pipeline/client → **awing-base**. Câu hỏi task Lark app, chat nhóm tenant, hoặc bitable API generic → **mcp-tools-bot**.