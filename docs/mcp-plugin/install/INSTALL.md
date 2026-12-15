# 安装 Corenetic DataHub MCP + Plugin（Cursor / OpenAI Codex）

目标：用户 **不必 git clone**，先 pip 安装 whl，再把内置 plugin 装到 IDE 目录。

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

确保已能在终端执行 `corenetic-mcp`（通常来自 pip / venv）。

> **Cursor `spawn corenetic-mcp ENOENT`**  
> Cursor 等 GUI Host **不会**继承你在终端里 `source .venv` 的 PATH。  
> `corenetic-mcp plugin install --host cursor` 会把 `which corenetic-mcp` 的**绝对路径**写入：
> - `~/.cursor/plugins/local/corenetic-datahub/mcp.json`
> - `~/.cursor/mcp.json`  
> 然后执行 **Developer: Reload Window**。  
> 也可用 `corenetic-mcp plugin print` 查看当前解析到的 command。

---

## 1. 安装 Plugin / Skills

`plugin/` 已打进 whl。按 Host 选布局：

```bash
# Cursor Agent Plugin（用户级，推荐）→ ~/.cursor/plugins/local/corenetic-datahub
corenetic-mcp plugin install --host cursor

# OpenAI Codex Skills（用户级，推荐）→ ~/.agents/skills/{corenetic-dataset,corenetic-model,corenetic-train}
corenetic-mcp plugin install --host codex

# 也可显式指定目录（布局仍由 --host / 路径自动推断）
corenetic-mcp plugin install ~/.cursor/plugins/local/corenetic-datahub --host cursor
corenetic-mcp plugin install ~/.agents/skills --host codex

# 项目级
corenetic-mcp plugin install .cursor/plugins/corenetic-datahub --host cursor
corenetic-mcp plugin install .agents/skills --host codex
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
| **Agent / Cursor Plugin** | `~/.cursor/plugins/local/corenetic-datahub/` | `.cursor/plugins/corenetic-datahub/`（完整 Plugin 扫描以用户级 local 为准） |
| **仅 MCP** | `~/.cursor/mcp.json` | `<项目>/.cursor/mcp.json` |

装 Plugin 后：**Developer: Reload Window** → **Customize** 确认 Skills / Commands / MCP。  
Teams/Enterprise 需管理员开启 **Allow Local Plugin Imports**。

Plugin 内含：

- `.cursor-plugin/plugin.json` + 根 `plugin.json`（双清单）
- `mcp.json`（stdio → `corenetic-mcp`）
- `skills/corenetic-{dataset,model,train}/`
- `commands/`（`dh-whoami`、`list-datasets`、`submit-train`、`train-status`）

### OpenAI Codex

| 内容 | 用户级（推荐） | 项目级 |
|---|---|---|
| **Skills** | `~/.agents/skills/<skill-name>/SKILL.md` | `<项目>/.agents/skills/<skill-name>/` |
| **MCP** | `~/.codex/config.toml` | `<项目>/.codex/config.toml`（trusted project） |

**重要**：Codex 扫描的是 `~/.agents/skills/<skill-name>/`，**不会**发现
`…/corenetic-datahub/skills/<skill-name>/` 这种嵌套结构。  
因此 `--host codex` 会把三个通用技能和各命令对应的快捷技能 **平铺**安装为：

```text
~/.agents/skills/corenetic-dataset/
~/.agents/skills/corenetic-model/
~/.agents/skills/corenetic-train/
~/.agents/skills/get-dataset/
...
```

同一条命令按 skills 根目录写入 MCP 配置：

- `~/.agents/skills` → `~/.codex/config.toml`
- `<项目>/.agents/skills` → `<项目>/.codex/config.toml`（仅 trusted project 会加载）

每个 skill 含 `agents/openai.yaml`。Codex 用 `$corenetic-dataset`、`$corenetic-model`、`$corenetic-train` 调用；Cursor 用 `/get-dataset Vlab_data`，Codex 用 `$get-dataset Vlab_data`。其他命令同样将开头的 `/` 换成 `$`。

MCP 流程约束另由 `corenetic-mcp` 的 initialize `instructions` 注入（弥补 Codex 未必加载 Cursor Skill 的情况）。

也可：

```bash
codex mcp add corenetic-datahub -- corenetic-mcp
```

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

> 不用 uvx。Host 直接调 PATH 里的 `corenetic-mcp`（pip 安装后可用）。

---

## 4. 关于 Cursor 官方市场

- **官方 Marketplace**：要求开源 Git 仓库 + 人工审核；本包 Proprietary，一般不上架。
- **Team Marketplace**：公司有 Teams/Enterprise 时可 Import 内部仓库。
- **默认对内路径**：pip 内网源 + `corenetic-mcp plugin install --host cursor|codex`（无需 clone，无需 OSS tgz）。

---

## 5. 验收

```bash
corenetic-auth whoami
corenetic-mcp plugin path
corenetic-mcp plugin print
corenetic-mcp plugin install --host cursor
corenetic-mcp plugin install --host codex
ls ~/.cursor/plugins/local/corenetic-datahub/skills
ls ~/.agents/skills/corenetic-dataset ~/.agents/skills/corenetic-model ~/.agents/skills/corenetic-train
```

IDE：能 list tools（含 `auth_status`），Customize / Skills 可见。

调试（非日常）：直接跑 `corenetic-mcp`（stdio，由 Host 拉起）。
