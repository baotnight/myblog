# 博客部署

博客用 Astro 服务端渲染。当前访问入口为 [博客首页](https://112.126.71.29/)。旧域名 `060147.xyz` 和 `www.060147.xyz` 仍保留在历史配置中，当前公网请求返回 Cloudflare 1033。

## 从共享工作区发布

将目标提交推送到 `origin/main` 后，在仓库根目录执行以下命令。使用同一 Windows 账号下的 Python 3.11+、Git、tar、Node.js、pnpm 和 SSH 别名 `myblog-deploy`。

```powershell
python scripts/deploy.py
```

默认目标是本地 `HEAD`。指定提交用 `--commit <提交哈希>`，只构建、上传并预演解包用 `--check-only`。脚本依据本地的 `origin/main` 记录判断是否已推送。若其他人刚推送了目标提交，先运行 `git fetch origin main`。当前线上版本可用 `ssh myblog-deploy status` 查看。

## 服务器结构

| 项目 | 位置 |
| --- | --- |
| 发布账号 | `myblog-deploy`，日常使用 `status`、`preflight-v1` 和 `prebuilt-v1` |
| SSH 入口及接收程序 | `/usr/local/libexec/myblog-deploy-ssh` 和 `/usr/local/libexec/myblog-receive` |
| 当前发布目录 | `/srv/myblog/state/live` |
| Node 运行时 | `/opt/myblog-node/bin/node` |
| Web 服务 | `myblog-web.service`，用专用账号运行，监听 `127.0.0.1:14321` |
| Nginx 博客配置 | `/www/server/panel/vhost/nginx/myblog.conf` |
| 公开健康检查 | [博客健康检查](https://112.126.71.29/api/health) |

[本机脚本](./scripts/deploy.py) 从目标提交导出独立副本，运行 pnpm 检查和构建。通过已有 SSH 密钥依次发送带长度和 SHA-256 的包头、Git 增量包和 `dist.tar.gz`。

[服务器接收程序](./scripts/receive-release.py) 由管理员安装，日常以博客账号运行。它校验上传内容、持有发布锁并检查线上版本是否已变化。新目录使用服务器缓存离线安装依赖，缓存缺失时发布会中止。预演完成后清理准备目录。正式发布原子切换 `live`，重启博客服务，若本机健康接口或首页检查失败则恢复上一版本。公网检查在切换完成后由本机脚本执行。

仅在更新接收程序时，由管理员将仓库里的 `scripts/receive-release.py` 同步到上述 `myblog-receive` 路径。SSH 入口将两个固定的上传命令交给 `/usr/bin/python3 -I /usr/local/libexec/myblog-receive`。日常发布直接使用现有配置。

旧 PM2 进程和原部署目录保留为回退备份，日常发布使用上面的 SSH 命令。

共享 Windows 账号的 SSH 配置提供 `myblog-deploy` 别名，GitHub 推送使用 Git Credential Manager。需要撤销部署权限时，由服务器管理员移除部署账号 `authorized_keys` 中标记为 `myblog-deploy-workspace` 的公钥。
