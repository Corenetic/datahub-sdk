---
name: stop-train
description: 停止训练任务但短期保留资源；必须先获用户明确同意
---

# 停止训练（保留资源）

1. `auth_status`。未登录则停止。
2. 确认 `task_uid`；必要时先 `train_job_status` 展示当前状态。
3. **向用户说明**：停止后短期保留资源，可能较快重启；与 destroy（立即释放）不同。
4. 仅当用户明确同意后，调用 `train_job_stop(confirm=true)`。未同意时保持 `confirm=false` 或不调用。
5. 回复操作结果；不要顺便 destroy。
