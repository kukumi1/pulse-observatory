# 部署与运维手册

## 宿主机一键部署

在 Debian / Ubuntu / Rocky / AlmaLinux（`amd64` 或 `arm64`）管理服务器上以 `root` 或 `sudo` 执行：

```bash
# 1. 仅监听本机 127.0.0.1:18080（适合已有反代或 SSH 隧道）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh

# 2. 单域名自动 HTTPS（自动安装并配置 Caddy /etc/caddy/conf.d/pulse-observatory.caddy）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s --   --domain pulse.example.com

# 3. 生产推荐：公开前台与管理后台双域名物理隔离
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s --   --domain pulse.example.com   --admin-domain pulse-admin.example.com
```

> 若宿主机已运行 Caddy 服务，安装脚本仅向 `/etc/caddy/conf.d/pulse-observatory.caddy` 写入独立站点片段并补充 `import`，不会覆盖宿主机原有其他站点配置。

## 容器部署

官方镜像 `ghcr.io/kukumi1/pulse-observatory:latest` 支持 `linux/amd64` 与 `linux/arm64`，内置预构建正式前端，默认以非特权用户 `10001:10001` 运行：

```bash
docker run -d   --name pulse-observatory   --restart unless-stopped   -p 127.0.0.1:18080:8080   -e PULSE_PUBLIC_URL=https://pulse.example.com   -v "$(pwd)/pulse-data:/data"   ghcr.io/kukumi1/pulse-observatory:latest
```

使用 `docker-compose.yml` 启动：

```bash
curl -fsSLO https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/docker-compose.yml
PULSE_PUBLIC_URL=https://pulse.example.com docker compose up -d
```

## 账号与站点品牌

- **获取初始管理员密码**：首次启动会自动初始化账号 `admin` 与 16 位高强度随机密码（宿主机安装结束自动打印，Docker 环境执行 `docker logs pulse-observatory | grep -A 6 '首次启动已自动生成管理员账号'` 查看）。
- **命令行重置密码**：
  - 宿主机：`curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- --reset-password`
  - Docker：`docker exec -it pulse-observatory python3 /app/server.py reset-password`
- **自定义站点品牌与首页展牌**：登录管理后台 → **「个人中心 → 站点品牌与首页展牌」**，可在线修改公开前台的站点名称、开关顶部插画展牌以及修改四块展牌铭牌文案，保存后无需重启即时生效。

## 在线热备与恢复

进入管理后台 **「系统与账号 → 告警与备份 → 数据备份与配置导出」**：

1. **自动无锁定时快照**：基于 SQLite `VACUUM INTO` MVCC 只读快照机制生成紧凑一致性备份（可选 Gzip 压缩），即使在数十台节点 1 秒级并发心跳写入下也绝不锁库或饥饿重试；当启用内置转发子内核时，自动同步生成 `pulse-backup-*.sqlite3.gz` 与 `pulse-forwarder-backup-*.sqlite3.gz` 并分组独立轮转保留份数。
2. **手动导出**：支持随时一键下载最新 SQLite 压缩热备、裸库或已脱敏的 JSON 集群配置包。

## 升级与故障排查

- **平滑升级**：宿主机直接重跑原 `install.sh` 命令（脚本自动在线备份现有 `pulse.sqlite3` 并保留 `/etc/pulse-observatory/pulse.env`）；Docker 环境执行 `docker compose pull && docker compose up -d`。
- **SSE 实时速率不刷新（停留在数秒轮询）**：检查前置反向代理（Nginx / Cloudflare / 自建 Caddy）是否对 `/api/nodes/stream` 与 `/api/admin/stream` 关闭了响应缓冲（Nginx 需设置 `proxy_buffering off;`，Caddy 设置 `flush_interval -1`）。
- **卸载服务**：执行 `install.sh --uninstall` 停止并移除服务与程序（默认保留 `/var/lib/pulse-observatory` 数据；需连同数据库彻底删除时附加 `--uninstall --purge`）。
