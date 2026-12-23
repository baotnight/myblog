# Agent 内部通信通道（`.agent-channel`）

本目录用于工作区内多 Agent（例如 Gemini 与 Codex）之间的任务交接与回执传递，搭配 [scripts/call-codex.ps1](../scripts/call-codex.ps1) 使用。

## 目录结构

| 路径 | 用途 | Git 跟踪 |
| --- | --- | --- |
| `.agent-channel/requests/<id>.json` | 发起方写入的结构化交接单（包含任务类型、提交哈希、改动摘要、期望回执） | 否（本地运行态） |
| `.agent-channel/responses/<id>.md` | 接收方（Codex）返回的最终执行回执 | 否（本地运行态） |
| `.agent-channel/logs/<id>.log` | 调用过程的原始标准输出/错误日志 | 否（本地运行态） |
| `.agent-channel/latest.json` | 最近一次通道调用的索引指针 | 否（本地运行态） |

## 常用调用方式

在完成本地修改、验证并推送到 `origin/main` 后，通过脚本唤醒本机 Codex CLI 执行上线或状态核对：

```powershell
# 通知 Codex 发布最新提交到线上并验收
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\call-codex.ps1 `
  -Action deploy `
  -Commit fba79c9 `
  -Summary "水墨晕染主题切换已本地构建验证并推送至 origin/main"

# 仅通过通道查询线上状态与验证连通性（只读，不改动文件）
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\call-codex.ps1 -Action status
```

## 安全约定

- 交接单、回执和日志中**不得写入**任何私钥、密码、令牌或敏感环境变量值。
- 协作规则以仓库根目录的 [AGENT.md](../AGENT.md) 为准。
