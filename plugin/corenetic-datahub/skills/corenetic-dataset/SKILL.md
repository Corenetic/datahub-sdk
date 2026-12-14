---
name: corenetic-dataset
description: >-
  查询 Corenetic DataHub（凝珠阁）数据集与 FileMeta 索引。
  在用户提到数据集、dataset、FileMeta、数据目录、样本列表、dataType、tags 时使用。
---

# Corenetic Dataset

通过本插件 MCP **只读**查询数据集与索引。不要编造 name，不要在对话里收集 token。

对齐能力范围见平台文档「数据集」：Dataset（管控）/ FileMeta（索引）/ DatasetFile（OSS 原始，本期 MCP 不覆盖写）。

## Hosts

- **Cursor** 使用斜杠命令：`/dh-whoami` `/list-datasets` `/get-dataset` `/list-dataset-metas`。
- **Codex** 使用 `$corenetic-dataset`。直接调用下面的 MCP tools。服务名是 `corenetic-datahub`，配置在用户级 `~/.codex/config.toml` 或项目 `.codex/config.toml`。

## When to use

- 搜索、打开、核对某个数据集是否存在
- 查看 `dataType`、`visibility`、`tags` / `qualityTags`、描述
- 按目录或关键字列出 FileMeta 索引
- 训练任务填写 `datasets` 前核对 name
- 用户说「数据集」「dataset」「meta」「数据目录」「样本」

不要用本 skill：提交训练（`corenetic-train`）、列模型产物（`corenetic-model`）、上传/删除文件。

## Instructions

1. **登录**  
   先 `auth_status`。`logged_in` 不为 true 则停止，引导终端：
   ```bash
   corenetic-auth login
   corenetic-auth whoami
   ```
   本地核对可用 [scripts/check_login.py](scripts/check_login.py)。不要用 form/对话收集 token。

2. **搜索列表**  
   `dataset_list`：`keyword`、`owner_account`、`page_size`（默认 20）、`page_num`。  
   name 不确定时先搜，再让用户选定。

3. **详情**  
   `dataset_get(name)`。稳定标识是 `name`（不是 `displayName`）。

4. **索引 Meta**  
   `dataset_metas_list`：`name` + 可选 `folder` / `keyword` / 分页。  
   `folder` 是数据集内相对路径（如 `/uploads/`），禁止本机绝对路径。

5. **边界**  
   只用 [references/tools.md](references/tools.md) 中的 tools。  
   create / upload / delete-meta / delete-file / 改 tags 走 CLI `corenetic-dataset`，不要假装 MCP 已支持。

6. **回复**  
   给出真实 `name` 与下一步（详情 / metas / 给训练用）。空列表如实说无匹配。

字段说明：[references/fields.md](references/fields.md)。  
查询样例：[assets/list-query.example.json](assets/list-query.example.json)。

## Cursor commands

`/dh-whoami` `/list-datasets` `/get-dataset` `/list-dataset-metas`
