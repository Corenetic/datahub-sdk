---
name: generate-train
description: 交互生成本地训练任务 YAML 模版（generate，不提交）；可选 git 提交推送
---

# 生成训练任务 YAML 模版

对齐云原生习惯：**generate / dry-run 出本地 YAML，不提交到集群**。

| 生态 | 常见说法 |
|---|---|
| Kubernetes | `kubectl create … --dry-run=client -o yaml`（生成 manifest） |
| KubeRay | `kubectl ray job submit --dry-run`（**generate** RayJob YAML） |
| Helm | `helm create`（scaffold chart；`init` 已是旧 Tiller 语义） |

本命令对应 CLI：`corenetic-train job generate`（`job init` 仅兼容别名）。

与用户交互生成 `training-job.yaml` / `job-template.yaml`（或用户指定路径）。**不要静默提交训练**；生成后可建议 `/validate-train`。

## 0. 准备

1. `auth_status`。未登录仍可先起草本地 YAML，但选模型/数据集前应登录。
2. 在仓库根运行：
   ```bash
   python skills/corenetic-train/scripts/draft_job_context.py
   ```
   （已安装 plugin 时用其绝对路径。）拿到 `codeRepo*`、`suggestedName`、近期提交等。
3. 默认输出文件：当前目录 `training-job.yaml`（用户可改路径）。已存在则先询问覆盖。

## 1. 交互字段（逐项确认，可改）

对每一项：**给出建议值 → 请用户确认或修改 → 再进入下一项**。

| 字段 | 必填 | 如何得到 |
|---|---|---|
| `name` | 是 | 用脚本 `suggestedName`（仓库-分支-日期 slug）；用户可改 |
| `displayName` | 是 | 用 `suggestedDisplayName`；用户可改 |
| `description` | 建议 | 结合近期 git commit + 本次对话目标自动总结；展示给用户修改 |
| `associatedModel` | 是 | **必须用户输入或从列表选**。先 `model_list`/`model_get` 核对 |
| `modelVersion` | 是 | `model_versions` 尽量填最新；展示后允许用户改 |
| `imageUrl` | 是 | 用户至少给 `name:tag`。用脚本 `--expand-image` 补全为 `corenetic-inner-registry.cn-beijing.cr.aliyuncs.com/corenetic-inner/${name}:${tag}`，并设 `imageSource=CUSTOM`、`imageName` |
| `datasets` | 是 | 用户提供列表；每项用 `dataset_get` 核对。挂载路径提示 `/dh/datasets/<name>/` |
| `startupShell` | 是 | 首次启动命令；按 dataset 给占位后请用户改成真实训练命令 |
| `resumeShell` | 建议 | **续训命令**。重启且 `resume=true` 时优先执行本字段；为空则回退到 `startupShell`。向用户询问；可留空字符串 |
| `maxRunSeconds` | 是 | 用户可用 `30m` / `1h` / 秒数；`--parse-duration` 转成秒写入 |
| `codeRepoName` | 是 | 脚本从 `git remote` 解析 |
| `codeRepoUrl` | 是 | 脚本解析；**git/ssh 协议转 https** |
| `codeRepoBranch` | 是 | 当前分支 |

## 2. 固定/默认（可展示，少问）

写入模版时带上（用户未特别要求则用默认）：

- `imageSource: CUSTOM`（由镜像展开得出）
- `pythonVersion: python3.10`
- `gpuType: "4090"`、`gpuCount: 1`
- **不要**写入 `cpuCores`、`memGib`


## 3. 写出文件

1. 按 [assets/job-template.yaml](../skills/corenetic-train/assets/job-template.yaml) 结构写出 YAML。
2. 也可用 CLI 生成骨架后改写：
   ```bash
   corenetic-train job generate training-job.yaml
   ```
3. 本地校验：
   ```bash
   python skills/corenetic-train/scripts/validate_job.py training-job.yaml
   # 或
   corenetic-train job submit --file training-job.yaml --dry-run
   ```
4. 把最终路径与关键字段摘要给用户。询问是否继续 `/validate-train` 或 `/submit-train`（本命令默认不提交）。

## 4. 可选：保存并推送代码

若 `gitStatusPorcelain` 非空或用户可能有未推送提交，**询问**：

> 是否现在 `git add` / `commit` / `push` 到远端，以便训练集群拉到最新代码？

- 仅在用户明确同意后执行；commit message 用任务 `name` + 简短说明。
- 用户拒绝则跳过，并提醒：未推送时远端 `codeRepoBranch` 可能落后。
- 不要强行 `git push --force`。
