# 训练任务必填

`train_job_validate` 与 `scripts/validate_job.py` 使用同一套 SDK 校验，不访问网络。

交互生成本地 YAML 请走 **`/generate-train`**（CLI：`corenetic-train job generate`），并用 `scripts/draft_job_context.py` 拉 git / 镜像 / 超时草稿。  
命名对齐：Kubernetes/KubeRay 用 generate/dry-run 出本地 YAML；`job init` / 旧命令名仅兼容。

## 让用户确认

以下产物输出目录如果不是约定的训练产物目录，需要与用户二次交互是使用代码中自定义的，还是调整为平台规范约束的。
- checkpoints：`/workspace/artifacts/checkpoints`, 
- model: `/workspace/artifacts/model`, （copy自checkpoints，以及copy策略[最后一个、loss最低、xxx其它的策略]）
- 最长运行时长maxRunSeconds：从训练容器进入运行状态开始计时，如果需要下载依赖，该时长也会被计算在内，任务运行至设定的最长运行时长时，会被强制结束，所以请谨慎设置该参数。
- 关于shm，当前已支持shm并挂载到/dev/shm，容量大小固定为训练容器内存的50%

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
- `mlflow`: `experiment:${experiment_nam}/run:{run_id}` (先从代码中查找这个信息，如果没有则为空)

`startupShell` / `resumeShell` 占位需在提交前改成真实训练/续训命令;
不要把 token、镜像仓库密码写进 `startupShell`、`resumeShell` 或对话。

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

容器内挂载的路径约束：

- 数据集路径常见为 `/dh/datasets/<name>/`。  
- 模型挂载到`/dh/models/${modelName}`;
- 源码：会把选中的仓库分支的根目录下的内容平铺到该目录下`/workspace/source`;

训练产物目录约定
```
- 训练产物
/workspace/artifacts/
├── meta/ # 血缘、别名、任务元数据，训练结束后会传到云上
│   ├── job.yaml  #包含模型名称、版本信息
│   ├── lineage.yaml
│   └── aliases.yaml
├── config/  # 本次训练完整配置文件、超参yaml、启动脚本，训练结束后会传到云上
│   ├── config.full.yaml
│   ├── config.yaml
│   ├── dataset_statistics.json
│   └── launch.sh
├── cache/ # 本地SSD中间缓存同步上来的临时中间产物（aug缓存、预处理中间文件、临时日志图片），保留30天
│   └── v000001/...
├── checkpoints/  # 全量中间断点权重（每5epoch保存，支持断点续训），保留30天
│   ├── v000001/...
│   └── v000002/...
└── model/  # 最终交付模型产物，用于推理部署等，训练结束后会传到云上的模型仓库（长期保存）
```



