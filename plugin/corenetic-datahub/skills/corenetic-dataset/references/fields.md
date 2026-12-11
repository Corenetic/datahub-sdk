# 数据集字段

列表与详情里常见字段：

- `name`：稳定标识；后续 get / metas / 训练 `datasets` 都用它
- `displayName`：展示名，**不能**代替 `name`
- `dataType`：如 MCAP、IMAGE、OTHER、MULTI、FOLDER
- `tags` / `qualityTags`：标签；MCP 无更新 tool，不要自行发明后写回
- `visibility`：常见 PRIVATE
- `description`：描述（若有）

FileMeta：

- `name`：索引名
- `fileType`、`size`、`property`
- `folder` 过滤是数据集内路径前缀，不是本机路径

训练容器挂载常见为 `/dh/datasets/<name>/`（以平台为准）。提交训练前用 `dataset_get` 确认 name 存在。
