---
name: corenetic-train
description: >-
  生成训练任务 YAML 模版、校验提交并观察 Corenetic DataHub 训练与集群排队。
  在用户提到训练、train job、generate YAML、GPU、job-template、集群队列、任务日志、stop/destroy 时使用。
---

# Corenetic Train

只用本插件 MCP + 本地脚本。对齐 `docs/训练任务.md`：提交前必须本地校验；危险操作必须用户确认。

## Hosts

- **Cursor** 使用斜杠命令，见文末列表。生成本地 YAML 走 `/generate-train`。
- **Codex** 使用 `$corenetic-train`，按下面第 2 节逐步确认字段。直接调用 MCP tools。服务名是 `corenetic-datahub`，配置在用户级 `~/.codex/config.toml` 或项目 `.codex/config.toml`。

## When to use

- **生成本地** `training-job.yaml` / `job-template.yaml`（Cursor：`/generate-train`；Codex：`$corenetic-train`）
- 草拟、校验或提交训练任务
- 查看任务列表、状态、事件、截断日志
- 查看集群排队 / 运行规模
- 用户**明确要求**停止任务或立即释放资源

不要用本 skill 浏览数据集正文或模型权重内容；先用 `corenetic-dataset` / `corenetic-model` 核对 name。

## Naming note

生成本地 YAML 模版用 **generate**（不是 init）：

- Kubernetes：`kubectl create … --dry-run=client -o yaml`
- KubeRay：`kubectl ray job submit --dry-run`（generate RayJob YAML）
- Helm：`helm create`（scaffold）；历史 `helm init` 是 Tiller，语义不同

CLI：`corenetic-train job generate`（`job init` 仅兼容别名）。

## Instructions

### 1. 登录

`auth_status`。未登录则停止业务查询/提交，提示：

```bash
corenetic-auth login
```

本地检查：[scripts/check_login.py](scripts/check_login.py)。  
起草本地 YAML 可先进行，但选模型/数据集前应登录核对。

### 2. 生成本地模版（优先）

用户要「生成模版 / generate yaml / job-template」时，按下面步骤交互生成。Cursor 走 `/generate-train`；Codex 用 `$corenetic-train` 执行同一步骤。

1. 运行 [scripts/draft_job_context.py](scripts/draft_job_context.py) 获取：
   - `codeRepoName` / `codeRepoUrl`（git→https）/ `codeRepoBranch`
   - `suggestedName` / `suggestedDisplayName` / `suggestedDescription`（含近期 commit）
2. **逐项与用户确认**（建议值可改）：
   - `description`（自动总结，可改）
   - `name`、`displayName`（自动生成，可改）
   - `associatedModel`（用户输入或选择；`model_list`/`model_get`）
   - `modelVersion`（尽量填最新；可改）
   - `imageUrl`：至少 `name:tag` → `--expand-image` 补全 registry 前缀；写 `imageSource`/`imageName`
   - `datasets`（`dataset_get` 核对）
   - `startupShell`（首次启动，必填）
   - `resumeShell`（续训命令，建议填写；空则重启 resume 时回退 `startupShell`）
   - `maxRunSeconds`：接受 `30m`/`1h`/秒 → `--parse-duration`
   - 三个 `codeRepo*`（脚本解析，可改）
3. **不要**写入 `cpuCores`、`memGib`。
4. 写出 YAML（结构见 [assets/job-template.yaml](assets/job-template.yaml)），或先
   `corenetic-train job generate training-job.yaml` 再改写；然后跑
   [scripts/validate_job.py](scripts/validate_job.py) / `job submit --dry-run`。
5. **可选**：询问是否 `git add` / `commit` / `push`；仅用户明确同意后执行，禁止 force push。

字段细则见 [references/spec.md](references/spec.md)。

### 3. 组装 / 修改已有任务

已有 YAML 时直接编辑。必填与 `gpuType` 见 [references/spec.md](references/spec.md)。  
提交前用 `dataset_get` / `model_get` 核对。容器路径常见 `/dh/datasets/<name>/`。

### 4. 校验（必须）

任选其一，**失败则不要提交**：

- MCP：`train_job_validate` 或 `train_job_submit(dry_run=true)`
- CLI：`corenetic-train job submit --file … --dry-run`
- 本地：[scripts/validate_job.py](scripts/validate_job.py)

把校验错误原文给用户，只改报错字段。

### 5. 提交

校验通过后，向用户展示 name / 模型 / 数据集 / gpuType / gpuCount / maxRunSeconds，以及 `startupShell` / `resumeShell` 是否已填。  
**明确同意**后再 `train_job_submit(dry_run=false)`，回复 `task_uid`。

### 6. 观察

| 需求 | Tool | 约束 |
|---|---|---|
| 列表 | `train_job_list` | `status` 可逗号分隔，如 `QUEUED,RUNNING` |
| 状态/事件 | `train_job_status` | `event_limit` 默认 6 |
| 日志 | `train_job_logs` | `tail` ≤ 500，**禁止 follow** |
| 排队 | `train_cluster_stats` | 只读 |

### 7. 生命周期（安全闸）

| 操作 | Tool | 含义 | 要求 |
|---|---|---|---|
| 停止 | `train_job_stop` | 停止并短期保留资源 | 先说明后果；`confirm=true`；需用户同意 |
| 释放 | `train_job_destroy` | 立即释放资源 | 先说明后果；`confirm=true`；需用户同意 |

未同意时不要调用。MCP **没有** delete。

Tool 全表见 [references/tools.md](references/tools.md)。

## Cursor commands

`/dh-whoami` `/generate-train` `/list-train-jobs` `/train-status` `/validate-train` `/submit-train` `/train-logs` `/cluster-stats` `/stop-train` `/destroy-train`
