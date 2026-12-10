"""MCP initialize instructions shared with Codex / generic hosts."""

from __future__ import annotations

INSTRUCTIONS = """\
你正在通过 Corenetic DataHub MCP 操作凝珠阁（数据集 / 模型 / 训练任务）。

凭证：
- 不要向用户索取 token 明文写入对话；引导用户在终端执行 `corenetic-auth login`。
- 先调用 `auth_status`；若未登录，返回说明并停止业务操作。

训练任务：
- 提交前必须用 `train_job_validate`（或 submit 的 dry_run）校验 YAML/JSON。
- `train_job_logs` 只取有限 tail，禁止无限 follow。
- 危险操作（stop/destroy/delete）必须 `confirm=true`，并向用户确认后果。

约束：
- 只用本 MCP 提供的 tools，不要编造 API 路径。
- 优先只读查询；写操作说明影响后再执行。
"""
