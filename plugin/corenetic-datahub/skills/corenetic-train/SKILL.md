---
name: corenetic-train
description: >-
  校验、提交并观察 Corenetic DataHub 训练任务与集群排队。
  在用户提到训练、train job、GPU、集群队列、任务日志、stop/destroy 时使用。
---

# Corenetic Train

只用本插件 MCP。对齐 `docs/训练任务.md`：提交前必须本地校验；危险操作必须用户确认。

## When to use

- 草拟、校验或提交训练任务
- 查看任务列表、状态、事件、截断日志
- 查看集群排队 / 运行规模
- 用户**明确要求**停止任务或立即释放资源

不要用本 skill 浏览数据集正文或模型权重内容；先用 `corenetic-dataset` / `corenetic-model` 核对 name。

## Instructions

### 1. 登录

`auth_status`。未登录则停止，提示：

```bash
corenetic-auth login
```

本地检查：[scripts/check_login.py](scripts/check_login.py)。

### 2. 组装任务

必填与 `gpuType` 枚举见 [references/spec.md](references/spec.md)。  
空白模板：[assets/job-template.yaml](assets/job-template.yaml)。  
仓库已验证示例可参考 SDK `examples/training-job-example.yaml`（勿照搬敏感信息）。

提交前应用 `dataset_get` / `model_get` 核对 `datasets[]` 与 `associatedModel`。

容器内数据集路径常见为 `/dh/datasets/<name>/`，以平台挂载为准。

### 3. 校验（必须）

任选其一，**失败则不要提交**：

- MCP：`train_job_validate` 或 `train_job_submit(dry_run=true)`
- 本地脚本：[scripts/validate_job.py](scripts/validate_job.py)

把校验错误原文给用户，只改报错字段。

### 4. 提交

校验通过后，向用户展示 name / 模型 / 数据集 / gpuType / gpuCount。  
**明确同意**后再 `train_job_submit(dry_run=false)`，回复 `task_uid`。

### 5. 观察

| 需求 | Tool | 约束 |
|---|---|---|
| 列表 | `train_job_list` | `status` 可逗号分隔，如 `QUEUED,RUNNING` |
| 状态/事件 | `train_job_status` | `event_limit` 默认 6 |
| 日志 | `train_job_logs` | `tail` ≤ 500，**禁止 follow** |
| 排队 | `train_cluster_stats` | 只读 |

### 6. 生命周期（安全闸）

| 操作 | Tool | 含义 | 要求 |
|---|---|---|---|
| 停止 | `train_job_stop` | 停止并短期保留资源 | 先说明后果；`confirm=true`；需用户同意 |
| 释放 | `train_job_destroy` | 立即释放资源，不能靠保留资源快速重启 | 先说明后果；`confirm=true`；需用户同意 |

未同意时不要调用；`confirm=false` 会被拒绝。  
MCP **没有** delete / rm；不要编造危险 API。

Tool 全表见 [references/tools.md](references/tools.md)。

## Cursor commands

`/dh-whoami` `/list-train-jobs` `/train-status` `/validate-train` `/submit-train` `/train-logs` `/cluster-stats` `/stop-train` `/destroy-train`
