---
name: get-dataset
description: 获取单个数据集详情（tags、类型、可见性等）
---

# 获取数据集详情

1. 先 `auth_status`。未登录则停止。
2. 参数 `name`：优先用用户给出的稳定标识；不确定时先 `dataset_list` 再让用户选定。
3. 调用 `dataset_get`。
4. 回复关键字段：`name`、`displayName`、`dataType`、`visibility`、`tags` / `qualityTags`、描述。
5. 不要编造字段；上传/改 tags 说明走 CLI `corenetic-dataset`，MCP 只读。
