---
name: get-model
description: 获取单个模型详情，供训练 associatedModel 核对
---

# 获取模型详情

1. 先 `auth_status`。未登录则停止。
2. 参数 `name` 不确定时先 `model_list`。
3. 调用 `model_get`。
4. 回复模型标识与关键元信息；说明训练配置里的 `associatedModel` 必须等于此 `name`。
5. 上传/删除产物不在 MCP 面，引导 CLI `corenetic-model`。
