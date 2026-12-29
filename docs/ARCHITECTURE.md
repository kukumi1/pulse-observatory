# 架构说明

## 系统全景与双核协作

心率跳动（Pulse Observatory）采用 **「Python 标准库实时探针主核 + Go 静态转发子内核 + SQLite WAL 双库协同」** 的一体化架构，在同一管理控制端内无缝融合全球探针观测与多跳转发编排：

```text
                                ┌────────────────────────────────────────────────────────┐
  访客浏览器 ── HTTPS (SSE) ───► │  Pulse Server (Python 3.11+ Stdlib, :8080 / :18080)    │
  管理员浏览器 ─ HTTPS / WSS ──► │   ├─ 1s 实时内存总线 · SSE 广播 · 延迟分层 Rollup         │
  AI 客户端 ─── MCP (HTTP/stdio)►│   ├─ 原生 MCP Server (18 Tools · 细粒度密钥 · SSH 护栏)   │
  探针 Agent ── HTTPS POST ───► │   ├─ 公开白名单序列化 · 流量账本熔断 · 被动告警与双库热备   │
                                │   └─ 单端口透明反向代理 (/fl/*, /sub/*, SSE, WebSocket)  │
                                └──────────────┬───────────────────────────▲─────────────┘
                                               │ 127.0.0.1 回环             │ 127.0.0.1
                                               │ HMAC-SHA256 (±30s 防重放)  │ 透明流式透传
                                               ▼                           │
                                ┌──────────────────────────────────────────┴─────────────┐
                                │  Pulse Forwarder (Go Static Engine, 127.0.0.1:7800)    │
                                │   ├─ SSH 连接池 / ProxyJump · 三源端口池 · Realm 幂等下发 │
                                │   ├─ sing-box 独立用户节点 · 5 格式订阅 · 3s 内存流量审计 │
                                │   └─ Web SSH 终端 · 本地 ip2region · 3s 内存流量审计    │
                                └──────────────┬───────────────────────────▲─────────────┘
                                               │ SSH / ProxyJump           │ WSS 长连接
                                               ▼                           │
                                ┌──────────────────────────────────────────┴─────────────┐
                                │  被控 Linux VPS (systemd / Alpine OpenRC)              │
                                │   ├─ pulse-agent.py (零依赖单向出站上报，零监听端口)       │
                                │   ├─ Realm / sing-box 独立守护服务 (脱离面板独立运行)      │
                                │   └─ fluxlite-agent (可选，3s 审计日志与入口连接只读采集)  │
                                └────────────────────────────────────────────────────────┘
```

### 核心组件职责

| 组件 / 模块 | 运行形态 | 核心职责 |
| --- | --- | --- |
| `pulse-server/server.py` | Python 3.11+ 标准库 | HTTP/SSE 网关、节点身份鉴权、1s 实时指标缓存、管理控制台与公开前端托管 |
| `pulse-server/observations.py` | Python 标准库 | 分省三网、国际锚点与自定义延迟样本校验、回程路由跳点解析与线路标签识别 |
| `pulse-server/latency_rollup.py` | Python 标准库 | 历史延迟样本 5 分钟/小时分层聚合归档与 90 天生命周期清理 |
| `pulse-server/traffic_ledger.py` | Python 标准库 | 永久日度上下行流量账本、计费周期偏移结算与超额自动停测速熔断 |
| `pulse-server/flux_bridge.py` | Python 标准库 | `127.0.0.1` 回环 `HMAC-SHA256` 签名客户端、SSO 会话签发与复用、首账号自举与机器 `1:1` 绑定对齐 |
| `pulse-server/flux_alerts.py` | Python 标准库 | 转发链路失效/恢复（30s 防抖）、链路与 `sing-box` 配额/到期及每日汇总告警引擎，统一复用探针通知通道 |
| `pulse-server/flux_proxy.py` | Python 标准库 | 单端口 `/fl/*`、`/sub/*`、SSE 事件流与 WebSocket（Web 终端 / 审计 Agent）零缓冲透明代理 |
| `pulse-server/mcp_server.py` | Python 标准库 | 原生 `Streamable HTTP` MCP 协议引擎、`pmcp_` 多密钥 `SHA-256` 常量时间鉴权与 18 个全栈监控/转发编排 Tools |
| `pulse-server/mcp_ssh.py` | Python 标准库 | 基于回环 WebSSH 的受控节点非交互 PTY 命令执行、命令位置级高危护栏与流式输出截断保护 |
| `pulse-server/pulse_mcp_stdio.py` | 单文件桥接脚本 | 零依赖本地 `stdio` JSON-RPC 桥接器（支持一键下载，无缝转发至远程 HTTP MCP 端点） |
| `pulse-server/backups.py` | Python 标准库 | 基于 SQLite `VACUUM INTO` 的 MVCC 无锁双库成对快照与独立轮转保留 |
| `pulse-server/agent.py` | 受控机单文件脚本 | 采集 `/proc` 实时 CPU/Steal/iowait/内存/网卡速率、执行并发 TCP/ICMP/测速/路由探测并单向汇报 |
| `pulse-forwarder` (`fluxlited`) | Go 静态二进制 | `AES-256-GCM` 凭据加密、SSH 远程编排 Realm 与 sing-box、客户端订阅渲染、流量审计与 Web SSH |

## 单端口透明代理与双域隔离

1. **单端口开箱全通**：在 Docker 单容器或无前置分流网关的宿主机部署中，`pulse-server` 在同一监听端口上原生承载全套业务：
   - 硬拦截外部对 `/api/internal*` 与 `/fl/api/internal*` 的任何访问并返回 `404`；
   - 将 `/fl/*` 剥离前缀并注入 `X-Pulse-Embed: 1`、`X-Forwarded-Prefix: /fl` 转发至本机 `127.0.0.1:7800`，完整保留原始 `Host` 与 `Origin` 头以通过 WebSocket 同源校验；
   - 对 `/fl/api/events` SSE 事件流与 `/fl/api/nodes/{id}/console`、`/api/agent/ws` WebSocket 升级连接执行**脱离 HTTP 工作线程池（`detach`）**的底层套接字零延迟透传，即使数十台机器常驻审计 WebSocket 也不会占用常规 API 工作线程；
   - 探针接入脚本使用根路径 `/enroll.sh`（以及 `/api/agent/enroll`、`/api/agent/heartbeat`），转发接入脚本使用 `/fl/enroll.sh`（以及 `/api/agent/ws`、`/sub/*`），在同一域名下 100% 正交零冲突。
2. **双域名物理隔离**：生产环境配置 `PULSE_ADMIN_URL`（或 `install.sh --admin-domain`）后，公开前台域名对 `/admin`、`/api/admin/*` 与 `/fl/*` 硬拦截返回 `404`，访客无法探测后台存在。
3. **严格 CSP 与公开白名单**：前后台页面均启用 `script-src 'self'; style-src 'self'` 严格内容安全策略；公开 API 从序列化源头剔除 `public_ipv4`、`public_ipv6`、`hostname`、自定义探测目标 `host:port`、机器 `expires_at` 以及全部 `flux` 关联元数据。

## 实时推送与分层聚合

- **1 秒级 SSE 内存总线**：受控节点上报的实时吞吐与硬件水位在校验后直接写入内存环形队列并通过 `SSE` 推送给所有在线浏览器；轮询回退接口启用 1 秒预压缩 Gzip 与 Weak ETag（`HTTP 304`）缓存，百人同看大屏亦几乎不触发磁盘读取。
- **延迟数据分层 Rollup**：近期脉冲保留精细原始点以支撑秒级脉搏柱与 24 小时波动曲线；后台维护线程每分钟对历史区间自动执行分层聚合，使 7 天与 30 天跨度与多机对比查询在毫秒级返回。

## 关键工程决策

### 为什么每条转发链路运行独立 Realm 实例

Realm 不支持配置热重载，修改配置必须重启进程。若整机共用单个 Realm 进程，修改任意一条转发链路都会掐断该机器上所有其他链路的活跃连接。心率跳动内置转发引擎将每条链路部署为独立的 `fluxlite-relay@<slug>` 服务，并使用与显示名解耦的固定 ASCII `slug` 命名——**修改链路 A 绝不影响链路 B，重命名链路甚至不会触发任何进程重启**。

### 为什么只下发静态 musl 构建的 Realm

GNU glibc 构建的二进制在 Alpine Linux 上会因缺少动态链接器 `/lib64/ld-linux-*.so.2` 而直接报 `not found`（内核返回 `ENOENT`，极易误判为文件丢失或架构错误）。统一使用静态链接的 `musl` 构建可在 Debian、Ubuntu、Rocky 与 Alpine 容器上 100% 一致运行。

### 为什么链路验证必须在末跳抓包

Realm 先在本地 `accept` 客户端 TCP 连接，再异步拨号下一跳。因此即使落地目标完全宕机，在入口侧做普通 TCP 建连测试依然会显示“毫秒级连通”。唯一可信的端到端验证是在**最后一跳机器上使用 `tcpdump -U`（无块缓冲直写）按端口抓包**，亲眼确认探测特征负载真实发往了落地目标。

### 为什么在线客户端 IP 必须从链路入口机采集

在中转链路上，落地 sing-box 看到的来源地址只是上一跳中转机的 IP（且 sing-box 1.8+ 已移除 Proxy Protocol 入站解析）。因此系统采用双源拼图：直连节点的客户端 IP 取自节点自身 sing-box / xray 日志；走中转链路的客户端 IP 由**链路第一跳入口机**上的轻量审计 Agent 读取 `/proc/net/tcp` 与 `tcp6` 的 `ESTABLISHED` 连接，再按链路落地 `机器:端口` 自动映射回目标节点并标注「经 某链路」，同时自动识别并排除面板自有中转机与服务商 NAT 网关。

### 为什么高频心跳下在线备份采用 `VACUUM INTO`

SQLite 传统的分页 `sqlite3_backup_step(pages=N, sleep=...)` 在源库每秒都有 20+ 台探针并发写入 WAL 事务时，会被写事务反复重置回第 1 页导致长时间饥饿循环。改用 `VACUUM INTO` 可在 MVCC 只读快照隔离下一次性流式写出紧凑数据库副本，完全不阻塞 1 秒级心跳写入，亦绝不会被并发写打断。

## 双库数据模型

系统将高频时序观测数据与高敏加密凭据物理分库存储，兼顾 I/O 吞吐与安全隔离：

1. **探针主库（`pulse.sqlite3`）**：
   - `nodes` / `flux_node_links`：机器资产台账、硬件与地域快照、排序权重、流量配额策略、测试项开关、概览默认延迟卡以及与转发引擎机器的 `1:1` 绑定映射；
   - `heartbeats` / `telemetry_history` / `node_traffic_daily`：在线心跳桶、历史硬件水位与永久日度上下行流量账本；
   - `observation_targets` / `target_nodes` / `latency_samples*`：国内三网、国际锚点、自定义延迟任务及其分层时序样本；
   - `route_traces` / `route_changes` / `speed_samples` / `block_checks` / `node_reports` / `benchmark_samples`：回程路由、跳变历史、三网测速、端口封锁、BGP/IP 质量与性能跑分；
   - `app_settings` / `admin_accounts` / `admin_sessions` / `mcp_tokens` / `alert_states` / `alert_logs` / `audit_events`：站点品牌展牌配置、scrypt 管理员凭据、MCP 多密钥 `SHA-256` 哈希与权限台账、告警状态机与操作审计。
2. **转发子库（`forwarder/fluxlite.db`）**：
   - `nodes`：SSH 主机、端口、跳板关系、探测能力（UDP / IPv6 / init 系统）与端口池区间，所有私钥与密码均经主密钥 `master.key` 进行 **`AES-256-GCM`** 加密存储；
   - `routes` / `route_hops`：多跳转发链路定义、入口协议族（`listen_ipv6`）、月度限额及逐跳分配端口与健康采样；
   - `singbox_users` / `subscriptions` / `subscription_users`：独立代理节点加密配置、30 天流量周期基线与客户端订阅集合独占关联；
   - `users` / `user_recovery` / `console_commands`：Argon2id 凭据、可选 TOTP 与恢复码及 Web 终端持久快捷命令。
