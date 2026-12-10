---
name: corenetic-dataset
description: >-
  查询与管理 Corenetic DataHub（凝珠阁）数据集。
  在用户提到数据集、dataset、FileMeta、数据目录时使用。
---

# Corenetic Dataset

只用 MCP tools：`auth_status`、`dataset_list`、`dataset_get`、`dataset_metas_list`。

## 流程

1. 先 `auth_status`。未登录则引导用户执行 `corenetic-auth login`，不要在对话里收集 token。
2. 用 `dataset_list` 搜索；再用 `dataset_get` / `dataset_metas_list` 看详情与索引文件。
3. 不要编造数据集名；以 tool 返回为准。
