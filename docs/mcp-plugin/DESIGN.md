# Corenetic DataHub MCP + Skill + Agent Plugin 设计

状态：**P0a/P0b/P1 已落地（可持续迭代）**  
范围：把现有 `dataset` / `model` / `train` 能力以 MCP Tools + Skills 暴露给 **Cursor（Grok Build）** 与 **OpenAI Codex**（CLI / IDE / ChatGPT desktop 共用配置），并用可移植的 Agent Plugin / 安装说明分发。

> **关于文档来源**  
> - Cursor 安装链：[MCP install links](https://docs.grok.com/build/agents-window/mcp/install-links)（`cursor://…/mcp/install` deeplink）。  
> - 你提供的 [docs.codex.io/agents/docs-mcp](https://docs.codex.io/agents/docs-mcp) 属于 **链上数据 API「Codex」的文档 MCP**（远程 HTTP `https://docs.codex.io/mcp`），**不是** OpenAI 编程助手 Codex。  
> - 本设计中的「Codex」一律指 **OpenAI Codex**，依据：[Model Context Protocol · Codex](https://developers.openai.com/codex/mcp) / [learn.chatgpt.com/docs/extend/mcp](https://learn.chatgpt.com/docs/extend/mcp)（`~/.codex/config.toml`、`codex mcp add`）。

---

## 0. 目标与非目标

### 目标

- 开发者在 **Cursor / Codex** 中用自然语言完成：查数据集、查/传模型产物、提交/观察训练任务。
- **一套业务实现**：MCP 直接调用现有 Python SDK（`corenetic.datahub`）。
- CLI / SDK / MCP **共享同一套凭证解析与登录体验**（配置文件 + 环境变量 + 友好未登录提示 + 登录后打印 account）。

### 非目标（第一期）

- 把 `api.json` 全量映射成数百个 MCP tool。
- 替代 DataHub Web 控制台完整表单。
- Skill 内嵌可执行后端或 HTML。
- 强制用户手动常驻启动 MCP。
- 在 MCP 协议通道里用 form elicitation 收集 **token 明文**（规范禁止；Cursor 也仅声明 form、无 url 模式）。

---

## 1. 三层职责（双客户端）

```
┌──────────────────────────────┐  ┌──────────────────────────────┐
│ Cursor / Grok Build          │  │ OpenAI Codex                 │
│ · Agent Plugin / mcp.json    │  │ · ~/.codex/config.toml       │
│ · Skills (SKILL.md)          │  │ · codex mcp add …            │
│ · install deeplink（可选）    │  │ · MCP instructions 作流程补充 │
└──────────────┬───────────────┘  └──────────────┬───────────────┘
               │ stdio tools/call                 │ stdio tools/call
               └──────────────────┬───────────────┘
                                  ▼
               corenetic-mcp（同一进程实现）
                                  │
                                  ▼
               corenetic.datahub SDK → DataHub / OSS / WS
```

| 组件 | 作用 |
|---|---|
| **MCP Server** | 结构化 tools；读统一配置；返回可操作的未登录错误 |
| **Skill (`SKILL.md`)** | Cursor 侧按需流程（触发词、约束、安全闸） |
| **MCP `instructions`** | Codex（及通用 Host）初始化时注入的服务端说明，弥补 Codex 未必加载 Cursor Skill |
| **分发物** | 同一 stdio 命令 + 两套 Host 配置样例（Cursor JSON / Codex TOML）+ 可选 Cursor Plugin |

---

## 2. 凭证与首次交互（CLI / SDK / MCP 统一）

### 2.1 现状（实现前基线）

- 解析顺序实质为：构造参数 → `CORENETIC_DATAHUB_*` 环境变量 → endpoint 默认官网。
- CLI 另有 `load_dotenv()`（不覆盖已有 env）。
- `login()` 已在**日志**中写 `account=`；CLI 控制台未必打印；缺 token 抛 `AuthenticationError`，CLI 未统一吞堆栈。

### 2.2 目标体验

| 通道 | 首次无凭证时怎么提醒用户 | 能否交互输入 |
|---|---|---|
| **CLI** | stderr 明确中文提示 + 退出码 ≠0；**不打印 Python 堆栈**（除非 `--debug`） | **可以**：检测 TTY 时可选交互；或引导跑 `corenetic-auth login` / `config set` |
| **SDK** | 抛 `AuthenticationError` / `ConfigurationError`，`str(exc)` 含「如何设置」步骤 | 库本身不弹 UI；由调用方处理 |
| **MCP** | tool 结果返回 **结构化错误**（非 host 崩溃）：说明缺 token、配置文件路径、推荐用 CLI 写入 | **不要**在 stdio 上 `input()`（会破坏 MCP 协议）；**不要**用 form elicitation 收 token |

原则：**人类在终端完成一次登录/写配置；Agent Host 只负责启动 MCP 并转发已配置的环境。**

### 2.3 推荐配置文件（YAML，可持久化）

路径（实现时固定一处，文档写死）：

```text
${CORENETIC_DATAHUB_CONFIG}          # 若设置则只用该文件
否则：
  macOS/Linux: ~/.config/corenetic/datahub.yaml
  兼容可读：   ~/.corenetic/datahub.yaml
```

示例：

```yaml
# ~/.config/corenetic/datahub.yaml
endpoint: https://api-droplethub.yuanluo.cloud
token: "********"          # 文件权限建议 0600
# 可选
# domain_id: 1
```

配套 CLI（统一入口 **`corenetic-auth`**；`dataset/model/train` 仍保留同名子命令作兼容）：

```bash
# 交互或参数写入 YAML，并立即校验 /api/v1/user/info
corenetic-auth login
corenetic-auth login --token ... --endpoint https://api-droplethub.yuanluo.cloud
corenetic-auth whoami
corenetic-auth config show          # token 脱敏
corenetic-auth config path
corenetic-auth config set --token ... --endpoint ...
corenetic-auth logout               # 删除文件中的 token

# Plugin / Host 配置（在 corenetic-mcp 上，不在 auth）
corenetic-mcp plugin install <target_dir>
corenetic-mcp plugin print
```

非 TTY（CI/管道）且无凭证：直接失败并打印「请设置环境变量或运行 login」，**绝不**卡住等输入。

### 2.4 优先级（高 → 低）

与 AGENTS.md「入参 > 环境变量 > 默认值」对齐，并插入配置文件：

| 优先级 | 来源 | 说明 |
|---|---|---|
| 1 | **显式入参** | CLI `--server`/`--token`；`DataHubClient(server=..., token=...)`；MCP tool **禁止**收 token |
| 2 | **进程环境变量** | `CORENETIC_DATAHUB_ENDPOINT` / `CORENETIC_DATAHUB_TOKEN`（含 Host `mcp.json`/`config.toml` 的 `env` 注入） |
| 3 | **配置文件 YAML** | `~/.config/corenetic/datahub.yaml`（或 `CORENETIC_DATAHUB_CONFIG`） |
| 4 | **默认值** | endpoint 默认 `https://api-droplethub.yuanluo.cloud`；token 无默认 |

说明：

- **环境变量高于配置文件**：便于 CI/临时覆盖，不必改磁盘上的个人文件。  
- Host 里配置的 `env` 属于优先级 2。  
- 项目 `.env`：仅 CLI 开发便利（`setdefault`，不覆盖已有 env）；**MCP 不自动扫用户项目 `.env`**，除非 Cursor `envFile` 显式指向（避免 Agent 在错误仓库读到错凭证）。

### 2.5 登录成功后的 account 输出

`login()` / 首次需要鉴权的操作成功后：

| 输出面 | 内容（示例） |
|---|---|
| **日志** `/tmp/log/corenetic-datahub.log` | 已有：`登录成功 … account=…`；补齐 `displayName`/`userId` 等若 API 有 |
| **CLI 控制台** | 首次打开 client 时 stderr 一行：`已登录 account=jian.li server=https://…`（`--json` 时写入 JSON 元字段或仍走 stderr，避免污染业务 stdout） |
| **SDK** | `client.current_user`；logger.info 同上 |
| **MCP** | 启动后可选 `auth_status` tool；或首次成功 tool 的 `_meta`/文本前缀带 `account=`；server log 同样写 account |

Token 永远脱敏（仅后 5 位或 `****`）。

### 2.6 未登录 / 无效 token：禁止堆栈吓用户

统一错误文案（中文），CLI `fail()`、SDK 异常消息、MCP tool error content 共用：

```text
未登录 Corenetic DataHub：未找到有效 token。

可任选一种方式配置（优先级：命令行参数 > 环境变量 > 配置文件）：
  1) 交互登录并写入配置文件：
       corenetic-auth login
  2) 环境变量：
       export CORENETIC_DATAHUB_TOKEN=你的token
       export CORENETIC_DATAHUB_ENDPOINT=https://api-droplethub.yuanluo.cloud   # 可选
  3) 编辑配置文件（权限 0600）：
       ~/.config/corenetic/datahub.yaml

Token 可在 DataHub 控制台/个人设置中获取。
```

| 场景 | 行为 |
|---|---|
| CLI 无 token / 401 | stderr 上文案，exit 2（或 1）；默认无 traceback |
| SDK | `AuthenticationError(上述文案)` |
| MCP 无 token | tools 仍可列出；调用业务 tool 时返回 `isError` + 上文案；**进程保持存活** |
| MCP token 无效 | 同上，并提示 `corenetic-auth login` 重写配置 |

实现要点：CLI `main` 顶层捕获 `AuthenticationError`/`ConfigurationError`；仅 `--debug` 或 env `CORENETIC_DATAHUB_DEBUG=1` 打堆栈。

### 2.7 MCP 与凭证的特殊约束

```
Cursor/Codex Host
  └─ 启动 corenetic-mcp（stdio = JSON-RPC，不能拿来 input()）
        └─ 读：env（Host 注入）→ YAML 配置文件 → 缺则业务 tool 返回「如何登录」
```

推荐用户路径：

1. 终端执行一次 `corenetic-auth login` → 写入 YAML。  
2. 再在 Cursor/Codex 安装 MCP（可不在 `env` 里重复写 token）。  
3. 若企业要求 token 不落盘：只在 Host `env` / `env_vars` 注入，不写 YAML。

提供只读 tool：`auth_status` → `{ logged_in, account?, server, token_source: env|file|none }`（无明文 token）。

---

## 3. 可视化填表（保留结论，略）

- Skill **不能**弹 UI。  
- `train_job_submit` **不会**自动出选数据集向导。  
- P0：对话 + tools；P1：elicitation 做确认/枚举；P2：可选 MCP Apps 向导（Cursor 较强；Codex 对 Apps 支持以当时客户端为准，P0 不依赖）。

详见上一版 §2；策略不变。

---

## 4. MCP 启动：谁拉起？

**由 Host 按配置自动 fork stdio 进程**，用户不日常手动起服务。

| Host | 配置位置 | 启动方 |
|---|---|---|
| **Cursor** | Plugin `mcp.json`、`~/.cursor/mcp.json`、项目 `.cursor/mcp.json` | Cursor |
| **OpenAI Codex** | `~/.codex/config.toml` 或项目 `.codex/config.toml`（需信任项目）；`codex mcp add` | Codex CLI / IDE / ChatGPT desktop（共享同一配置） |

调试：`corenetic-mcp` 手动跑；不是默认路径。

Transport 第一期：**仅 stdio**（Cursor 与 Codex 均支持）。远期远程 HTTP 另案（Cloud Agents 等）。

---

## 5. 双端分发设计（Cursor + Codex）

### 5.1 共同运行时（一份）

```text
pip install corenetic-datahub --index-url https://pypi.yuanluo.cloud/simple/ ...
pip install 'corenetic-datahub[mcp]' --index-url https://pypi.yuanluo.cloud/simple/ ...
```

console script：`corenetic-mcp`（兼容别名 `corenetic-datahub-mcp`）→ `python -m corenetic.datahub.mcp`。  
**不使用 uvx**。Host 配置 `command: corenetic-mcp` 即可。

### 5.2 Cursor

**A. mcp.json（stdio）**

```json
{
  "mcpServers": {
    "corenetic-datahub": {
      "command": "corenetic-mcp"
    }
  }
}
```

也可用 `corenetic-mcp plugin print` 打印上述片段。token 已写入 YAML 时不必在 env 重复配置。

**B. Install link（deeplink）**

按 [MCP install links](https://docs.grok.com/build/agents-window/mcp/install-links)：

```text
cursor://anysphere.cursor-deeplink/mcp/install?name=corenetic-datahub&config=<BASE64_URLENCODED_JSON>
```

其中 `config` 为 **单个 server 的配置对象**（与 `mcp.json` 里该 server 的 body 一致）经 `JSON.stringify` → base64 → URL encode。  
文档 README 提供生成好的链接 + 生成脚本，方便内部分享。

**C. Agent Plugin（可选增强）**

```text
plugin/corenetic-datahub/
  plugin.json          # Agent Plugins 清单
  mcp.json
  skills/
    corenetic-dataset/SKILL.md
    corenetic-model/SKILL.md
    corenetic-train/SKILL.md
```

安装（plugin 已打进 whl）：

```bash
corenetic-mcp plugin install --host cursor
corenetic-mcp plugin install --host codex
```

然后 Reload（Cursor）/ 重启 Codex。官方 Marketplace 需开源审核，对内默认走 pip + plugin install。  
Codex Skills 必须平铺到 `~/.agents/skills/<skill-name>/`，不可嵌套在 plugin 子目录下。  
`plugin install --host codex` 按目标目录写 MCP 配置：`~/.agents/skills` → `~/.codex/config.toml`，`<项目>/.agents/skills` → `<项目>/.codex/config.toml`。每个 skill 带 `agents/openai.yaml`（`$corenetic-dataset` / `$corenetic-model` / `$corenetic-train`）。本地 stdio 不在该 yaml 里声明远程 HTTP MCP。

### 5.3 OpenAI Codex

依据官方：stdio 用 `command`/`args`/`env`/`env_vars`；配置在 TOML。

**A. CLI 一键添加**

```bash
codex mcp add corenetic-datahub -- corenetic-mcp
```

**B. `~/.codex/config.toml` 样例**

```toml
[mcp_servers.corenetic-datahub]
command = "corenetic-mcp"
env_vars = ["CORENETIC_DATAHUB_TOKEN", "CORENETIC_DATAHUB_ENDPOINT"]
startup_timeout_sec = 20
tool_timeout_sec = 120
```

项目级：`.codex/config.toml`（仅 trusted project）。

**C. Skills vs instructions**

| | Cursor | Codex |
|---|---|---|
| 流程文档 | `SKILL.md`（Plugin / `~/.cursor/skills`） | 不一定加载 Cursor Skill |
| 补充 | — | MCP initialize 返回的 **`instructions`** 写入同一套精简流程（提交前 validate、禁止瞎 destroy 等） |

同一套流程维护：**Skill 全文** + **从 Skill 生成/同步一截 `instructions` 短文**（实现期用单一 source，避免双份漂移）。

### 5.4 仓库内文档布局（实现期）

```text
docs/mcp-plugin/
  DESIGN.md                 # 本文
  README.md
  install/
    cursor.mcp.json         # 可复制片段
    codex.config.toml       # 可复制片段
    INSTALL.md              # 双端安装步骤 + deeplink 说明
plugin/corenetic-datahub/   # Cursor Plugin 内容（实现后）
src/corenetic/datahub/mcp/  # Server 实现（实现后）
```

### 5.5 Plugin / SDK / venv 关系（不变）

| 路径 | 角色 |
|---|---|
| Plugin 或 Host 配置 | 告诉 IDE 如何启动 MCP、有哪些 Skill |
| pip 安装的 `corenetic-datahub[mcp]`（`corenetic-mcp`） | MCP 真实运行时 |
| `~/.config/corenetic/datahub.yaml` | 用户凭证持久化（CLI/SDK/MCP 共享） |
| 用户项目 `.venv` | 用户业务代码；默认 **不是** MCP 解释器 |
| 本 SDK git clone | 开发源码；普通用户可不 clone |

---

## 6. Tool 面（草案）

与前版相同，另加：

- `auth_status`：只读登录态（account、server、token_source）  
- 训练 logs **必须**截断；禁止无限 follow 灌上下文  

Dataset / Model / Train 列表见前版精选 20～40 个；危险操作 `confirm=true`。

---

## 7. Skill / instructions 草案

三个 Skill：`corenetic-dataset` / `corenetic-model` / `corenetic-train`。  
约定：只用 MCP tools；训练约束对齐 `docs/训练任务.md`。  
MCP `instructions`：压缩版同一约束 +「未登录时引导用户跑 `corenetic-auth login`」。

---

## 8. 分期落地

| 阶段 | 交付 | 验收 |
|---|---|---|
| **P0a 凭证体验** | YAML 配置、优先级、CLI login/友好错误、login 后打印 account | CLI 无 token 无堆栈；login 后日志+控制台可见 account |
| **P0b MCP** | stdio MCP（含 `auth_status` + train 只读/validate）+ Cursor mcp 片段 + Codex toml 片段 + INSTALL | Cursor 与 Codex 均可 list tools / 查任务 |
| **P1** | submit + dataset/model 只读 + Cursor install deeplink + Plugin 骨架 + Skill | 双端能按示例走提交流程 |
| **P2** | 写操作/上传下载、危险确认 | 日常运维 |
| **P3** | 可选 MCP Apps 向导；Marketplace | 可视化选型（不阻塞主线） |

---

## 9. 审阅检查清单

1. **配置文件**：接受 `~/.config/corenetic/datahub.yaml`，优先级 **入参 > env > YAML > 默认**。  
2. **首次交互**：CLI 可 TTY 引导 / `login` 子命令；MCP **不**交互问 token，只返回如何配置。  
3. **登录成功**：CLI/SDK/MCP 均输出或可查 **account**（控制台 + 日志）。  
4. **未登录**：统一文案、无默认堆栈。  
5. **双端**：Cursor（mcp.json + deeplink + 可选 Plugin/Skills）与 OpenAI Codex（config.toml / `codex mcp add` + MCP instructions）；不依赖 docs.codex.io 链上产品。  
6. **运行时**：`corenetic-mcp`（pip 安装进 PATH）；不依赖 uvx。  

通过后按 §8 **P0a → P0b** 开工。
