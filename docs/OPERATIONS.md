# 部署与运维手册

## 宿主机一键部署

支持在 Debian / Ubuntu / Rocky / AlmaLinux（`x86_64` 与 `aarch64`）服务器上以 `root` 或 `sudo` 一键安装。**默认即部署完整版（探针主核 + 内置转发子内核）**，自动校验 GitHub Release `SHA-256`、创建低权限系统用户 `pulse` 并配置 `systemd` 开机自启：

```bash
# 1. 监听本机 127.0.0.1:18080（全功能单端口，适合已有 Nginx / 1Panel / 宝塔 / Cloudflare Tunnel 反代）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh

# 2. 单域名自动 HTTPS（自动安装配置 Caddy，公开首页 https://域名/ ，管理后台 https://域名/admin）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com

# 3. 生产推荐：公开前台与管理后台双域名物理隔离（公开域名硬拦截 /admin 与 /fl/* 返回 404）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com \
  --admin-domain pulse-admin.example.com

# 4. 可选：仅安装纯粹探针模式（不下载转发引擎、隐藏转发与节点菜单）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com \
  --without-forwarder
```

> 若宿主机原本已运行 Caddy 服务，脚本仅向 `/etc/caddy/conf.d/pulse-observatory.caddy` 写入独立配置片段并按需追加 `import`，**绝不覆盖你原有的其他站点配置**。

## 容器部署

官方多架构镜像 `ghcr.io/kukumi1/pulse-observatory:latest`（支持 `linux/amd64` 与 `linux/arm64`）**单个容器内已同时内置探针主核、正式前端静态产物与转发子内核**。容器启动时自动修复挂载卷权限并降权至非特权用户 `UID 10001` 运行，无需 `--privileged`、`NET_ADMIN` 或 `host` 网络模式：

```bash
# 单行 Docker 启动全功能面板（默认绑定本机 127.0.0.1:18080）
docker run -d \
  --name pulse-observatory \
  --restart unless-stopped \
  -p 127.0.0.1:18080:8080 \
  -e PULSE_PUBLIC_URL=https://pulse.example.com \
  -v "$(pwd)/pulse-data:/data" \
  ghcr.io/kukumi1/pulse-observatory:latest

# 查看首次启动自动生成的 16 位管理员随机密码
docker logs pulse-observatory | grep -A 6 '首次启动已自动生成管理员账号'
```

使用 `docker-compose.yml` 部署：

```bash
curl -fsSLO https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/docker-compose.yml
PULSE_PUBLIC_URL=https://pulse.example.com docker compose up -d
```

若配置前后台双域名隔离，只需多传一个 `PULSE_ADMIN_URL`：

```bash
PULSE_PUBLIC_URL=https://pulse.example.com \
PULSE_ADMIN_URL=https://pulse-admin.example.com \
docker compose up -d
```

### 核心环境变量一览

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `PULSE_PUBLIC_URL` | `http://127.0.0.1:18080` | 公开前台外部访问地址（用于拼装探针一键接入命令与跨域校验） |
| `PULSE_ADMIN_URL` | 空（与公开站同域 `/admin`） | 独立管理后台外部地址（设置后启用双域名安全隔离边界） |
| `PULSE_ENABLE_FORWARDER` | `true` | Docker 容器是否启用内置转发与节点子内核（设 `false` 为纯探针） |
| `PULSE_BIND` / `PULSE_PORT` | `0.0.0.0` / `8080`（容器） | 后端 HTTP 监听地址与端口（宿主机脚本默认为 `127.0.0.1:18080`） |
| `PULSE_DB` | `/data/pulse.sqlite3` | 探针 SQLite 主数据库路径 |
| `PULSE_FORWARDER_DATA_DIR` | `/data/forwarder` | 容器内置转发引擎数据与密钥目录（含 `fluxlite.db`、`master.key`） |

## 反向代理要点

当你使用宝塔、1Panel、Nginx 或自定义 Caddy 反代本机单端口 `127.0.0.1:18080` 时，**无需单独反代 7800 端口**（`18080` 已原生透明代理 `/fl/*`、`/sub/*`、SSE 与 WebSocket），只需确保开启 **WebSocket 升级头** 与 **SSE 零缓冲**：

```nginx
location / {
    proxy_pass http://127.0.0.1:18080;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $http_connection;
    proxy_read_timeout 3600s;
}

# 保障 1 秒级实时吞吐与转发事件流零缓冲立即推送
location ~ ^/(api/nodes/stream|api/admin/stream|fl/api/events)$ {
    proxy_pass http://127.0.0.1:18080;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 3600s;
}
```

## 单一机器底座与端口池

在管理后台 **「工作空间 → 机器 → ＋ 新增机器」** 中，每台 VPS 只需添加一次即可同时具备探针监控与端口转发/建节点能力：

1. **三种接入姿势**：
   - **全能单行命令（推荐）**：填写机器名称（NAT 机可展开预设外部 SSH 端口与可用端口池），复制生成的一条组合命令在目标 VPS 以 `root` 执行，一次自动完成 SSH 公钥授权、Realm 静态内核安装、转发审计 Agent 连接与 `pulse-agent` 实时探针注册，并在后台自动 `1:1` 绑定。
   - **SSH 免登远程部署**：切换到 SSH 直连模式，填入 IP、SSH 端口与密码或私钥（支持选择一台已接入机器作为 **ProxyJump 跳板机** 穿透连接纯内网/国内难连机器），由控制端自动远程完成探针与转发双端部署。
   - **存量后补开启**：若某台机器最初仅以「纯探针」接入，随时可在机器列表点击该行的 **`+ 开启转发`** 按钮一键补装转发能力。
2. **端口池配置准则**：
   - 端口池限定转发引擎可在该机器上自动分配的监听端口范围，默认 **`10000-65535`**（向上顺序选取空闲端口，自动避开低位特权端口）。
   - **NAT 共享 IP 机器务必修改端口池**：必须将起始与结束端口改为服务商实际映射给你的端口区间（例如 `20100-20199`），否则自动分配到映射区间外的端口会导致链路虽在容器内启动但外部无法连入。
   - 分配器会自动合并检查 **面板库已占端口**、**机器 `ss -tuln` 监听端口** 以及 **`iptables-save -t nat` 中被 DNAT/REDIRECT 劫持的隐藏端口**。

## IPv6 入口与 NAT 映射

当运营商晚高峰 IPv4 拥堵而 IPv6 畅通时，可在「转发链路 → IPv6 转发」创建仅通过 IPv6 接入、落地仍走 IPv4 的跨栈中转链路：

- **原生公网 IPv6 机器**：先在机器列表点击「更多 → 重探测转发环境」，面板确认该机具备全局公网 IPv6（排除 `fc00::/7` ULA 私网地址）且 `/proc/sys/net/ipv6/bindv6only` 为 `0` 后，首跳即可开启 IPv6 入口。Realm 会以 `ipv6_only = true` 纯单栈监听 `[::]:端口`，确保客户端流量 100% 真实走 IPv6，且仅影响第 1 跳（后续中转跳无需具备 IPv6）。
- **服务商映射型 IPv6（NAT 机器）**：部分 NAT 服务商提供一个公网 IPv6 入口地址，并在宿主机网关将其转发进容器内部的 IPv4 地址（容器自身只有 `fd` 开头的内网 v6）。此时只需在机器「编辑 → 转发连接与端口池 → **IPv6 入口地址**」中手填服务商提供的公网 IPv6 地址：面板会自动让首跳在容器内按 **IPv4** 监听对应映射端口，对外则展示该公网 IPv6 入口供客户端连接。

## 账号与站点品牌

- **密码统一与 Web SSH 解锁联动**：首次安装自动生成的 16 位随机管理员密码（或升级后首次登录的管理员密码）会自动同步初始化内置转发子内核；后续在 **「系统与账号 → 个人中心 → 修改登录密码」** 更新密码（长度 ≥ 12 位）时，也会自动同步更新 Web SSH 终端的二次解锁密码。
- **命令行应急重置密码**：
  - 宿主机：`curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- --reset-password`
  - Docker：`docker exec -it pulse-observatory reset-password`
- **自定义站点品牌与首页展牌**：进入 **「系统与账号 → 个人中心 → 站点品牌与首页展牌」**，可随时修改公开大屏左上角与浏览器标题的站点名称（1–24 字）、一键显示或隐藏首页插画展牌，并自由定义展牌主标题、左右铭牌与气泡标语，保存后无需重启立即生效。

## MCP 智能接入（AI 客户端运维）

心率跳动原生内置基于 Python 标准库的 **Model Context Protocol (`Streamable HTTP` + 本地 `stdio`)** 服务端，无需额外部署中间件或修改线上 Caddy 反代规则，即可让 **Antigravity、Claude Code、Codex、Cursor** 直接协助查询晚高峰延迟、智能选机、编排多跳转发链路与排查节点故障。

1. **签发与管理细粒度密钥**：
   - 进入管理后台 **「系统与账号 → 个人中心 → MCP 智能接入」**，输入备注名称、选择操作权限并点击 **「＋ 生成密钥」**。
   - 服务端仅持久化 `pmcp_` 密钥的 `SHA-256` 哈希与前缀掩码，明文仅在创建时展示一次并自动填入下方四大 AI 客户端的配置代码块中。
   - 每把密钥支持在列表中随时点击胶囊按钮实时切换：
     - **`只读监控` / `读写编排`**：控制是否允许修改机器配置、触发探测任务以及创建/启停/删除 Realm 转发链路、sing-box 代理节点与客户端订阅；
     - **`允许 SSH` / `禁止 SSH`（独立开关）**：即使赋予了「读写编排」权限，只要未显式开启 `允许 SSH`，AI 也无法调用 `pulse_ssh_exec` 登录任何受控机器终端；
     - **`已启用` / `已停用` 与两步 `吊销`**：停用或吊销后立即驱逐该密钥关联的活跃 `Mcp-Session-Id` 会话。
2. **双接入方式与双域名物理隔离**：
   - **远程 HTTP 直连（推荐）**：主端点路径为 `https://pulse-admin.example.com/api/admin/mcp`（单端口/内网环境同时提供 `/api/mcp` 别名）。在双域名隔离架构下，公开前台域名对所有 MCP 路径硬拦截返回 `404`，且复用现有 `/api/admin/*` 管理域反代规则即可零重载直通。
   - **本地 `stdio` 零依赖桥接**：在面板切换至「本地 stdio 桥接」即可一键下载单文件 `pulse_mcp_stdio.py`（或复制 `curl` 命令下载），仅需本机 Python 3 标准库即可桥接标准输入输出至远程端点。
3. **受控节点 SSH 安全护栏**：
   - `pulse_ssh_exec` 复用内置转发引擎 `AES-256-GCM` 加密保存的机器 SSH 凭据与回环 WebSSH 通道执行非交互命令，自动剥离 ANSI 颜色控制码并设置超时与输出截断保护。
   - 内置命令位置级高危拦截护栏，自动阻断 `reboot`、`shutdown`、`mkfs`、`rm -rf /`、篡改 `authorized_keys` / `/etc/shadow` 等破坏性命令（同时零误伤放行 `last reboot`、`cat /etc/passwd`、`journalctl`、`systemctl status`、`mtr` 等常规排障指令），所有执行与拦截记录均实时写入「操作日志 → 安全审计」。

## 双库无锁热备与恢复

### 必须备份的核心文件

| 部署方式 | 关键文件 | 作用与丢失后果 |
| --- | --- | --- |
| **Docker 容器** | `pulse-data/forwarder/master.key`<br>`pulse-data/pulse.sqlite3`<br>`pulse-data/forwarder/fluxlite.db` | **`master.key` 是解密所有 SSH 凭据与节点密钥的唯一主密钥，务必离线单独备份一份**；两个 `.db/.sqlite3` 分别保存探针历史与转发链路配置。 |
| **宿主机脚本** | `/etc/pulse-observatory/forwarder-master.key`<br>`/var/lib/pulse-observatory/pulse.sqlite3`<br>`/var/lib/pulse-observatory/forwarder/fluxlite.db` | 同上。主密钥与数据库切勿只存放在同一台机器上。 |

### 在线自动与手动热备

进入管理后台 **「系统与账号 → 告警与备份 → 数据备份与配置导出」**：

1. 开启定时自动备份后，系统按设定周期使用 SQLite `VACUUM INTO` 无锁快照同时生成 `pulse-backup-时间戳.sqlite3.gz`（探针主库）与 `pulse-forwarder-backup-时间戳.sqlite3.gz`（转发子库），并按设定保留份数对两套库**分组独立轮转**，互不挤占配额。
2. 支持随时点击「立即创建快照」、「导出主数据库 (.gz)」或「导出脱敏配置包 (.json)」下载至本地电脑保存。

## 平滑升级与节点下线

- **平滑升级面板**：
  - 宿主机一键脚本环境：直接重跑原 `install.sh` 命令（自动生成升级前数据库快照并保留 `/etc/pulse-observatory/pulse.env` 与主密钥）。
  - Docker 环境：执行 `docker compose pull && docker compose up -d`（或重新 `pull` 后使用同一 `-v` 数据卷重建容器）。
  - 升级面板控制端**不会**中断受控机器上正在运行的 Realm 转发与 sing-box 代理服务。
- **彻底下线一台受控 VPS**：
  1. 若该机器仍承载着转发链路或订阅节点，先在面板删除对应链路与节点；
  2. 在面板「机器」列表点击「更多 → 删除机器」（支持已到期失联机器自动免连秒删面板记录）；
  3. 若机器仍在线且不再使用，可在该机器上以 `root` 执行清理命令，干净移除探针服务、转发服务、`FLUXLITE_ACCT` 流量计数链以及面板写入的 `fluxlite-*` SSH 公钥（不影响你自己的 SSH 公钥和其他手工服务）：
     ```bash
     curl -fsSL https://你的管理域名/uninstall-agent.sh | sudo sh
     curl -fsSL https://你的管理域名/fl/uninstall.sh | sudo sh
     ```

## 故障排查

- **朋友从 v1.0.0 Docker 镜像升级后怎样出现「转发与节点」菜单**：只需执行 `docker pull ghcr.io/kukumi1/pulse-observatory:latest` 并重启容器（确保未将 `PULSE_ENABLE_FORWARDER` 设为 `false`），刷新管理后台即可看到完整左侧「转发与节点」菜单。
- **公开大屏实时带宽几秒才跳一次（未进入 1 秒级流式刷新）**：检查前置 Nginx / CDN 是否缓冲了 `/api/nodes/stream`（按上方反代配置为 stream 路径添加 `proxy_buffering off;`；若套了 Cloudflare CDN，确认未开启破坏长连接流式刷新的缓存规则）。
- **点击「SSH 终端」连接失败**：确认前置反向代理已配置 `Upgrade $http_upgrade` 与 `Connection $http_connection`，且 `Host` 头原样透传（Web 终端强制校验 WebSocket `Origin` 与 `Host` 一致以防御跨站劫持）。
- **IPv6 转发链路提示 `Address already in use`**：`[::]:端口` 需要独占该端口的 IPv6 通配空间，在目标机执行 `ss -tlnp | grep <端口>` 检查是否有其他进程已绑定该端口的具体 IPv6 地址，更换一个空闲端口下发即可。
