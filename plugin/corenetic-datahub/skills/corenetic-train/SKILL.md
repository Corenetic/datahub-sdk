---
name: corenetic-train
description: >-
  提交与观察 Corenetic 模型训练任务。
  在用户提到训练、train job、GPU 任务、集群排队时使用。
---

# Corenetic Train

对齐 `docs/训练任务.md`。只用 MCP tools：
`auth_status`、`train_job_list`、`train_job_status`、`train_job_validate`、
`train_job_submit`、`train_job_logs`、`train_cluster_stats`、
`train_job_stop`、`train_job_destroy`。

## 提交

1. `auth_status`
2. 组装任务 JSON（必填：name、displayName、associatedModel、image*、datasets、startupShell、pythonVersion、gpuType、gpuCount）
3. **必须先** `train_job_validate` 或 `train_job_submit(..., dry_run=true)`
4. 校验通过后再 `train_job_submit`

## 观察

- `train_job_status` 看状态与事件
- `train_job_logs` 只取有限 tail（≤500）；禁止无限 follow
- `train_cluster_stats` 看排队

## 安全闸

- `train_job_stop` / `train_job_destroy` 必须 `confirm=true`，并先向用户说明后果
- 不要擅自 destroy / delete
