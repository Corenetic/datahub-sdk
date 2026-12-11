---
name: train-status
description: 查看训练任务状态、概览与最近事件
---

# 查看训练状态

1. `auth_status`。未登录则停止。
2. 没有 `task_uid` 时先 `train_job_list`，让用户选定一条。
3. `train_job_status`（`event_limit` 默认 6）汇总 status、最近事件。
4. 用户要日志时再建议 `/train-logs`；不要在本命令里 follow、stop、destroy 或 submit。
