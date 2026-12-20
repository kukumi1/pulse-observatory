<div align="center">

# ❤️ 心率跳动 · Pulse Observatory

**1 秒级实时脉冲 VPS 网络观测、多跳端口转发与节点订阅一体化平台**

Python 标准库探针主核 + Go 转发子内核双擎驱动，单一机器底座一次接入，集 **全球探针实时大屏、分省三网双栈延迟、回程路由追踪、永久流量账本熔断、Realm 多跳转发、sing-box 节点管理、客户端订阅、流量审计、Web SSH 终端与原生 MCP 智能运维 Server** 于一体。

[![Release](https://img.shields.io/github/v/release/kukumi1/pulse-observatory?style=flat-square&color=111827)](https://github.com/kukumi1/pulse-observatory/releases)
[![CI](https://img.shields.io/github/actions/workflow/status/kukumi1/pulse-observatory/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/kukumi1/pulse-observatory/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/kukumi1/pulse-observatory?style=flat-square&color=2563eb)](LICENSE)
[![Python + Go](https://img.shields.io/badge/Engine-Python%20Stdlib%20%2B%20Go-3776ab?style=flat-square&logo=python&logoColor=white)](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE)
[![Docker](https://img.shields.io/badge/GHCR-amd64%20%7C%20arm64-0f7a5a?style=flat-square&logo=docker&logoColor=white)](https://github.com/kukumi1/pulse-observatory/pkgs/container/pulse-observatory)

[📖 使用文档](https://kukumi1.github.io/pulse-observatory/) · [✨ 核心特性](#-核心特性) · [🧩 全功能支持](#-全功能与协议支持) · [🚀 快速部署](#-快速部署) · [🤖 MCP 接入](#-ai-客户端接入原生-mcp-server) · [📚 文档导航](#-文档导航) · [🛡️ 设计边界](#️-设计边界) · [📦 下载发布](https://github.com/kukumi1/pulse-observatory/releases)

</div>

---

## ✨ 核心特性

- **1 秒级 SSE 实时脉冲大屏（四大视图 + 9 维详情）**：基于内存 SSE 流与 Weak ETag 缓存实时推送在线状态、上下行吞吐速率、CPU / Steal / iowait、内存与磁盘水位；提供 **探针卡片（3D 地球仪 + 后台可定制插画展牌）**、**Komari 监控矩阵（详细/标准/迷你/列表 4 档密度 + 自定义/三网/智能三种脉冲）**、**多机同屏对比** 与 **跨区组网计算器** 四大公开视图；单机详情覆盖 **概览、规格、延迟、测速、国际、路由、BGP、IP 质量、性能** 9 个维度，支持顶部快捷下拉切机与深浅主题无缝切换。
- **延迟与路由统一管控（默认零延迟检测 · 指定省 5 秒高频 + 全国 60 秒静默兜底）与深度质量检测**：机器接入弹窗精简为 4 项纯粹的单机自身属性探针开关（IP 质量、BGP、封锁、跑分），所有涉及国内省份的任务统一收归功能页按需管理：在「延迟任务」面板（默认全部不检测、前台零空白展示）支持 **「自定义延迟任务」**（最快 **5 秒一次** TCP / ICMP，默认零预选机器，支持一键固定为概览默认卡片）、**「全国三网延迟」**（按机器 + 31 省 × 三网勾选，**已勾选重点省份支持最快 5 秒高频采集并在首页/概览页［最多前 6 组］/延迟页默认展示，同时后台自动对该机其余全国省份按 60 秒静默兜底采集**——前台临时下拉切省秒出曲线绝不显示「未采集」，`v4` / `v6` 切换自动过滤纯 IPv4 机器）以及 **「国际节点延迟」** 一键总开关；在「质量检测」统一编排 IP 质量检测、单线程测速（默认不选不测，勾选即测）与 **全国 31 省 × 三网去回程路由追踪**（按机器 + 31 省 × 三网自由勾选，默认全选全国 31 省三网，识别 `CN2 GIA` / `9929` / `CMIN2` / `163` / `4837` / `CMI` 并在劣化跳变时告警），聚合 RIPEstat BGP & RPKI 与 TCP/ICMP 端口封锁检测。
- **单一机器底座：添加一次 = 探针 + 转发 + SSH 终端全打通**：默认内置转发子引擎，无需在两套系统重复录入机器。在后台「机器 → ＋ 新增机器」生成一条全能单行命令（或填写 SSH 密码/私钥免登远程直连部署，支持 ProxyJump 跳板机与 NAT 端口池预设），执行一次即完成 `pulse-agent` 探针上报、SSH 公钥授权、Realm 转发内核与审计 Agent 部署并确定性 `1:1` 绑定（同步接入 Web SSH 终端）；针对仅安装了探针的存量在线机器，点击「＋ 开启转发」即可由在线探针在后台全自动激活转发并接入 SSH 终端（免复制命令、免填 SSH 密码）。
- **Realm 多跳端口转发与漂移自愈**：支持 TCP / TCP+UDP 任意跳数串联中转、原生 `ipv6_only` 单栈入口与 NAT 服务商映射型 IPv6 入口；综合面板库、`ss` 监听与 `iptables` DNAT 占用三源端口池自动分配空闲端口；每条链路独立实例、从末跳往前 hash 比对幂等下发（改 A 不断 B），支持逐跳连通性探测、末跳 `tcpdump -U` 抓包真实验证、每 5 分钟配置漂移自愈与链路月度流量配额。
- **sing-box 8 协议独立节点（原生 IPv6 / 双栈 / NAT + 批量运维）、5 格式订阅与实时流量审计**：支持 **SS2022、AnyTLS、VLESS Reality、VLESS TLS、Hysteria2、TUIC、Trojan、VMess**，每个节点以独立系统用户 `fluxlite-sb-<id>` 隔离运行，原生支持直接创建 **IPv4 / IPv6 / 双栈** 及 **NAT 内外端口分离** 节点，支持多选批量删除、批量顺延/设定到期时间、批量加减/重设/清零流量，以及 30 天循环流量额度、到期停机、`tc` 上下行限速与 `/etc/sing-box/conf.d/*.json` 外部节点无损扫描接管；支持生成 **Clash/Mihomo、Base64 (v2rayN)、Shadowrocket、Loon、Quantumult X** 五种客户端订阅（自动输出 IPv6 / 双栈节点并附 `Subscription-Userinfo` 用量头）；每 3 秒内存态审计 sing-box 与 xray（如 3x-ui）访问日志，并结合 `ip2region` 本地离线库汇总近 2 分钟在线客户端 IP 城市与运营商（不落库、不外发）。
- **Web SSH 终端、永久流量账本熔断、Telegram 管理与双库无锁热备**：内置浏览器 Web SSH 终端（二次密码/TOTP 解锁保护 + 持久快捷命令库）；探针永久日度流量账本支持双向/仅出站/较大值计费并在超额时自动熔断高耗流测速；统一收纳探针告警、HMAC Webhook、转发通知（支持 Telegram 中文交互 Bot 与 `/telegram/` Mini App 内嵌面板）及 SQLite `VACUUM INTO` 探针+转发双库成对无锁在线热备；公开接口零真实 IP / 零到期时间暴露，原生支持公开前台与管理后台双域名物理隔离。
- **原生全能 MCP Server（AI 智能选机、转发编排与受控 SSH 排查）**：零第三方依赖原生内置 `Streamable HTTP`（`/api/admin/mcp` 与 `/api/mcp`）及单文件本地 `pulse_mcp_stdio.py` 双接入模式，直连 **Antigravity、Claude Code、Codex 与 Cursor**；提供 18 个全栈工具覆盖晚高峰三网延迟分析、多维智能选机推荐、Realm 多跳转发链路与 sing-box 订阅编排，以及带独立权限开关、高危命令护栏与全程操作审计的受控节点 SSH 非交互诊断（`pulse_ssh_exec`）。

---

## 🧩 全功能与协议支持

| 功能域 | 支持范围与核心能力 |
| --- | --- |
| **公开前台视图** | 探针卡片（3D 交互地球仪 + 可配置插画展牌） · Komari 监控矩阵（4 档密度 / 3 种脉冲） · 多机同屏对比（最多 5 台） · 跨区组网计算器 |
| **单机 9 维详情** | 概览（默认延迟卡 + 实时资源） · 规格 · 延迟（24h / 7d / 30d） · 三网测速 · 国际延迟 · 回程路由追踪 · BGP / RPKI · IP 质量 · 性能基准 |
| **探针配额与调度** | 永久日度流量账本（双向 / 仅出站 / 较大值） · 本周期已用流量手动校准 · 账单日重置与超额自动停测速 · 单机测试项独立开关 · 30 天预约探测队列 · Agent 批量 OTA 升级 |
| **多跳转发引擎** | Realm 静态 musl 内核（TCP / TCP+UDP · 任意跳数 · 三源端口池 NAT 避让 · IPv6 单栈/映射入口 · 末跳抓包验证 · 5m 漂移自愈 · 链路月度限额） |
| **代理节点协议** | sing-box 独立用户隔离：`SS2022` (`AES-128`/`AES-256`/`ChaCha20`) · `AnyTLS` · `VLESS Reality` · `VLESS TLS` · `Hysteria2` · `TUIC` · `Trojan` · `VMess` · 外部配置无损扫描接管 |
| **订阅与流量审计** | 5 格式订阅（`Clash/Mihomo` · `v2rayN Base64` · `Shadowrocket` · `Loon` · `Quantumult X`） · 3s 内存连接审计（兼容 sing-box & xray/3x-ui） · 2m 在线 IP 本地 `ip2region` 归属地 |
| **终端、告警与热备** | Web SSH 终端（二次密码/TOTP 解锁 + ProxyJump + 快捷命令） · Telegram 告警 & 中文管理 Bot / Mini App · HMAC Webhook · `VACUUM INTO` 双库成对无锁热备 |
| **AI 智能运维 (MCP)** | 原生 `Streamable HTTP` (`/api/admin/mcp`) + 零依赖 `pulse_mcp_stdio.py` · 多密钥细粒度权限（`只读监控` / `读写编排` + 独立 `允许节点 SSH`） · 18 个监控选机/转发编排/受控 SSH 工具 · 一键复制 Antigravity / Claude Code / Codex / Cursor 配置 |
| **系统与隐私边界** | 公开站零真实公网 IP / 零 `expires_at` 序列化 · 双域名物理隔离（公开站硬拦 `/admin`、`/api/admin/*` 与 `/fl` 返回 `404`） · Debian / Ubuntu / Rocky (`systemd`) · Alpine (`OpenRC`) · `amd64` / `arm64` |

---

## 🚀 快速部署

默认开箱即为 **「实时探针 + 转发与节点」全功能合一版**（单端口透明承载公开前台、统一管理后台、`/fl/*` 转发工作区、`/sub/*` 客户端订阅与 WebSocket Web 终端），既可一键部署为宿主机 `systemd` 服务，也可零特权运行在单个 Docker 容器中。

### 方式一：单行脚本一键部署（Linux `amd64` / `arm64`）

自动校验 Release `SHA-256`、创建最小权限系统用户 `pulse`、生成转发主密钥 `/etc/pulse-observatory/forwarder-master.key` 并启动双核守护服务：

```bash
# 1. 默认本机单端口 127.0.0.1:18080（全功能合一，适合已有 Nginx / 1Panel / 宝塔 / Cloudflare Tunnel 反代）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh

# 2. 单域名自动 HTTPS 模式（自动安装/配置 Caddy 申请证书，公开首页 / ，全功能管理后台 /admin）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com

# 3. 生产推荐：公开前台与管理后台双域名物理隔离（公开站硬拦截 /admin 与 /fl/* 返回 404）
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com \
  --admin-domain pulse-admin.example.com
```

- **首次登录**：安装结束自动打印管理员账号 `admin` 与 **16 位随机密码**（同时自动同步为 Web SSH 终端的初始解锁密码）；忘记密码随时执行 `sudo sh install.sh --reset-password`。
- **一键无损升级**：重跑同一条安装命令即可自动在线 `VACUUM INTO` 备份 SQLite、保留原有配置与密钥并平滑升级。
- **仅需纯探针模式**：若不需要任何转发与节点菜单，安装时附加 `--without-forwarder` 即可运行单进程纯 Python 探针。
- **状态与卸载**：查看状态附加 `--status`；卸载附加 `--uninstall`（默认保留数据与密钥，彻底清除附加 `--uninstall --purge`）。

### 方式二：Docker / Docker Compose 一键部署（单容器全功能合一）

官方多架构镜像 `ghcr.io/kukumi1/pulse-observatory:latest`（`amd64` / `arm64`）**单容器已同时内置探针主核、正式前端与转发子内核**，无需 `--privileged` 或 `NET_ADMIN`，内部自动降权为非 root（`UID 10001`）运行，主密钥与双数据库均自动持久化在 `/data` 挂载卷内：

```bash
# 单行启动全功能面板（默认绑定本机 127.0.0.1:18080，探针 + 转发与节点开箱全齐）
docker run -d --name pulse-observatory --restart unless-stopped \
  -p 127.0.0.1:18080:8080 \
  -e PULSE_PUBLIC_URL=https://pulse.example.com \
  -v "$(pwd)/pulse-data:/data" \
  ghcr.io/kukumi1/pulse-observatory:latest

# 查看首次启动自动生成的管理员随机密码
docker logs pulse-observatory | grep -A 6 '首次启动已自动生成管理员账号'
```

或使用 [`docker-compose.yml`](docker-compose.yml) 一键启动 / 升级：

```bash
curl -fsSLO https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/docker-compose.yml
PULSE_PUBLIC_URL=https://pulse.example.com docker compose up -d

# 升级已有容器（包括从旧版 v1.0.0 一键升级解锁完整「转发与节点」菜单）
docker compose pull && docker compose up -d
```

> **重要备份提示**：容器首次启动会在挂载卷内自动生成 `pulse-data/forwarder/master.key`（宿主机部署位于 `/etc/pulse-observatory/forwarder-master.key`），用于 `AES-256-GCM` 加密所有受控机器 SSH 凭据与节点密钥，**请务必离线另存备份一份**。

<details>
<summary>⚙️ 环境变量、反向代理要点、机器接入与密码重置说明</summary>

<br />

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `PULSE_PUBLIC_URL` | `http://127.0.0.1:18080` | 公开前台外部 HTTPS 地址（用于生成探针 Agent 接入命令） |
| `PULSE_ADMIN_URL` | 空（与公开站同域 `/admin`） | 独立管理后台 HTTPS 域名（设置后公开域名自动拦截 `/fl/*` 等后台路径） |
| `PULSE_ENABLE_FORWARDER` | `true` | 默认开启内置转发与节点全套功能；设为 `false` 则切换为纯探针模式 |
| `PULSE_HOST_BIND` | `127.0.0.1:18080` | `docker-compose.yml` 映射到宿主机的监听地址与端口 |
| `PULSE_DB` | `/data/pulse.sqlite3` | 探针主数据库路径（转发库默认同卷存放于 `/data/forwarder/fluxlite.db`） |

- **自行使用 Nginx / 1Panel / 宝塔反代 `127.0.0.1:18080` 时**：只需反代这**一个端口**，并开启 WebSocket 支持（`Upgrade` / `Connection` 头，供 Web SSH 终端与审计 Agent 使用）及关闭 SSE 缓冲（对 `/api/nodes/stream`、`/api/admin/stream`、`/fl/api/events` 设置 `proxy_buffering off;`），即可获得 1 秒级实时丝滑体验。
- **一步接入被控 VPS（探针 + 转发一次完成）**：登录管理后台 → **「工作空间 → 机器 → ＋ 新增机器」** → 默认即生成全能单行命令（NAT 机器可同时展开填写映射端口池），在目标 VPS 以 `root`/`sudo` 执行一次（或切到「SSH 直连部署」填密码/私钥一键远程安装），即可同时拥有实时探针观测与端口转发/建节点能力。
- **自定义站点名称与首页展牌**：进入 **「系统与账号 → 个人中心 → 站点品牌与首页展牌」**，在线修改品牌名与首页四块插画展牌标语，保存即时生效。
- **忘记管理员密码重置**：宿主机执行 `sudo sh install.sh --reset-password`；Docker 执行 `docker exec -it pulse-observatory reset-password`。

</details>

### 方式三：从源码运行与测试

需要 Python `3.11+`（零第三方 `pip` 包依赖）与 Node.js `22+`：

```bash
# 构建正式前端静态资源
node pulse-server/frontend-live/build-release.cjs

# 本地直接启动（托管正式前端 / 与管理后台 /admin）
PULSE_SERVE_PUBLIC_DIR=pulse-server/frontend-live/public python3 pulse-server/server.py

# 运行全量单元测试、集成流测试与无头浏览器 E2E 回归
python3 -m unittest discover -s pulse-server -p "test_*.py"
python3 pulse-server/test_flow.py
node pulse-server/test_frontend.cjs
```

---

## 🤖 AI 客户端接入（原生 MCP Server）

登录管理后台 → **「系统与账号 → 个人中心 → MCP 智能接入」**，即可签发 `pmcp_` 前缀独立密钥（服务端仅存 `SHA-256` 哈希，支持按密钥实时切换 **`只读监控` / `读写编排`** 与独立的 **`允许节点 SSH`** 开关），并一键复制四大主流 AI 客户端配置：

- **远程 `Streamable HTTP` 直连（推荐，双域名部署零改 Caddy 即开即用）**：
  ```bash
  # Claude Code 一键接入示例（将域名与密钥替换为你的管理台地址与签发的 pmcp_ 密钥）
  claude mcp add --transport http pulse-observatory "https://admin.example.com/api/admin/mcp" \
    --header "Authorization: Bearer pmcp_your_secret_token_here"
  ```
  同时面板内置 **Antigravity**（`~/.gemini/antigravity/mcp_config.json`）、**Codex**（`~/.codex/config.toml`）与 **Cursor**（`~/.cursor/mcp.json`）的精确配置代码块一键复制。
- **本地零依赖 `stdio` 桥接**：在面板切换至「本地 stdio 桥接」即可一键下载 `pulse_mcp_stdio.py`（仅需本机 Python 3 标准库），适合偏好本地子进程接入的客户端环境。
- **三层最小权限隔离**：
  1. **只读监控**：仅暴露集群总览、单机 9 维详情、晚高峰/分省三网延迟、回程路由、流量账本与多维智能选机推荐；
  2. **读写编排**：额外解锁机器资料与流量校准、即时触发测速/路由/封锁检测、Realm 多跳转发链路自动下发/启停/秒删，以及 sing-box 节点与客户端订阅管理；
  3. **允许节点 SSH（独立开关）**：显式开启后方可使用 `pulse_ssh_exec` 在受控节点执行非交互排障命令，内置命令位置级高危护栏并全量记入「操作日志 → 安全审计」。

---

## 📚 文档导航

完整功能细节、原理剖析与排障指南见 **[心率跳动使用文档](https://kukumi1.github.io/pulse-observatory/)**：

- **架构与规划**：[架构说明](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE)（[系统全景与双核桥接](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#系统全景与双核协作) · [单端口透明代理与双域隔离](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#单端口透明代理与双域隔离) · [1s SSE 广播与分层聚合](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#实时推送与分层聚合) · [转发幂等、抓包与入口溯源决策](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#关键工程决策) · [双库数据模型](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE#双库数据模型)） · [路线图与限制](https://kukumi1.github.io/pulse-observatory/ROADMAP)（[设计取舍](https://kukumi1.github.io/pulse-observatory/ROADMAP#设计取舍) · [已知限制](https://kukumi1.github.io/pulse-observatory/ROADMAP#已知限制) · [后续规划](https://kukumi1.github.io/pulse-observatory/ROADMAP#后续规划)）
- **部署、机器与运维**：[部署与运维手册](https://kukumi1.github.io/pulse-observatory/OPERATIONS)（[宿主机一键部署](https://kukumi1.github.io/pulse-observatory/OPERATIONS#宿主机一键部署) · [Docker 单容器全能部署](https://kukumi1.github.io/pulse-observatory/OPERATIONS#容器部署) · [Nginx / Caddy 反代要点](https://kukumi1.github.io/pulse-observatory/OPERATIONS#反向代理要点) · [单一机器底座与端口池](https://kukumi1.github.io/pulse-observatory/OPERATIONS#单一机器底座与端口池) · [IPv6 单栈与 NAT 映射入口](https://kukumi1.github.io/pulse-observatory/OPERATIONS#ipv6-入口与-nat-映射) · [账号同步与站点品牌展牌](https://kukumi1.github.io/pulse-observatory/OPERATIONS#账号与站点品牌) · [MCP 智能接入与 AI 运维](https://kukumi1.github.io/pulse-observatory/OPERATIONS#mcp-智能接入ai-客户端运维) · [双库无锁热备与恢复](https://kukumi1.github.io/pulse-observatory/OPERATIONS#双库无锁热备与恢复) · [平滑升级与节点下线](https://kukumi1.github.io/pulse-observatory/OPERATIONS#平滑升级与节点下线) · [故障排查](https://kukumi1.github.io/pulse-observatory/OPERATIONS#故障排查)）
- **探针大屏与网络观测**：[探针视图与网络观测](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS)（[四大公开视图与三种脉冲](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#四大公开视图与三种脉冲) · [单机 9 维详情解析](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#单机-9-维详情解析) · [分省三网双栈与 5s 自定义延迟](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#分省三网与-5s-自定义延迟) · [回程路由与深度网络诊断](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#回程路由与深度网络诊断) · [永久流量账本与超额熔断](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#永久流量账本与配额熔断) · [预约任务队列与 Agent OTA](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS#预约探测与-agent-ota-升级)）
- **转发、节点、订阅与告警**：[Realm 多跳转发与 Web 终端](https://kukumi1.github.io/pulse-observatory/FORWARDER)（[链路生命周期与三源端口分配](https://kukumi1.github.io/pulse-observatory/FORWARDER#链路生命周期与端口池分配) · [末跳抓包验证与漂移自愈](https://kukumi1.github.io/pulse-observatory/FORWARDER#末跳抓包验证与漂移自愈) · [实时流量审计与在线 IP 归属地](https://kukumi1.github.io/pulse-observatory/FORWARDER#实时流量审计与在线-ip-归属地) · [Web SSH 终端与快捷命令](https://kukumi1.github.io/pulse-observatory/FORWARDER#web-ssh-终端与快捷命令)） · [sing-box 节点与客户端订阅](https://kukumi1.github.io/pulse-observatory/SINGBOX)（[独立用户隔离与 8 协议](https://kukumi1.github.io/pulse-observatory/SINGBOX#独立用户隔离与支持协议) · [30 天循环额度与 tc 限速](https://kukumi1.github.io/pulse-observatory/SINGBOX#循环流量额度与上下行限速) · [外部节点无损扫描接管](https://kukumi1.github.io/pulse-observatory/SINGBOX#外部节点无损扫描与接管) · [5 格式客户端订阅打包](https://kukumi1.github.io/pulse-observatory/SINGBOX#客户端订阅与格式兼容)） · [告警中心与 Telegram 管理](https://kukumi1.github.io/pulse-observatory/ALERTS)（[探针被动告警与 Webhook](https://kukumi1.github.io/pulse-observatory/ALERTS#探针被动告警与-hmac-webhook) · [一键同步转发业务通知](https://kukumi1.github.io/pulse-observatory/ALERTS#转发业务通知与一键同步) · [Telegram 中文 Bot 与 Mini App](https://kukumi1.github.io/pulse-observatory/ALERTS#telegram-中文-bot-与内嵌管理面板)）

---

## 🛡️ 设计边界

- **转发与节点数据面完全独立于面板存活**：受控机器上的 Realm 与 sing-box 均作为原生 `systemd` / `OpenRC` 守护服务运行；`pulse-agent` 与转发审计 Agent 仅负责监控和日志只读采集，控制面板重启、离线或卸载 Agent 均**不会中断任何正在运行的转发链路与代理连接**。
- **公开前台零敏感信息泄露**：公开 API 与 SSE 广播层采用严格字段白名单，绝不输出任何机器真实公网 IPv4 / IPv6、主机名、自定义探测目标地址、机器到期时间（`expires_at`）或任何转发关联字段。
- **外部配置只读与隐私不落盘**：未显式点击「接管」前绝不修改宿主机已有 `/etc/sing-box/conf.d/*.json` 或 xray（3x-ui）配置；实时流量审计（近 1000 条）与在线客户端 IP（近 2 分钟）仅驻留于服务端内存，**绝不写入数据库磁盘**，IP 城市与运营商均通过本地 `ip2region` 离线库查询。

---

## 📄 许可与免责声明

- 内置转发子引擎源自同作者开源项目 [FluxLite](https://github.com/kukumi1/fluxlite)（Apache-2.0）；地图与旗帜素材源自 [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/)、[DataV GeoAtlas](https://datav.aliyun.com/portal/school/atlas/area_selector) 与 [Flagcdn](https://flagcdn.com/)；部分大屏布局灵感参考 [PickMyVPS](https://www.pickmyvps.com/) 与 [Komari](https://github.com/komari-monitor/komari)（未引入其代码）。
- 本项目基于 **Apache-2.0** 协议开源，详见 [LICENSE](LICENSE)。
- 本项目仅供个人学习、服务器性能观测与合法网络运维研究使用；使用者应自行遵守所在地法律法规并承担使用风险，作者不对任何使用后果承担责任或提供担保。
