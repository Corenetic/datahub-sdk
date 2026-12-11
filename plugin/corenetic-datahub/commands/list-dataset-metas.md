---
name: list-dataset-metas
description: 列出数据集 FileMeta 索引（目录/关键字过滤）
---

# 列出数据集索引 Meta

1. 先 `auth_status`。未登录则停止。
2. 需要数据集 `name`。不确定时先 `dataset_list` / `dataset_get`。
3. 调用 `dataset_metas_list`。可选 `folder`（数据集内相对路径，禁止本机绝对路径）、`keyword`、分页。
4. 回复 `name`、`fileType`、`size`、关键 `property`。空结果如实说明。
5. 不要假装已支持上传/删除 meta；写操作走 CLI。
