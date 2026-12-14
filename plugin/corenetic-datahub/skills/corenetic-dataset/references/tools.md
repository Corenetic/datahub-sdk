# Dataset MCP tools

Codex 用 `$corenetic-dataset` 后调用下表。Cursor 斜杠命令见 `SKILL.md` 的 Hosts。

| Tool | 作用 | 参数 | 注意 |
|---|---|---|---|
| `auth_status` | 登录态 | 无 | account / server / token_source；无明文 token |
| `dataset_list` | 搜索数据集 | keyword、owner_account、page_size、page_num | 默认 page_size=20 |
| `dataset_get` | 单个详情 | name | name 必须来自列表或用户原文 |
| `dataset_metas_list` | FileMeta 索引 | name，可选 folder、keyword、分页 | folder 为数据集内路径 |

未登录或 token 失效时，tool 返回中文说明，进程保持存活。引导 `corenetic-auth login`。

## 不在 MCP 面（用 CLI）

| 能力 | CLI |
|---|---|
| 创建数据集 | `corenetic-dataset create` |
| 更新 tags / qualityTags / property | `corenetic-dataset update-*` |
| 上传 / write | `corenetic-dataset upload` / `write` |
| 删 meta / 删 OSS 文件 | `corenetic-dataset delete-meta` / `delete-file` |
| 列 OSS 原始文件 | `corenetic-dataset files` |
