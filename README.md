<div align="center">

# ❤️ 心率跳动 · Pulse Observatory

**零外部运行时依赖 · 1 秒级实时脉冲 VPS 网络观测与可选转发一体化平台**

[![Release](https://img.shields.io/github/v/release/kukumi1/pulse-observatory?style=flat-square&color=0f7a5a)](https://github.com/kukumi1/pulse-observatory/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/kukumi1/pulse-observatory/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/kukumi1/pulse-observatory/actions/workflows/ci.yml)
[![Docker](https://img.shields.io/badge/GHCR-amd64%20%7C%20arm64-2563eb?style=flat-square&logo=docker)](https://github.com/kukumi1/pulse-observatory/pkgs/container/pulse-observatory)
[![Python](https://img.shields.io/badge/Python-3.11%2B%20Stdlib-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-Apache--2.0-d97706?style=flat-square)](./LICENSE)

</div>

---

**心率跳动（Pulse Observatory）** 是一套轻量、高隐私边界的自托管 VPS 硬件负载与全球网络链路质量观测系统。服务端与探针完全基于 **Python 标准库 + SQLite WAL** 构建（零第三方 `pip` 运行时依赖），前端采用零框架原生 ES 模块与严格 CSP（无内联脚本与内联样式），在 128 MB 内存的 Alpine LXC / NAT 小鸡上亦可流畅运行。

默认部署即为**纯粹的实时探针观测平台**；如需同时管理多跳转发链路与节点订阅，只需在安装时附加 `--with-forwarder`，即可一键启用内置转发子内核（基于 [FluxLite](https://github.com/kukumi1/fluxlite)），在同一个管理后台完成**探针观测 + Realm 转发 + sing-box 节点 + 客户端订阅 + Web SSH 终端**全生命周期管理。

## ✨ 核心特性

- **⚡ 1 秒级 SSE 实时脉冲推送**：实时展示全集群在线状态、上下行吞吐速率、CPU / Steal / iowait、内存、磁盘与历史趋势曲线，支持浅色 / 深色 / 跟随系统三态无缝切换。
- **🧭 四大公开观测视图**：
  - **探针目录**：3D 交互地球仪 + 可自定义插画展牌 + 地区/分组筛选 + 单机 9 维详情页（概览、规格、延迟、测速、国际、回程路由、BGP、IP 质量、性能）；
  - **监控视图**：高密度脉冲色块矩阵（支持详细 / 标准 / 迷你 / 列表 4 种密度切换），一眼总览三网或自定义脉冲丢包与延迟；
  - **多机对比**：多节点硬件规格、实时吞吐与 IPv4 / IPv6 延迟趋势同屏对比；
  - **组网计算器**：自动计算跨区域节点串联 RTT 与中转路径选型。
- **📡 全栈网络质量深度探测**：
  - **国内三网 & 国际多点延迟**：支持分省三网（电信 / 联通 / 移动）IPv4 & IPv6 双栈独立切换，最快支持 **5 秒级**自定义 TCP / ICMP 脉冲任务；
  - **回程路由追踪 & 劣化告警**：识别 CN2 GIA / 9929 / CMIN2 / 163 / 4837 等线路标签，线路发生跳变或劣化时自动推送告警；
  - **三网测速、BGP 路径、IP 质量与端口封锁检测**：按节点独立开关测试项，防止按量计费机器超额耗流。
- **🛡️ 永久流量账本与配额熔断保护**：支持按月/计费周期统计单向或双向流量，达到配额阈值自动告警并熔断高耗流测速任务。
- **🔒 严苛的隐私与前后台物理隔离**：
  - 公开 API 与前端**绝不暴露**任何受控 VPS 的真实公网 IPv4 / IPv6 地址、主机名、到期日期或后台路由；
  - 原生支持**公开前台域名**与**管理后台域名**双域名物理隔离（公开域名访问 `/admin` 直接硬拦截返回 `404`）；
  - 被控端 `pulse-agent` 仅单向出站发起 HTTPS 心跳，**不开任何入站监听端口**。
- **🎨 后台可视化品牌定制 & 无锁在线热备**：
  - 登录后台「个人中心 → 站点品牌与首页展牌」即可随时自定义站点名称与首页展牌标语，即时生效；
  - 内置基于 SQLite `VACUUM INTO` 的在线无锁定时热备与一键导出（启用内置转发时自动成对热备双数据库）。

---

## 🚀 快速部署

### 方式一：宿主机单行脚本一键部署（推荐）

支持主流 `systemd` Linux 发行版（Debian / Ubuntu / Rocky / AlmaLinux，`amd64` & `arm64`），自动校验 `SHA-256`、创建最小权限 `pulse` 用户并启动守护进程：

```bash
# 1. 本机监听模式（默认监听 127.0.0.1:18080，适合自行使用 Nginx / Caddy / Cloudflare Tunnel 反代）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh

# 2. 单域名自动 HTTPS 模式（自动配置 Caddy 申请 TLS 证书，公开页 / ，管理后台 /admin）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com

# 3. 生产推荐：前后台双域名物理隔离模式（公开站硬拦截 /admin 返回 404）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com \
  --admin-domain pulse-admin.example.com

# 4. 全能二合一模式：一键同时启用内置转发子内核（探针 + Realm 转发 + sing-box + 订阅 + Web SSH）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com \
  --admin-domain pulse-admin.example.com \
  --with-forwarder
```

> 首次安装完成后，终端会直接打印自动生成的管理员账号 `admin` 与 **16 位高强度随机密码**（登录后可在「个人中心」修改）。重跑同一条安装命令即可自动备份数据库并完成**无损平滑升级**。

### 方式二：Docker / Docker Compose 一键部署

官方多架构镜像 `ghcr.io/kukumi1/pulse-observatory:latest`（`linux/amd64`、`linux/arm64`）已内置预构建正式前端静态资源，零特权（`UID 10001`）开箱即用：

```bash
docker run -d \
  --name pulse-observatory \
  --restart unless-stopped \
  -p 127.0.0.1:18080:8080 \
  -e PULSE_PUBLIC_URL=https://pulse.example.com \
  -v $(pwd)/data:/data \
  ghcr.io/kukumi1/pulse-observatory:latest

# 查看首次启动自动生成的管理员随机密码
docker logs pulse-observatory | grep -A 6 '首次启动已自动生成管理员账号'
```

或使用仓库自带的 [`docker-compose.yml`](./docker-compose.yml)：

```bash
# 纯探针模式
PULSE_PUBLIC_URL=https://pulse.example.com docker compose up -d

# 探针 + 转发子引擎联动模式
PULSE_PUBLIC_URL=https://pulse.example.com \
PULSE_FLUX_BRIDGE_SECRET=$(openssl rand -hex 32) \
docker compose --profile forwarder up -d
```

---

## 🖥️ 接入被监控 Linux VPS

1. 登录管理后台，进入 **「工作空间 → 机器」**，点击 **「＋ 新增机器」**。
2. 复制生成的一次性单行安装命令（令牌 15 分钟内有效），在被监控 Linux VPS（支持 Debian / Ubuntu / CentOS / Rocky `systemd` 及 Alpine `OpenRC`）上以 `root` 或 `sudo` 执行。
3. 机器上报首次心跳后，点击 **「编辑」** 可设置地区、商家、规格、价格、流量配额与测试项，点击 **「发布」** 即可展示在公开前台。

---

## ⚙️ 常用环境变量与运维命令

| 环境变量 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `PULSE_PUBLIC_URL` | `http://127.0.0.1:18080` | 公开前台外部访问地址（用于拼装 Agent 接入命令） |
| `PULSE_ADMIN_URL` | 空（与公开站同域） | 独立管理后台域名（配置后自动启用双域名导航与安全隔离） |
| `PULSE_BIND` / `PULSE_PORT` | `127.0.0.1` / `18080` | 服务端 HTTP 监听地址与端口 |
| `PULSE_DB` | `/var/lib/pulse-observatory/pulse.sqlite3` | SQLite 主数据库路径 |
| `PULSE_SERVE_PUBLIC_DIR` | `/opt/pulse-observatory/public` | 由 Python 服务端直接托管的正式前端静态目录 |
| `PULSE_FLUX_BRIDGE_SECRET` | 空（默认禁用转发菜单） | 设置共享密钥后自动激活内置转发引擎单点登录与机器联动 |

常用管理命令：
- **重置管理员密码（宿主机）**：`curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- --reset-password`
- **重置管理员密码（Docker）**：`docker exec -it pulse-observatory python3 /app/server.py reset-password`
- **卸载服务（保留数据库）**：`curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- --uninstall`（加 `--purge` 彻底删除数据）
- 进阶双域名 Caddy 静态加速与节点观测手册见 [`deploy/DEPLOY.md`](./deploy/DEPLOY.md) 与 [`deploy/OBSERVATIONS.md`](./deploy/OBSERVATIONS.md)。

---

## 🧪 本地开发与测试

环境要求：**Python 3.11+**（无需安装任何 `pip` 依赖）与 **Node.js 22+**（仅用于打包静态资源与运行无头浏览器测试）：

```bash
# 1. 构建正式前端静态产物（输出至 pulse-server/frontend-live/public/）
node pulse-server/frontend-live/build-release.cjs

# 2. 本地直接启动（含正式前端与管理后台 /admin）
PULSE_SERVE_PUBLIC_DIR=pulse-server/frontend-live/public python3 pulse-server/server.py

# 3. 运行全量后端单元测试、集成流测试与无头浏览器 E2E 回归
python3 -m unittest discover -s pulse-server -p "test_*.py"
python3 pulse-server/test_flow.py
node pulse-server/test_frontend.cjs
```

---

## 🙏 致谢与开源协议

- 地图底图数据源自 [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) 与 [DataV GeoAtlas](https://datav.aliyun.com/portal/school/atlas/area_selector)，国旗矢量图标源自 [Flagcdn](https://flagcdn.com/)；部分观测交互灵感参考 [PickMyVPS](https://www.pickmyvps.com/) 与 [Komari](https://github.com/komari-monitor/komari)（未引入其任何代码）。
- 内置可选转发能力由同作者开源项目 [FluxLite](https://github.com/kukumi1/fluxlite) 驱动。
- 本项目基于 **[Apache License 2.0](./LICENSE)** 开源发布。二次修改或再分发请保留原作者版权声明与修改说明。
