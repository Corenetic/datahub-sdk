---
name: cluster-stats
description: 查看训练集群排队与运行统计
---

# 集群排队统计

1. `auth_status`。未登录则停止。
2. 调用 `train_cluster_stats`。
3. 用可读摘要回复排队/运行规模等关键数字。
4. 本命令只读；不修改任务、不 stop/destroy。
