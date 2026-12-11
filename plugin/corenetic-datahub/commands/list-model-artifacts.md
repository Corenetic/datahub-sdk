---
name: list-model-artifacts
description: 列出某模型版本下的产物文件（checkpoint / 配置等）
---

# 列出模型产物

1. 先 `auth_status`。未登录则停止。
2. 需要模型 `name`；`version` 可省略（服务端默认通常为最新）；`path` 仅作目录前缀，如 `weights/`。
3. 调用 `model_artifacts`。
4. 回复路径/文件名与 size（若有）。不要把产物路径写进训练 `startupShell`，除非用户明确给出容器内路径。
5. 下载/上传走 CLI，不要伪造 MCP 写操作。
