# 训练任务必填

`train_job_validate` 与 `scripts/validate_job.py` 使用同一套 SDK 校验，不访问网络。

交互生成本地 YAML 请走 **`/generate-train`**（CLI：`corenetic-train job generate`），并用 `scripts/draft_job_context.py` 拉 git / 镜像 / 超时草稿。  
命名对齐：Kubernetes/KubeRay 用 generate/dry-run 出本地 YAML；`job init` / 旧命令名仅兼容。

## 必填（提交前）

- `name`、`displayName`
- `associatedModel`：先用 `model_get` 确认存在
- `modelVersion`：`/generate-train` 流程中视为必填；尽量用 `model_versions` 最新值，允许用户改
- `imageSource`：`OFFICIAL` 或 `CUSTOM`（短镜像展开后为 CUSTOM）
- `imageName`、`imageUrl`
- `datasets`：至少 1 个非空字符串；先用 `dataset_get` 确认
- `startupShell`：首次启动命令；`pythonVersion`
- `gpuType`：`4090`、`A100`、`H100`
- `gpuCount`：大于 0 的整数
- `maxRunSeconds`：正整数秒（交互时可输入 `30m` / `1h`，脚本转秒）
- `codeRepoName` / `codeRepoUrl` / `codeRepoBranch`：`/generate-train` 从 git remote 解析；git/ssh → https

## 续训（强烈建议在 generate / submit 时确认）

- `resumeShell`：续训命令（字符串，可为空）。
  - 创建任务时写入；后续 `restart` 且 `resume=true` 时**优先**执行 `resumeShell`；未填写则执行 `startupShell`。
  - `/generate-train`、`/submit-train` 都应向用户确认是否填写。

## 镜像短形式

用户可只填 `name:tag`，展开为：

```text
corenetic-inner-registry.cn-beijing.cr.aliyuncs.com/corenetic-inner/${name}:${tag}
```

## 不要写入模版

- `cpuCores`、`memGib`（由平台默认；`/generate-train` 不收集）

## 可选（类型须正确）

- `description`、`requiredDeps`、`createVenv`、`priority`
- `resumeShell`（见上；建议交互确认）
- `shmGib`、`retentionSeconds`：非负整数（若出现）

## 路径

容器内数据集路径常见为 `/dh/datasets/<name>/`。  
`startupShell` / `resumeShell` 占位需在提交前改成真实训练/续训命令。

不要把 token、镜像仓库密码写进 `startupShell`、`resumeShell` 或对话。
