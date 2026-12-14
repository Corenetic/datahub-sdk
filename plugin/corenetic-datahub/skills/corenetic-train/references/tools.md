# Train MCP tools + 本地脚本

| Tool / 脚本 | 作用 | 约束 |
|---|---|---|
| `auth_status` | 登录态 | 每次会话先调用 |
| `scripts/draft_job_context.py` | git / 镜像 / 超时草稿 | 本地，无网络 DataHub；Cursor `/generate-train`，Codex `$corenetic-train` |
| CLI `job generate` | 写出本地 YAML/JSON 骨架 | 不提交；`job init` 为兼容别名 |
| `train_job_list` | 任务列表 | status 可逗号分隔，如 `QUEUED,RUNNING` |
| `train_job_status` | 概览 + 最近事件 | event_limit 默认 6 |
| `train_job_validate` | 本地校验 JSON/YAML 字符串 | 失败含 `ok: false`；不访问网络 |
| `scripts/validate_job.py` | 校验 YAML 文件 | 与 validate 同规则 |
| `train_job_submit` | 提交 | 先 `dry_run=true`；用户确认后再 false |
| `train_job_logs` | 截断日志 | tail ≤ 500，无 follow |
| `train_cluster_stats` | 排队与运行统计 | 只读 |
| `train_job_stop` | 停止并短期保留资源 | 必须用户同意 + `confirm=true` |
| `train_job_destroy` | 立即释放资源 | 必须用户同意 + `confirm=true` |

`confirm` 不是隐瞒风险的开关。用户没同意时保持 `confirm=false` 或不调用。

## draft_job_context.py 用法

```bash
# 仓库上下文（codeRepo*、建议 name/description、近期 commit）
python scripts/draft_job_context.py --cwd .

# 超时：30m / 1h / 1h30m / 秒数 → maxRunSeconds
python scripts/draft_job_context.py --parse-duration 30m

# 镜像：name:tag → 完整 imageUrl + imageName + imageSource
python scripts/draft_job_context.py --expand-image ubuntu:py310-cu124
```

## 不在 MCP 面

- `delete` / `rm`（删任务记录与 OSS 清理）
- `restart` / `edit` / `edit-restart`
- 无限 follow 日志、embed URL、daily dashboard

上述能力用 CLI `corenetic-train`，且破坏性操作需用户确认。
