# 安装 Corenetic DataHub MCP + Plugin（Cursor / OpenAI Codex）

目标：用户 **不必 git clone**，先 pip 安装 whl，再把内置 plugin 拷到 IDE 目录。

---

## 0. 安装 SDK + 登录

```bash
pip install corenetic-datahub \
  --index-url https://pypi.yuanluo.cloud/simple/ \
  --extra-index-url https://pypi.org/simple \
  --trusted-host pypi.yuanluo.cloud

# MCP server 依赖（若未随主包带上 mcp，再装一次 extra）
pip install 'corenetic-datahub[mcp]' \
  --index-url https://pypi.yuanluo.cloud/simple/ \
  --extra-index-url https://pypi.org/simple \
  --trusted-host pypi.yuanluo.cloud

corenetic-auth login
corenetic-auth whoami
```

凭证写入 `~/.config/corenetic/datahub.yaml`（0600）。  
也可用环境变量 `CORENETIC_DATAHUB_TOKEN` / `CORENETIC_DATAHUB_ENDPOINT`。

---

## 1. 安装 Plugin（从 whl 内置资源拷贝）

`plugin/` 已打进 whl。安装到 Cursor / Codex 目录：

```bash
# Cursor Agent Plugin（用户级，推荐）
corenetic-mcp plugin install ~/.cursor/plugins/local/corenetic-datahub

# Codex Skills（用户级，推荐）
corenetic-mcp plugin install ~/.agents/skills/corenetic-datahub

# 项目级示例
corenetic-mcp plugin install .cursor/plugins/corenetic-datahub
corenetic-mcp plugin install .agents/skills/corenetic-datahub
```

查看内置资源路径：

```bash
corenetic-mcp plugin path
```

打印可复制的 Host 配置：

```bash
corenetic-mcp plugin print
```

---

## 2. 目录落点

### Cursor

| 内容 | 用户级（推荐） | 项目级 |
|---|---|---|
| **Agent Plugin** | `~/.cursor/plugins/local/corenetic-datahub/` | Cursor 完整 Plugin 扫描以用户级 local 为准；项目可另配 MCP |
| **仅 MCP** | `~/.cursor/mcp.json` | `<项目>/.cursor/mcp.json` |

装 Plugin 后：**Developer: Reload Window** → **Customize** 确认。  
Teams/Enterprise 需管理员开启 **Allow Local Plugin Imports**。

### OpenAI Codex

| 内容 | 用户级（推荐） | 项目级 |
|---|---|---|
| **Skills** | `~/.agents/skills/…`（推荐） | `<项目>/.agents/skills/…` |
| **MCP** | `~/.codex/config.toml` | `<项目>/.codex/config.toml`（trusted project） |

`plugin install` 拷的是完整 plugin 目录；Codex 主要用其中的 `skills/`。也可装到 `~/.agents/skills/corenetic-datahub` 后按需再整理。

---

## 3. 配置 MCP（打印后粘贴）

```bash
corenetic-mcp plugin print
```

或直接使用仓库片段：

- Cursor：[cursor.mcp.json](./cursor.mcp.json) → `~/.cursor/mcp.json` / `.cursor/mcp.json`
- Codex：[codex.config.toml](./codex.config.toml) → `~/.codex/config.toml`

```json
{
  "mcpServers": {
    "corenetic-datahub": {
      "command": "corenetic-mcp"
    }
  }
}
```

```toml
[mcp_servers.corenetic-datahub]
command = "corenetic-mcp"
env_vars = ["CORENETIC_DATAHUB_TOKEN", "CORENETIC_DATAHUB_ENDPOINT"]
```

也可：

```bash
codex mcp add corenetic-datahub -- corenetic-mcp
```

> 不用 uvx。Host 直接调 PATH 里的 `corenetic-mcp`（pip 安装后可用）。

---

## 4. 关于 Cursor 官方市场

- **官方 Marketplace**：要求开源 Git 仓库 + 人工审核；本包 Proprietary，一般不上架。
- **Team Marketplace**：公司有 Teams/Enterprise 时可 Import 内部仓库。
- **默认对内路径**：pip 内网源 + `corenetic-mcp plugin install <target_dir>`（无需 clone，无需 OSS tgz）。

---

## 5. 验收

```bash
corenetic-auth whoami
corenetic-mcp plugin path
corenetic-mcp plugin print
corenetic-mcp plugin install /tmp/corenetic-datahub-plugin-smoke
ls /tmp/corenetic-datahub-plugin-smoke
```

IDE：能 list tools（含 `auth_status`），Customize / Skills 可见。

调试（非日常）：直接跑 `corenetic-mcp`（stdio，由 Host 拉起）。
