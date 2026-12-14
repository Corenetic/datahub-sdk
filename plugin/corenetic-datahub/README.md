# Corenetic DataHub Plugin

凝珠阁 DataHub 的 Cursor / Codex 分发物：MCP + Skills + Commands。

## 含什么

| 组件 | 路径 | 用途 |
|---|---|---|
| Agent Plugin 清单 | `plugin.json` | 可移植 Skills + MCP |
| Cursor 清单 | `.cursor-plugin/plugin.json` | Skills / Commands / MCP |
| MCP | `mcp.json` | stdio → `corenetic-mcp`（安装时写入绝对路径，避免 ENOENT） |
| Skills | `skills/corenetic-{dataset,model,train}/` | 按域流程与安全闸 |
| Commands | `commands/*.md` | Cursor `/` 快捷命令（覆盖全部 MCP tools） |

## Commands（全量）

| 域 | Commands |
|---|---|
| 认证 | `/dh-whoami` |
| 数据集 | `/list-datasets` `/get-dataset` `/list-dataset-metas` |
| 模型 | `/list-models` `/get-model` `/list-model-versions` `/list-model-artifacts` |
| 训练 | `/generate-train` `/list-train-jobs` `/train-status` `/validate-train` `/submit-train` `/train-logs` `/cluster-stats` `/stop-train` `/destroy-train` |

## 安装

```bash
# Cursor → 完整 Plugin + 写入绝对路径到 mcp.json / ~/.cursor/mcp.json
corenetic-mcp plugin install --host cursor

# Codex → 平铺 skills，并写入对应 config.toml
# 用户级 ~/.agents/skills → ~/.codex/config.toml
# 项目级 .agents/skills → <项目>/.codex/config.toml
corenetic-mcp plugin install --host codex

corenetic-auth login
corenetic-mcp plugin print
```

若 Cursor 报 `spawn corenetic-mcp ENOENT`：GUI 未继承 shell PATH。重新执行 `plugin install --host cursor`（会写入 `which corenetic-mcp` 绝对路径），然后 **Reload Window**。

## 能力边界

- 数据集 / 模型：MCP 只读；上传删除走 CLI
- 训练：校验 → dry-run → 确认后提交；logs 截断；stop/destroy 需确认
- 凭证：`corenetic-auth login`；不要在对话中收集 token
