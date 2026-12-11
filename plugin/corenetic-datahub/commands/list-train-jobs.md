---
name: list-train-jobs
description: 列出训练任务，可按 status / keyword 过滤
---

# 列出训练任务

1. 先 `auth_status`。未登录则停止。
2. 可选参数：`keyword`、`status`（逗号分隔，如 `QUEUED,RUNNING`）、`account`、分页。
3. 调用 `train_job_list`。
4. 短列表回复 `task_uid`（或等价 id）、name、status、关键时间字段。
5. 询问是否继续 `/train-status` 或 `/train-logs`。本命令不 stop/destroy/submit。
