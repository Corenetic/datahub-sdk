---
name: list-models
description: 搜索/列出凝珠阁模型，返回可继续查询的 name
---

# 列出模型

1. 先 `auth_status`。未登录则停止。
2. 从用户句子提取 `keyword` / `account` / `source`；没有关键字时 `model_list` 默认分页。
3. 短列表回复 `name` 及可用的展示信息/来源。
4. 询问是否继续 `/get-model`、`/list-model-versions` 或 `/list-model-artifacts`。不要编造 name。
