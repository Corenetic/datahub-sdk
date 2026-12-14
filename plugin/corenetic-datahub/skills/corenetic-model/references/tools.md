# Model MCP tools

Codex 用 `$corenetic-model` 后调用下表。Cursor 斜杠命令见 `SKILL.md` 的 Hosts。

| Tool | 作用 | 参数 | 注意 |
|---|---|---|---|
| `auth_status` | 登录态 | 无 | 无明文 token |
| `model_list` | 搜索模型 | keyword、account、source、page_size、page_num | |
| `model_get` | 模型详情 | name | |
| `model_versions` | 版本列表 | name，可选 source | 「最新」取返回列表，勿猜 semver |
| `model_artifacts` | 版本产物 | name，可选 version、path | version 可省略；path 为目录前缀 |

`source` 用于区分产物来源（训练产出 vs 手工上传等）；不确定可省略。

## 不在 MCP 面（用 CLI）

| 能力 | CLI / 说明 |
|---|---|
| 上传模型目录 | `corenetic-model` 上传（STS + OSS） |
| 下载 | prepare + download.sh 流程（见 docs/模型.md） |
| 创建/删除版本、删产物 | CLI；模型创建/编辑请走 Web |
