---
name: validate-train
description: 本地校验训练任务 YAML/JSON，不访问网络、不提交
---

# 校验训练任务

1. `auth_status`（确认环境可用；本命令校验本身不强制登录网络）。
2. 收集任务对象：用户粘贴、已有 YAML，或先走 `/generate-train` 交互生成。必填见 skill `references/spec.md`。
3. 调用 `train_job_validate`，或 `train_job_submit(..., dry_run=true)`。也可运行 skill 内 `scripts/validate_job.py`。
4. 失败：把错误原文给用户，只改报错字段，不要提交。
5. 成功：展示 name / 模型 / 数据集 / gpuType / gpuCount，询问是否 `/submit-train`。
