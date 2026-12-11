---
name: submit-train
description: 校验通过且用户确认后提交训练任务，返回 task_uid
---

# 提交训练任务

1. `auth_status`。未登录则停止。
2. 用 `dataset_get` / `model_get` 核对配置里的数据集与 `associatedModel`。
3. 先 `train_job_validate` 或 `train_job_submit(dry_run=true)`。失败只修正校验点名的字段。
4. 向用户展示 name、模型、数据集、gpuType、gpuCount；**得到明确同意**后再 `train_job_submit(dry_run=false)`。
5. 回复 `task_uid`。本命令不调用 stop / destroy。
