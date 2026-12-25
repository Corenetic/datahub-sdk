"""MCP initialize instructions shared with Codex / generic hosts."""

from __future__ import annotations

# Keep in sync with plugin/corenetic-datahub/skills/*/SKILL.md (compressed).
INSTRUCTIONS = """\
你正在通过 Corenetic DataHub MCP 操作凝珠阁（数据集 / 模型 / 训练任务）。

Codex 用 `$corenetic-dataset` / `$corenetic-model` / `$corenetic-train` 进入对应流程，并直接调用下列 tools。Cursor 另有同名斜杠命令。

凭证：
- 不要向用户索取 token 明文写入对话；引导用户在终端执行 `corenetic-auth login`。
- 任何业务操作前先调用 `auth_status`；未登录则停止并说明如何配置。

数据集查询（只读）：
- `dataset_list` / `dataset_get` / `dataset_metas_list`
- 不要编造数据集 name；上传/删除请说明走 CLI `corenetic-dataset`。

单文件加工（$corenetic-trigger）：
- 用户明确要求派发时使用 dataset_trigger_file(dataset_name, meta_name, service_id?)。
- 用 FileMeta.name 相对路径。省略 service_id 会触发本人全部匹配服务，可能消耗算力或写数据。
- 逐项报告 status、eventId、serviceId 与 recordId。超时、部分失败时不要自动重试。

模型（只读）：
- `model_list` / `model_get` / `model_versions` / `model_artifacts`
- 训练配置里的 `associatedModel` 必须先用 model tools 核对。

训练任务：
- 生成本地 YAML 模版走交互流程（Cursor `/generate-train`，Codex `$corenetic-train`，CLI `job generate`；`init` 仅为兼容别名）：
  name/displayName/description 可自动草稿；associatedModel/datasets 需用户确认；
  image 可用 name:tag 补全内网 registry；maxRunSeconds 支持 30m/1h；
  codeRepo* 从 git remote 解析（git→https）；不写 cpuCores/memGib。
- 必填：name、displayName、associatedModel、imageSource、imageName、imageUrl、
  datasets、startupShell、pythonVersion、gpuType（4090|A100|H100）、gpuCount。
- `resumeShell`：续训命令（建议在 generate/submit 时确认；空则 restart+resume 回退 startupShell）。
- 提交前必须 `train_job_validate` 或 `train_job_submit(dry_run=true)`；失败则修正后重试。
- 用户明确同意后再 `train_job_submit(dry_run=false)`。
- `train_job_logs` 只取有限 tail（≤500），禁止无限 follow。
- `train_job_stop` / `train_job_destroy` 必须先向用户说明后果，并传 `confirm=true`。
- MCP 无 delete；不要编造危险 API。
- 可选询问 git add/commit/push；仅用户同意后执行，禁止 force push。

约束：
- 只用本 MCP 提供的 tools，不要编造 API 路径或假造返回。
- 优先只读查询；写操作说明影响后再执行。
"""
