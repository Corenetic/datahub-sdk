---
name: corenetic-model
description: >-
  查询 Corenetic DataHub 模型与版本产物。
  在用户提到模型、model、checkpoint、产物列表时使用。
---

# Corenetic Model

只用 MCP tools：`auth_status`、`model_list`、`model_get`、`model_versions`、`model_artifacts`。

## 流程

1. `auth_status` 确认已登录。
2. `model_list` / `model_get` 定位模型。
3. `model_versions` 看版本；`model_artifacts` 列产物（可省略 version 用最新）。
4. 本期不做上传/下载写操作（走 CLI：`corenetic-model`）。
