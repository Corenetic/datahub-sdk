---
name: list-model-versions
description: 列出模型版本；用户说「最新」时以返回列表为准
---

# 列出模型版本

1. 先 `auth_status`。未登录则停止。
2. 需要模型 `name`；可选 `source`。
3. 调用 `model_versions`。
4. 列表回复版本号及相关字段。用户要「最新」时，选用返回结果中的最新项，不要自行比较 semver。
5. 可建议下一步 `/list-model-artifacts`。
