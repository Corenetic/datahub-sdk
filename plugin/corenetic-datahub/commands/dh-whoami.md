---
name: dh-whoami
description: 检查凝珠阁登录态（account / server / token_source），未登录只引导 corenetic-auth login
---

# 检查登录态

1. 调用 MCP `auth_status`。
2. 若 `logged_in` 为 true，回复 `account`、`server`、`token_source`。
3. 若未登录或 token 无效，停止业务查询，请用户在终端执行：
   ```bash
   corenetic-auth login
   corenetic-auth whoami
   ```
4. 不要索取、复述或把 token 写入对话。
