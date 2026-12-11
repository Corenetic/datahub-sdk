---
name: destroy-train
description: 立即停止并释放训练资源；必须先获用户明确同意
---

# 销毁训练资源（立即释放）

1. `auth_status`。未登录则停止。
2. 确认 `task_uid`；必要时先 `train_job_status`。
3. **向用户说明后果**：立即释放资源；不能依赖「保留资源」快速重启；任务记录通常仍在，但与 stop 行为不同。MCP **没有** delete。
4. 仅当用户明确同意后，调用 `train_job_destroy(confirm=true)`。未同意绝不调用。
5. 回复操作结果。
