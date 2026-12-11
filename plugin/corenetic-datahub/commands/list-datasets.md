---
name: list-datasets
description: 搜索/列出凝珠阁数据集，返回可继续查询的 name
---

# 列出数据集

1. 先 `auth_status`。未登录则停止。
2. 从用户句子提取 `keyword` / `owner_account`；没有则 `dataset_list` 默认分页（`page_size=20`）。
3. 用表格或短列表回复至少：`name`、`displayName`、`dataType`、`visibility`（有则加 tags）。
4. 询问是否继续 `/get-dataset` 或 `/list-dataset-metas`。不要编造 name。
