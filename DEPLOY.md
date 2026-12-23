# 博客部署

博客用 Astro 服务端渲染。当前访问入口为 [博客首页](https://112.126.71.29/)。旧域名 `060147.xyz` 和 `www.060147.xyz` 仍保留在历史配置中，当前公网请求返回 Cloudflare 1033。

## 从共享工作区发布

先检查 Git 状态和线上版本。网页改动验证后，提交并推送到 `origin/main`，再执行发布。

```powershell
git status --short --branch
ssh myblog-deploy status
git push origin main
ssh myblog-deploy deploy
ssh myblog-deploy status
```

`status` 显示线上提交和健康检查。若 `origin/main` 还有其他任务待上线的提交，先协调发布范围。只改文档时通常只需推送。

## 服务器结构

| 项目 | 位置 |
| --- | --- |
| 发布账号 | `myblog-deploy`，仅可通过专用密钥执行 `status` 或 `deploy` |
| 当前发布目录 | `/srv/myblog/state/live` |
| Node 运行时 | `/opt/myblog-node/bin/node` |
| Web 服务 | `myblog-web.service`，用专用账号运行，监听 `127.0.0.1:14321` |
| Nginx 博客配置 | `/www/server/panel/vhost/nginx/myblog.conf` |
| 公开健康检查 | [博客健康检查](https://112.126.71.29/api/health) |

发布程序从 GitHub 拉取 `main`，在新目录安装锁文件指定的依赖并构建。构建成功后才切换发布目录。新版本健康检查失败会尝试恢复上一版本。静态资源由 Nginx 从当前发布目录提供。

旧 PM2 进程和原部署目录保留为回退备份，日常发布使用上面的 SSH 命令。

共享 Windows 账号的 SSH 配置提供 `myblog-deploy` 别名，GitHub 推送使用 Git Credential Manager。需要撤销部署权限时，由服务器管理员移除部署账号 `authorized_keys` 中标记为 `myblog-deploy-workspace` 的公钥。
