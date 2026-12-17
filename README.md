<div align="center">

# ❤️ 心率跳动 · Pulse Observatory

**零外部运行时依赖 · 1 秒级实时脉冲 VPS 网络观测与可选转发一体化平台**

Python 标准库 + SQLite WAL 驱动，专注全球 VPS 硬件实时脉冲、分省三网 IPv4/IPv6 延迟、回程路由追踪、流量账本配额熔断与前后台物理隔离（可选一键启用内置转发子内核）。

[![Release](https://img.shields.io/github/v/release/kukumi1/pulse-observatory?style=flat-square&color=111827)](https://github.com/kukumi1/pulse-observatory/releases)
[![CI](https://img.shields.io/github/actions/workflow/status/kukumi1/pulse-observatory/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/kukumi1/pulse-observatory/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/kukumi1/pulse-observatory?style=flat-square&color=2563eb)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B%20Stdlib-3776ab?style=flat-square&logo=python&logoColor=white)](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE)
[![Docker](https://img.shields.io/badge/GHCR-amd64%20%7C%20arm64-0f7a5a?style=flat-square&logo=docker&logoColor=white)](https://github.com/kukumi1/pulse-observatory/pkgs/container/pulse-observatory)

[📖 使用文档](https://kukumi1.github.io/pulse-observatory/) · [✨ 核心特性](#-核心特性) · [🧩 能力支持](#-能力与观测矩阵) · [🚀 快速部署](#-快速部署) · [📚 文档导航](#-文档导航) · [📦 下载发布](https://github.com/kukumi1/pulse-observatory/releases)

</div>

---

## ✨ 核心特性

- **1 秒级 SSE 实时脉冲大屏**：实时推送全集群在线状态、上下行吞吐速率、CPU / Steal / iowait、内存与磁盘水位；提供 **探针目录（含 3D 交互地球仪与可自定义插画展牌）**、**Komari 高密度监控矩阵（详细/标准/迷你/列表 4 档密度）**、**多机同屏对比** 与 **跨区组网计算器** 四大视图，支持浅色 / 深色 / 跟随系统无缝切换。
- **分省三网双栈与 5 秒级自定义延迟**：内置全国分省三网（电信 / 联通 / 移动）及国际多区域锚点，支持 IPv4 与 IPv6 独立切换与自动过滤纯 IPv4 节点；支持创建最快 **5 秒一次** 的 TCP / ICMP 自定义延迟任务并一键固定为单机概览页默认展示卡片。
- **回程路由、测速、BGP、IP 质量与封锁检测**：自动追踪三网回程路由并识别 CN2 GIA / 9929 / CMIN2 / 163 / 4837 线路跳变与劣化告警；聚合 RIPEstat BGP 路径与 RPKI 状态、三网测速、IP 质量评级与 TCP/ICMP 端口封锁检测，所有测试项支持按单机独立开关。
- **永久流量账本与配额熔断保护**：持久记录每台机器日度上下行流量，支持单向（仅出站）或双向计费周期统计；达到阈值自动发送告警并自动熔断高耗流测速任务，保护按量计费与小流量机器。
- **零外部依赖 Agent 与严苛隐私隔离**：服务端与 `pulse-agent` 仅依赖 Python 标准库，兼容 `systemd` 与 Alpine `OpenRC`（128 MB NAT 容器流畅运行）；Agent 仅单向出站上报，**不开任何入站监听端口**；公开 API 严格剥离所有真实公网 IP、主机名与到期时间，原生支持**公开前台域名**与**管理后台域名**物理隔离。
- **可选一键启用内置转发全能模式**：默认部署为纯粹轻量的探针平台（自动隐藏转发菜单）；安装时附加 `--with-forwarder` 即可联动内置转发子内核（[FluxLite](https://github.com/kukumi1/fluxlite)），在同一管理后台完成机器添加、端口池、Realm 多跳转发、sing-box 8 协议节点、客户端订阅、流量归属地审计与 Web SSH 终端管理。

---

## 🧩 能力与观测矩阵

| 维度 | 支持范围 |
| --- | --- |
| **公开观测视图** | 探针卡片（3D 地球仪 + 9 维单机详情） · Komari 监控视图（4 种密度） · 多机同屏对比 · 跨区组网计算器 |
| **网络探测维度** | 分省三网延迟（IPv4 / IPv6） · 5s 级自定义 TCP/ICMP 脉冲 · 回程路由追踪 · 三网测速 · RIPEstat BGP · IP 质量 · 端口封锁检测 |
| **流量与告警运维** | 永久日度流量账本 · 周期自动重置与配额熔断 · Telegram Bot / HMAC Webhook 告警 · SQLite `VACUUM INTO` 无锁在线热备 |
| **可选转发联动** | `--with-forwarder` 一键激活：Realm 多跳转发 · sing-box 8 协议节点 · 5 格式客户端订阅 · 在线 IP 归属地审计 · Web SSH 终端 |
| **系统与架构** | 控制端与 Agent 均为 Python 3 标准库 · Debian / Ubuntu / Rocky (`systemd`) · Alpine (`OpenRC`) · `amd64` / `arm64` · SQLite WAL |

---

## 🚀 快速部署

管理控制端零第三方 Python 包依赖、不在宿主机改动内核或防火墙规则，既可通过单行脚本部署为 `systemd` 服务，也可以零特权运行在普通 Docker 容器中。

### 方式一：单行脚本一键部署（Linux `amd64` / `arm64`）

自动校验 Release `SHA-256`、创建最小权限系统用户 `pulse` 并配置 `systemd` 开机自启守护进程：

```bash
# 1. 默认本机监听 127.0.0.1:18080（适合已有 Nginx / Caddy / Cloudflare Tunnel 反代）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh

# 2. 单域名自动 HTTPS 模式（自动安装/配置 Caddy 申请证书，首页 / ，管理后台 /admin）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- --domain pulse.example.com

# 3. 生产推荐：前后台双域名物理隔离（公开站硬拦截 /admin 返回 404）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s --   --domain pulse.example.com   --admin-domain pulse-admin.example.com

# 4. 全能二合一模式：同时启用内置转发子内核（探针 + Realm 转发 + sing-box + 订阅 + Web SSH）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s --   --domain pulse.example.com   --admin-domain pulse-admin.example.com   --with-forwarder
```

- **首次登录**：安装结束时终端会打印管理员账号 `admin` 与 **16 位随机密码**；忘记密码随时可执行 `--reset-password` 一键重置。
- **一键无损升级**：重跑同一条安装命令即可自动在线备份 SQLite、保留原配置与账号并平滑升级。
- **状态与卸载**：查看状态附加 `--status`；卸载附加 `--uninstall`（默认保留数据库，彻底清除附加 `--uninstall --purge`）。

### 方式二：Docker / Docker Compose 一键部署（零特权容器）

官方多架构镜像 `ghcr.io/kukumi1/pulse-observatory:latest` 已内置预构建正式前端静态资源，非 root（`UID 10001`）开箱即用：

```bash
# 单行 Docker 启动（默认绑定本机 127.0.0.1:18080）
docker run -d --name pulse-observatory --restart unless-stopped   -p 127.0.0.1:18080:8080   -e PULSE_PUBLIC_URL=https://pulse.example.com   -v "$(pwd)/pulse-data:/data"   ghcr.io/kukumi1/pulse-observatory:latest

# 查看首次启动自动生成的管理员随机密码
docker logs pulse-observatory | grep -A 6 '首次启动已自动生成管理员账号'
```

或使用 [`docker-compose.yml`](docker-compose.yml) 一键启动：

```bash
curl -fsSLO https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/docker-compose.yml
PULSE_PUBLIC_URL=https://pulse.example.com docker compose up -d
```

<details>
<summary>⚙️ 环境变量、密码重置与节点接入说明</summary>

<br />

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `PULSE_PUBLIC_URL` | `http://127.0.0.1:18080` | 公开前台外部地址（用于生成 Agent 接入命令） |
| `PULSE_ADMIN_URL` | 空（与公开站同域） | 独立管理后台域名（设置后自动启用双域名导航与安全边界） |
| `PULSE_BIND` / `PULSE_PORT` | `127.0.0.1` / `18080` | 服务端 HTTP 监听地址与端口 |
| `PULSE_DB` | `/var/lib/pulse-observatory/pulse.sqlite3` | SQLite 主数据库文件路径 |
| `PULSE_SERVE_PUBLIC_DIR` | `/opt/pulse-observatory/public` | 服务端直接托管的正式前端静态产物目录 |
| `PULSE_FLUX_BRIDGE_SECRET` | 空（默认隐藏转发菜单） | 配置共享密钥后激活内置转发子内核 SSO 与机器双向同步 |

- **接入被监控 Linux VPS**：登录管理后台 → **「工作空间 → 机器 → ＋ 新增机器」** → 复制一次性单行接入命令在目标 VPS 以 `root`/`sudo` 执行；收到心跳后点击「发布」即可展示在公开大屏。
- **自定义站点品牌与展牌**：进入后台 **「个人中心 → 站点品牌与首页展牌」**，随时修改站点名称与首页插画展牌标语，保存即时生效。
- **忘记密码重置**：宿主机执行 `sudo sh install.sh --reset-password`；Docker 执行 `docker exec -it pulse-observatory python3 /app/server.py reset-password`。

</details>

### 方式三：从源码运行与测试

需要 Python `3.11+`（无需 `pip install` 任何包）与 Node.js `22+`：

```bash
# 构建正式前端静态资源
node pulse-server/frontend-live/build-release.cjs

# 本地直接启动（同时托管正式前端 / 与管理后台 /admin）
PULSE_SERVE_PUBLIC_DIR=pulse-server/frontend-live/public python3 pulse-server/server.py

# 运行全量单元测试、集成流测试与无头浏览器 E2E 回归
python3 -m unittest discover -s pulse-server -p "test_*.py"
python3 pulse-server/test_flow.py
node pulse-server/test_frontend.cjs
```

---

## 📚 文档导航

完整文档见 **[心率跳动使用文档](https://kukumi1.github.io/pulse-observatory/)**：

- **架构与规划**：[架构说明](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE)（[全景与双域隔离](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#系统全景) · [1s 实时推送与分层存储](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#实时推送与分层聚合) · [隐私与 CSP 安全模型](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#安全与隐私边界) · [数据模型](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#数据模型)） · [路线图与限制](https://kukumi1.github.io/pulse-observatory/ROADMAP)（[设计取舍](https://kukumi1.github.io/pulse-observatory/ROADMAP#设计取舍) · [后续规划](https://kukumi1.github.io/pulse-observatory/ROADMAP#后续规划)）
- **部署与日常运维**：[部署与运维手册](https://kukumi1.github.io/pulse-observatory/OPERATIONS)（[一键脚本与双域名隔离](https://kukumi1.github.io/pulse-observatory/OPERATIONS#宿主机一键部署) · [Docker 与 Compose](https://kukumi1.github.io/pulse-observatory/OPERATIONS#容器部署) · [品牌定制与密码恢复](https://kukumi1.github.io/pulse-observatory/OPERATIONS#账号与站点品牌) · [无锁在线热备与恢复](https://kukumi1.github.io/pulse-observatory/OPERATIONS#在线热备与恢复) · [升级与故障排查](https://kukumi1.github.io/pulse-observatory/OPERATIONS#升级与故障排查)）
- **观测指标与转发联动**：[网络观测与流量配额](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS)（[节点接入与 Alpine 支持](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#接入被监控节点) · [分省三网与 5s 自定义脉冲](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#延迟与自定义脉冲) · [回程路由、BGP 与 IP 质量](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#回程路由与-bgp) · [流量账本与配额熔断](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#流量账本与配额熔断)） · [内置转发全能模式](https://kukumi1.github.io/pulse-observatory/FORWARDER)（[工作原理](https://kukumi1.github.io/pulse-observatory/FORWARDER#架构原理) · [一键开启方式](https://kukumi1.github.io/pulse-observatory/FORWARDER#开启方式) · [单一机器底座联动](https://kukumi1.github.io/pulse-observatory/FORWARDER#单一机器底座)）

---

## 🛡️ 设计边界

- **受控节点零入站暴露**：`pulse-agent` 仅以普通出站 HTTPS 请求向管理站发送心跳与观测结果，不在被监控 VPS 上开启任何监听端口，不接受任意远程 Shell 指令下发。
- **公开前台零敏感字段序列化**：公开接口与 SSE 流采用严格白名单，绝不输出受控机器真实公网 IPv4 / IPv6、主机名、自定义探测目标地址或机器到期时间（`expires_at`）。
- **转发模块完全解耦可选**：不启用 `--with-forwarder` 时系统为 100% 纯 Python 标准库探针面板，零额外进程与菜单干扰；启用时通过本机 `127.0.0.1` 回环与 `HMAC-SHA256` 时间窗签名桥接。

---

## 📄 许可与免责声明

- 地图与旗帜素材源自 [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/)、[DataV GeoAtlas](https://datav.aliyun.com/portal/school/atlas/area_selector) 与 [Flagcdn](https://flagcdn.com/)；部分视图布局灵感参考 [PickMyVPS](https://www.pickmyvps.com/) 与 [Komari](https://github.com/komari-monitor/komari)（未引入其代码）。
- 本项目基于 **Apache-2.0** 协议开源，详见 [LICENSE](LICENSE)。
- 本项目仅供个人学习、服务器性能观测与网络技术研究使用，仅限合法合规场景；使用者应自行遵守所在地法律法规并承担使用风险，作者不对任何使用后果承担责任或提供担保。
