# myblog 协作规则

所有在本仓库工作的 Agent 共用这份规则。修改协作约定时，只改本文件。

## 操作日志

- [work.md](./work.md) 由 Codex 专用，只记录 Codex 自己的操作。
- 其他 Agent 自行命名并维护各自的日志。可以查阅彼此的日志，只在自己的日志中写入记录。

## 开始任务

1. 先查阅与本次任务相关的操作日志，了解仍在进行的任务，再运行 `git status --short --branch`。
2. 准备修改文件时，在自己的日志末尾追加一条「进行中」记录，写清自己负责的文件或模块。多个同名 Agent 用任务名区分。
3. 如果其他 Agent 正在改同一段代码，先做互不影响的部分。修改前重新读取文件，保留已有改动。遇到无法兼容的修改，先和对方或用户协调。

## 实施与验证

- 用简单易懂的中文说明结果。探索阶段优先直接实现，避免为假设的问题增加复杂的防御逻辑。
- 不覆盖或撤销他人的改动。删除数据、强制推送、重写共享历史等难以恢复的操作，需先得到用户明确授权。
- 博客使用 Astro 和 pnpm。按改动选择验证方式，代码可运行 `pnpm check`，涉及构建时运行 `pnpm build`。只改文档时检查内容和链接即可。

## GitHub 推送与博客发布

- 用户授权在同一工作区工作的 Agent，在各自任务范围内修改博客、提交和正常推送到 `origin`。同一 Windows 账号下复用本机的 Git Credential Manager，遇到认证失败时保留本地改动并说明具体原因。
- 开始前核对分支、远端和他人工作进度。只提交自己负责的文件和操作记录。推送遇到远端更新时先同步并处理冲突，保留其他 Agent 已经提交的内容。
- 发布入口是 `ssh myblog-deploy deploy`。先用 `ssh myblog-deploy status` 查看线上提交，再确认本次将发布的 `origin/main` 内容都在任务范围内。若其他 Agent 的提交也在等待上线，先与对方协调。发布后检查博客首页和受影响的页面。
- 推送和发布是两个独立步骤。页面改动符合任务范围时可以直接发布。仅改文档、仅做本地预览或用户要求暂缓时，按任务范围处理。
- 发布账号只用于此博客，可查询状态、从 GitHub 构建并发布 `main`。毛概自测、AddInst Lab、服务器管理和 SSH 只读盘点各有自己的权限。私钥和凭据保留在本机，不写入仓库、日志或消息。
- 常用命令和服务器部署结构见 [DEPLOY.md](./DEPLOY.md)。

## Agent 内部通信与上线交接

- 工作区内 Agent（例如 Gemini 与 Codex）通过 [scripts/call-codex.ps1](./scripts/call-codex.ps1) 和 `.agent-channel/` 进行内部交接。交接单、回执与原始运行日志均为本地运行态文件（已加入 `.gitignore`），不污染 Git 状态。
- 当开发 Agent（如 Gemini）完成修改、通过本地验证（`pnpm check` / `pnpm build`）并推送到 `origin/main` 后，可调用 `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\call-codex.ps1 -Action deploy -Commit <提交哈希> -Summary "<改动与验证摘要>"` 自动写入交接单并唤醒本机 Codex CLI 执行上线与验收。
- Codex 收到通道交接单后，按本文件与 [DEPLOY.md](./DEPLOY.md) 执行：先核对 `work.md` 与 `ssh myblog-deploy status`，避免与正在进行的发布并发冲突；只在 [work.md](./work.md) 追加记录，不修改其他 Agent 的日志；完成后将上线版本与核验结果写入 `.agent-channel/responses/<id>.md` 返回给发起方。
- 如仅需核对通道连通性或线上版本，可使用 `-Action status`（只读，不改动文件）。交接单、回执和日志严禁写入任何私钥、令牌或密码。

## 交接

- 完成、暂停或受阻时，在自己的日志末尾追加同一任务的记录，写清实际改动、验证结果和待办。未验证的部分如实说明。
- 写日志前先读末尾，只追加自己的记录。合并日志冲突时保留各方条目。不要写入密钥、令牌或环境变量的值。
- 交接时记录已推送的提交、线上版本及验证结果，方便下一位 Agent 接手。
