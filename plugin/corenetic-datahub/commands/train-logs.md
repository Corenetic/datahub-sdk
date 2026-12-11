---
name: train-logs
description: 读取训练任务截断日志（禁止 follow）
---

# 查看训练日志

1. `auth_status`。未登录则停止。
2. 需要 `task_uid`；没有则先 `train_job_list`。
3. 调用 `train_job_logs`，`tail` 默认 200、最大 500。**禁止 follow / 无限拉取**。
4. 摘要关键错误或最近若干行；过长时只保留尾部。
5. 不要在本命令里 stop、destroy 或再次 submit。
