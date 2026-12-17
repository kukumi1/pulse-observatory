# 架构说明

## 系统全景

心率跳动（Pulse Observatory）采用 **「零第三方 Python 运行时依赖 + SQLite WAL + 原生零内联 CSP 前端」** 的极简高可靠架构：

- **服务端（`pulse-server/server.py`）**：基于 Python 3.11+ 标准库 `ThreadingHTTPServer` 与 `sqlite3` WAL 模式构建，单进程承载节点注册、1 秒级实时遥测内存总线、SSE 推送流、历史聚合查询、被动告警调度与无锁在线热备。
- **被控端（`pulse-server/agent.py`）**：单文件 Python 标准库探针，兼容主流 `systemd` 发行版与 Alpine `OpenRC` 极小内存容器，仅主动发起出站 HTTPS 心跳与探测结果上报，**不在受控 VPS 上监听任何端口**。
- **公开实时大屏（`pulse-server/frontend-live/`）**：原生 JavaScript 与 CSS 构建，零前端框架运行时开销，支持由 Caddy 静态直出或由 `server.py` 内置静态缓存直接托管。

## 实时推送与分层聚合

1. **1 秒级 SSE 内存广播**：被控节点高频上报的 CPU、内存、磁盘与网卡实时吞吐速率在服务端经校验后直接推入内存 SSE 通道（`/api/nodes/stream` 与 `/api/admin/stream`），同时使用 Weak ETag（`HTTP 304`）与预压缩 Gzip 缓存服务轮询回退请求，百人同时在线观看大屏亦几乎不产生 SQLite 读盘压力。
2. **延迟样本分层存储（Rollup）**：近期原始脉冲点保留秒/分钟级精细颗粒度用于实时脉搏条与 24h 曲线；历史数据由后台维护线程自动按时间窗聚合归档，兼顾 30 天趋势秒开查询与紧凑磁盘占用。

## 安全与隐私边界

- **双域名物理隔离**：当通过 `--admin-domain` 配置独立管理后台域名时，公开展示域名在网关层对 `/admin`、`/admin.*`、`/api/admin/*` 及 `/fl/*` 直接返回 `404`，访客无法探测后台入口。
- **公开序列化零泄露**：公开接口从数据结构层剥离 `public_ipv4`、`public_ipv6`、`hostname`、自定义探测目标 `host:port` 及机器 `expires_at`（公开页仅展示价格，不展示到期日期）。
- **严格 CSP（零内联脚本与样式）**：前后台 HTML 均强制启用 `script-src 'self'; style-src 'self'`，杜绝 XSS 内联注入面。

## 数据模型

核心数据全部存储于单个 WAL 模式的 `pulse.sqlite3` 中：

- `nodes`：机器资产台账、硬件快照、分组与排序权重、流量配额策略（`traffic_config_json`）、单机测试项开关（`tests_config_json`）及概览默认延迟卡配置。
- `telemetry_history` / `node_traffic_daily`：资源历史水位与永久日度上下行流量账本。
- `observation_targets` / `target_nodes` / `latency_samples`：内置三网、国际锚点与管理员自定义延迟任务及其节点绑定和时序样本。
- `route_traces` / `route_changes` / `speed_samples` / `block_checks` / `node_reports`：回程路由跳点、线路跳变记录、测速结果、封锁状态与 BGP / IP 质量报告。
- `app_settings` / `admin_users` / `admin_sessions` / `audit_events`：站点动态品牌配置（`site_branding`）、告警与自动热备策略、Argon2/PBKDF2 管理员凭据与操作审计日志。
