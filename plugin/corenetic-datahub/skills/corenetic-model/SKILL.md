---
name: corenetic-model
description: >-
  查询 Corenetic DataHub 模型、版本与产物文件。
  在用户提到模型、model、checkpoint、权重、产物列表、版本号、associatedModel 时使用。
---

# Corenetic Model

通过本插件 MCP **只读**查询模型。版本号与产物路径以 tool 返回为准。

对齐文档「模型管理」中的列表/详情/版本/产物查询；上传、下载脚本、删版本等写操作走 CLI `corenetic-model`。

## Hosts

- **Cursor** 使用斜杠命令：`/dh-whoami` `/list-models` `/get-model` `/list-model-versions` `/list-model-artifacts`。
- **Codex** 使用 `$corenetic-model`。直接调用下面的 MCP tools。服务名是 `corenetic-datahub`，配置在用户级 `~/.codex/config.toml` 或项目 `.codex/config.toml`。

## When to use

- 按关键字找模型，或打开某个模型详情
- 列出版本、确认「最新」版本
- 查看某版本下 checkpoint / 配置 / 权重文件
- 训练任务填写 `associatedModel` / `modelVersion` 前核对是否存在
- 用户说「模型」「model」「checkpoint」「权重」「产物」

不要用本 skill：上传/删除产物、提交训练、浏览数据集正文。

## Instructions

1. **登录**  
   `auth_status`。未登录则停止并提示 `corenetic-auth login`。  
   本地检查：[scripts/check_login.py](scripts/check_login.py)。

2. **定位模型**  
   名称不确定 → `model_list`（`keyword` / `account` / `source` / 分页）。  
   已有准确 name → `model_get`。

3. **版本**  
   `model_versions(name, source?)`。  
   用户说「最新」：选返回列表中的最新项，**不要**自行按 semver 猜测。

4. **产物**  
   `model_artifacts(name, version?, path?)`。  
   `version` 可省略（服务端默认通常最新）。  
   `path` 只作目录前缀，例如 `weights/`。

5. **与训练衔接**  
   训练配置里的 `associatedModel` **必须**等于这里的 `name`。  
   产物路径不要写入 `startupShell`，除非用户明确给出容器内路径。

6. **边界**  
   只用 [references/tools.md](references/tools.md)。  
   upload / download / delete-artifact / 建删版本 → CLI，不要伪造 MCP 调用。

调用样例：[assets/artifact-query.example.json](assets/artifact-query.example.json)。

## Cursor commands

`/dh-whoami` `/list-models` `/get-model` `/list-model-versions` `/list-model-artifacts`
