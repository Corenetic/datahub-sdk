# Corenetic DataHub · MCP + Skill + Agent Plugin

把 `dataset` / `model` / `train` 能力以 **MCP Tools + Skills** 暴露给 **Cursor** 与 **OpenAI Codex**。

| 文档 | 内容 |
|---|---|
| [DESIGN.md](./DESIGN.md) | 完整设计：凭证/YAML、双端分发、分期 |
| [install/INSTALL.md](./install/INSTALL.md) | 安装步骤与目录落点 |
| [install/cursor.mcp.json](./install/cursor.mcp.json) | Cursor mcp.json 片段 |
| [install/codex.config.toml](./codex.config.toml) | Codex config.toml 片段 |

## 快速开始

```bash
pip install corenetic-datahub \
  --index-url https://pypi.yuanluo.cloud/simple/ \
  --extra-index-url https://pypi.org/simple \
  --trusted-host pypi.yuanluo.cloud
pip install 'corenetic-datahub[mcp]' \
  --index-url https://pypi.yuanluo.cloud/simple/ \
  --extra-index-url https://pypi.org/simple \
  --trusted-host pypi.yuanluo.cloud

corenetic-auth config show
corenetic-auth login
corenetic-auth whoami
corenetic-mcp plugin install --host cursor
corenetic-mcp plugin install --host codex
# 请执行 Developer: Reload Window 后再看 MCP
corenetic-mcp plugin print
```

- 认证：`corenetic-auth`
- MCP / Plugin：`corenetic-mcp`（无参 = stdio MCP；`plugin install|print|path`）
- Plugin 源码：`plugin/corenetic-datahub/`（已打进 whl）
