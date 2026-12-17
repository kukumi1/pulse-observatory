# 部署、双域名隔离与备份恢复指南

## 1. 宿主机单行脚本部署（推荐）

支持 Debian / Ubuntu / Rocky / AlmaLinux 等主流 `systemd` Linux 发行版（`amd64` 与 `arm64`）。脚本会自动校验 `SHA-256`、创建最小权限 `pulse` 系统用户并配置 `systemd` 守护进程：

```bash
# 单域名自动 HTTPS 部署
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- --domain pulse.example.com

# 生产级推荐：公开站与管理后台双域名物理隔离（公开域名访问 /admin 直接返回 404）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com \
  --admin-domain pulse-admin.example.com

# 一键开启内置转发全能模式（同时集成 Realm 多跳转发、sing-box 节点、客户端订阅与 Web SSH 终端）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com \
  --admin-domain pulse-admin.example.com \
  --with-forwarder
```

常用运维操作：
- **平滑无损升级**：重新执行上述同一条命令（自动在线备份 SQLite 并保留原 `.env` 配置与账号密码）。
- **重置管理员密码**：`curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- --reset-password`
- **查看状态**：`systemctl status pulse-observatory`
- **卸载（保留数据）**：`curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- --uninstall`（附加 `--purge` 可连同数据库一并清除）。

---

## 2. Docker / Docker Compose 部署

官方镜像 `ghcr.io/kukumi1/pulse-observatory:latest` 原生支持 `linux/amd64` 与 `linux/arm64`，内置预构建正式前端静态资源，零外部依赖、非 root（`10001:10001`）运行：

```bash
docker run -d \
  --name pulse-observatory \
  --restart unless-stopped \
  -p 127.0.0.1:18080:8080 \
  -e PULSE_PUBLIC_URL=https://pulse.example.com \
  -v $(pwd)/data:/data \
  ghcr.io/kukumi1/pulse-observatory:latest
```

查看首次启动自动生成的管理员随机密码：
```bash
docker logs pulse-observatory | grep -A 6 '首次启动已自动生成管理员账号'
```

忘记密码时一键重置：
```bash
docker exec -it pulse-observatory python3 /app/server.py reset-password
```

使用仓库自带的 `docker-compose.yml` 启动（可选叠加 `--profile forwarder` 开启转发子引擎）：
```bash
PULSE_PUBLIC_URL=https://pulse.example.com docker compose up -d
```

---

## 3. 在线热备与恢复

在管理后台 **「系统与账号 → 告警与备份 → 数据备份与配置导出」** 中：
- 默认开启每 24 小时自动无锁快照（采用 SQLite `VACUUM INTO` MVCC 一致性快照，不中断 1 秒级实时心跳写入；若启用了内置转发子内核，自动成对热备双数据库）；
- 可随时一键下载 `.sqlite3.gz` 压缩热备或脱敏 `.json` 配置包。
