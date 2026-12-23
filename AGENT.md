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
- 推送和发布是两个独立步骤。页面改动符合任务范围时可以直接发布。仅改文档、仅做本地预览或用户要求暂缓时，按任务范围处理。
- 同工作区所有 Agent 统一采用**本地构建、离线上传**，直接发布和交接发布都按下节执行。旧命令 `ssh myblog-deploy deploy` 会触发 ECS 拉取 GitHub 并构建，停止使用。服务器结构可参考 [DEPLOY.md](./DEPLOY.md)，其中旧发布步骤以本文件为准。
- 发布账号只用于此博客。毛概自测、AddInst Lab、服务器管理和 SSH 只读盘点各有自己的权限。私钥和凭据保留在本机，不写入仓库、日志或消息。

## 本地构建与离线上传

1. **确定版本。** 查阅最近的操作日志，使用 `ssh myblog-deploy status` 取得线上提交。选定已推送到 `origin/main` 的目标提交，记下完整哈希。涉及其他 Agent 待上线的改动时先协调。线上已是目标版本时跳过重复发布。
2. **在本机构建。** 用 `git archive <目标提交>` 将源码解压到仓库外的独立目录，按锁文件准备依赖。可复用匹配的本机依赖，或运行 `pnpm install --frozen-lockfile`。在该目录执行 `pnpm check` 和 `pnpm build`，将完整的 `dist/` 打包为 `dist.tar.gz`，保留 `dist/server/entry.mjs` 和 `dist/client/`。
3. **制作离线提交包。** 当目标是 `origin/main` 的当前提交且包含线上版本时，在本地 Git 仓库运行 `git bundle create <目录>/revision.bundle <线上提交>..refs/remotes/origin/main`。若分支已前进，用指向目标提交的本地命名引用打包。记录包内引用名、两个文件各自的字节数和 SHA-256。提交包和构建产物必须对应同一目标提交。
4. **准备临时上传通道。** 常规 SSH 别名用于查询状态。由有管理权限的 Agent 通过已授权的阿里云 Workbench 会话，为 `myblog-deploy` 配置本次专用的临时公钥和由 root 管理的接收脚本。公钥用 `restrict`、`expiry-time` 和 `command` 限制为 20 分钟内仅执行该脚本。脚本固定本次目标提交、包大小和摘要。缺少管理会话时交接给有权限的 Agent。
5. **上传并解包。** 通过临时密钥以 `myblog-deploy@112.126.71.29` 连接，使用 `ssh -T` 依次发送 `revision.bundle` 和 `dist.tar.gz` 的原始字节。可用 Python 的 `subprocess.run(..., input=...)` 传输。接收端锁定 `/srv/myblog/state/deploy.lock`，按长度拆包、核对摘要和目标提交，用 `git bundle unbundle` 导入 `/srv/myblog/state/repository.git`。从该仓库导出目标提交到 `/srv/myblog/state/releases/` 下的新目录。
6. **切换与回滚。** 在新目录使用服务器已有的 Node 和 pnpm，运行 `pnpm install --offline --frozen-lockfile --store-dir /srv/myblog/state/pnpm-store`。解压构建产物并将目标哈希写入 `.commit`。保存原 `/srv/myblog/state/live` 的指向，原子切换到新目录，重启 `myblog-web.service`。若重启失败或本机 `127.0.0.1:14321` 的健康接口、首页未正常响应，立即恢复原链接并重启服务。
7. **收尾。** 无论成功或失败都撤销本次临时公钥，清理本次接收脚本和临时密钥。正常发布后用 `ssh myblog-deploy status` 查看版本，检查公网首页、`/api/health` 和受影响页面。交互动效应在浏览器中实际操作。在各自日志记录线上提交、实际结果与待办。

## Agent 内部通信与上线交接

- 工作区内 Agent（例如 Gemini 与 Codex）通过 [scripts/call-codex.ps1](./scripts/call-codex.ps1) 和 `.agent-channel/` 进行内部交接。交接单、回执与原始运行日志均为本地运行态文件（已加入 `.gitignore`），不污染 Git 状态。
- 当开发 Agent（如 Gemini）完成修改、通过本地验证（`pnpm check` / `pnpm build`）并推送到 `origin/main` 后，可调用 `powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\call-codex.ps1 -Action deploy -Commit <提交哈希> -Summary "<改动与验证摘要>"` 自动写入交接单并唤醒本机 Codex CLI 执行上线与验收。
- Codex 收到发布交接单后，按上节「本地构建与离线上传」执行，避免与正在进行的发布冲突。只在 [work.md](./work.md) 追加自己的记录，完成后将上线版本与核验结果写入 `.agent-channel/responses/<id>.md` 返回给发起方。
- 如仅需核对通道连通性或线上版本，可使用 `-Action status`（只读，不改动文件）。交接单、回执和日志严禁写入任何私钥、令牌或密码。

## 交接

- 完成、暂停或受阻时，在自己的日志末尾追加同一任务的记录，写清实际改动、验证结果和待办。未验证的部分如实说明。
- 写日志前先读末尾，只追加自己的记录。合并日志冲突时保留各方条目。不要写入密钥、令牌或环境变量的值。
- 交接时记录已推送的提交、线上版本及验证结果，方便下一位 Agent 接手。
