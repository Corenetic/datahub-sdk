# 训练任务必填

`train_job_validate` 与 `scripts/validate_job.py` 使用同一套 SDK 校验，不访问网络。

## 必填

- `name`、`displayName`
- `associatedModel`：先用 `model_get` 确认存在
- `imageSource`：`OFFICIAL` 或 `CUSTOM`
- `imageName`、`imageUrl`
- `datasets`：至少 1 个非空字符串；先用 `dataset_get` 确认
- `startupShell`、`pythonVersion`
- `gpuType`：`4090`、`A100`、`H100`
- `gpuCount`：大于 0 的整数

## 可选（类型须正确）

- `modelVersion`、`description`、`requiredDeps`、`createVenv`、`priority`
- `codeRepoName` / `codeRepoUrl` / `codeRepoBranch`
- `cpuCores`、`memGib`、`shmGib`、`maxRunSeconds`、`retentionSeconds`：非负整数

## 路径

容器内数据集路径常见为 `/dh/datasets/<name>/`（与 `examples/training-job-example.yaml` 一致）。  
模板里的路径是占位，提交前按用户真实挂载改 `startupShell`。

不要把 token、镜像仓库密码写进 `startupShell` 或对话。
