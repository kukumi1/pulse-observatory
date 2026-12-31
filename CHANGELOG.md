# Changelog

All notable changes to **Pulse Observatory (心率跳动)** are documented in this file.

## [1.4.6] - 2026-12-31

### Fixed
- **Public Frontend Instant-Load & Cache Avalanche Regression (`server.py`, `observations.py`, `latency_rollup.py`, `backups.py`, `live.js`)**: Fixed a regression where latency reports from unpublished nodes or nodes with stale `live_latencies` categories repeatedly triggered `bump_obs_version(invalidate=True)` every 5 seconds, wiping `network_summary_cache`, `report_summary_cache`, and `public_nodes_cache` and forcing public `/api/nodes` requests to block on full recomputation; added zero-lock in-memory `live_latencies` overlay onto cached `network_summary`, moved `public_nodes_cache` lookup before SQLite connection acquisition, added `block_summary_cache`, startup pre-compressed gzip for text JS/CSS/HTML assets, non-blocking SWR refresh on production config/node mutations, shortened `/api/agent/observations` SQLite write-lock window with `executemany`, pruned empty pulse SQL lookups in `build_network_summaries`, and upgraded the frontend `pulse.live.snap.v1` snapshot to a 7-day TTL with automatic quota-safe compaction and non-competing cold-start SSE attachment.

## [1.4.5] - 2026-12-30

### Changed
- **Redesigned Telegram Alert Card Layout & Removed Public Panel Link (`alerts.py`, `flux_alerts.py`, `server.py`, `mcp_server.py`)**: Upgraded all Telegram Bot alert notifications from plain text to structured native Telegram HTML `<blockquote>` cards (with automatic `<blockquote expandable>` collapsing for 4+ route changes), concise aligned Chinese key-value labels, deduplicated node/route headers, inline `<code>` wrapping for `IP:Port`/paths/timestamps/traffic metrics/progress bars (eliminating unwanted auto-links while enabling one-tap copy), bold emphasis on outage durations/verdicts/ratios, balanced tag-safe truncation, and complete removal of the trailing `打开心率跳动公开面板` link while keeping Webhook and Admin Alert Logs clean plain text.

## [1.4.4] - 2026-12-30

### Added
- **Admin Node List Compact IPv4 / IPv6 Hover Popover & One-Click Copy (`server.py`, `admin.js`, `admin.css`)**: Exposed `public_ipv4` and `public_ipv6` consistently on authenticated admin inventory (`/api/admin/nodes`) and live stream (`/api/admin/stream`) payloads regardless of whether the forwarder bridge is enabled—while strictly preserving zero public-IP exposure on all public endpoints (`/api/nodes`, `/api/nodes/live`, `/api/nodes/stream`). Upgraded the existing compact `IPv4` / `IPv6` status pills in the Admin Machines table into interactive hover/focus popovers (and one-click copy buttons) that display the node's public IP, probe status, and any distinct forwarding/NAT entry address under strict zero-inline-style CSP (`positionAdminElement`) with seamless SSE live updates.

## [1.4.3] - 2026-12-29

### Added
- **Unified Forwarding Business Alerts via Pulse Channels (`flux_alerts.py`, `flux_bridge.py`, `alerts.py`, `server.py`, `admin.*`)**: Migrated FluxLite's non-duplicate forwarding notifications—**Forwarding Route Down / Recovery (`flux_route`)**, **Route & `sing-box` Quota Warning / Exhausted (`flux_quota`)**, **`sing-box` Proxy Expiry (`flux_expiry`)**, and **Daily Forwarding Summary (`flux_daily`, configurable Beijing hour `00:00–23:00`)**—directly into Pulse Observatory's unified Telegram Bot & HMAC Webhook alerting engine, avoiding duplicate machine-offline alerts and eliminating separate bot configuration.
- **Multi-Hop Per-Rule Node Scoping & Low-Noise Loopback Polling**: Extended per-rule `全部 / 仅指定 / 免打扰` scoping (`rule_allows_nodes`) to `flux_route`, `flux_quota`, and `flux_expiry` (matching multi-hop forwarding routes across any linked Pulse machine); added a 15-second background forwarding alert evaluator with 30-second route-outage debouncing, silent startup priming, offline-node & syncing-route storm suppression, and long-lived internal SSO session reuse (12-hour TTL with automatic `401` refresh and shutdown revocation) to avoid audit-log spam.

## [1.4.2] - 2026-12-29

### Added
- **Per-Rule Node Scoping for Probe Alerts (`alerts.py`, `admin.html`, `admin.js`, `admin.css`)**: Each of the 5 per-machine probe alert rules (`node_offline`, `expiry`, `traffic`, `block`, `route`) now independently supports switching between **`全部` (All Nodes)**, **`仅指定` (Allowlist)**, and **`免打扰` (Mute/Exclude)** with per-rule node search, Select All, and Clear controls under strict zero-inline-style CSP; excluded `expiry` and `traffic` checks avoid consuming daily/cycle reminder state so newly included machines still alert promptly, while global security alerts remain unaffected.

### Removed
- **Retired Legacy FluxLite Telegram Alerts & Auto-Purge on Upgrade (`flux_bridge.py`, `server.py`, `flux_proxy.py`, `admin.*`, `docker-entrypoint.sh`, `install.sh`, `deploy/Caddyfile.split`)**: Removed the duplicate **Forwarding Alerts (`转发业务通知`)** panel, `/api/admin/flux/alerts*` endpoints, and `/telegram*` proxy routes so all Telegram / HMAC Webhook notifications flow exclusively through Pulse Observatory's unified probe alerting engine; added automatic `fluxlite.db` `telegram_integration` cleanup and bridge alert silencing on startup and upgrade to prevent stale forwarder bots from sending duplicate messages.

## [1.4.1] - 2026-12-27

### Changed
- **Compact Centered Terminal Report & Modern Purity Dashboard Card View (`live.js`, `live.css`)**: Tightened the IP quality **Report View** (`.ipqt-shell`) to a centered `820px` high-density terminal layout with fixed-width left-aligned key-value columns, slim `5px` score bars, and 3-column grids for streaming/AI unlocks and 13-source geolocation comparisons; redesigned the **Card View** with a 3-column hero purity card featuring a strict-CSP zero-inline-style SVG semicircular gauge, Dual-ISP & Native/Broadcast summary tiles, a consensus checks strip, a unified multi-database detection matrix table, and modern light/dark-themed unlock & mail/DNSBL cards.

### Fixed
- **Placeholder IP Type Sanitization (`agent.py` · Agent `v2.14.1`, `ipquality_source.py`, `live.js`)**: Filtered tier-error placeholder values such as `Premium required.` (returned by free-tier `IPQS` `connection_type`) across agent collection, server normalization, and frontend rendering so invalid plan messages never render as red type badges.

## [1.4.0] - 2026-12-27

### Added
- **13-Source Multi-Database IP Intelligence & Batch Key Importer (`agent.py` · Agent `v2.14.0`, `ipquality_source.py`, `admin.*`)**: Expanded IP quality intelligence beyond `AbuseIPDB`, `IP2Location`, and `ipapi.is` to support **10 optional API key slots** across `IPQS`, `ProxyCheck` (`vpn=3&risk=2`), `IPRegistry` (dual `connection` + `company` classification), `FraudLabs Pro`, `IPinfo Token`, and `MaxMind` (`Account ID` + `License Key`, defaulting strictly to the free **GeoLite2 Web Service** without billing charges, with an opt-in `minFraud` toggle that automatically falls back to GeoLite2 on `402/403`), plus a one-click **Batch Paste Key Importer** in **Quality Checks → IP Quality** and a **72-hour unchanged-IP cache guard** protecting tight-quota keys (`IPQS` / `FraudLabs Pro`) during periodic scans while forcing live refresh on manual triggers.
- **Dual-ISP Certification, 3-Tier Native/Broadcast Proof & 100-Point Consensus Purity Engine (`compute_ipq_assessment`)**: Cross-validates `Usage Type` and `Company Type` votes across `ipapi.is`, `IPRegistry`, `IPinfo`, and `IP2Location` to badge true **`双 ISP` (Dual-ISP)** residential networks; fuses `MaxMind registered_country`, finest-granularity `RIPEstat/RDAP` allocation country, and 13-provider geolocation consensus for accurate **`原生 IP` / `广播 IP`** attribution; computes a **0–100 Purity Score** using median risk scores and multi-source corroboration deductions (treating isolated single-provider hits as light notices so single-database false positives never misclassify clean nodes as high risk).
- **Expanded 7-Platform AI Matrix, Spotify & 6-Provider Mail / 16-DNSBL Diagnostics**: Upgraded `ChatGPT` to dual Web + Mobile API unlock detection (`解锁` / `仅网页` / `仅 App` / `被拦截`); added **`Sora`**, **`Grok`**, **`Perplexity`**, **`Copilot`**, and **`Spotify`** probes alongside EU cookie-wall bypass headers for `YouTube`, `Gemini`, `Google Play`, and `Google Search`, official JSON endpoints for `Bahamut` and `KKTV`, and regional streaming services (`U-NEXT`, `Now E`, `CATCHPLAY+`, `friDay`, `Crunchyroll`, `DAZN`); expanded outbound TCP `25` checks to 6 major mail providers (`Gmail`, `Outlook`, `Apple iCloud`, `Yahoo`, `ProtonMail`, `QQ`) and 16 named authoritative DNSBLs with backup DNS failover across both public views and multi-machine comparison.

### Fixed
- **Pure-IPv6 Node Intelligence Transport, `ipapi.is` String-Truthy Flags & Non-Blocking Executor Cleanup**: Switched external intelligence API transport in `_ipq_collect_intel` from hardcoded `AF_INET` to dual-stack `AF_UNSPEC` so pure-IPv6 nodes query all intelligence providers reliably; fixed `ipapi.is` string/object truthy flags (e.g., named VPN/datacenter strings) being dropped by strict `bool` checks and `ProxyCheck` `Business` networks being misflagged as datacenter servers; migrated all IP quality thread pools to non-blocking `_shutdown_pool_nowait` with a 300-second runner watchdog.

## [1.3.5] - 2026-12-23

### Fixed
- **Latency Chart Wheel Zoom & Crosshair Bounds Guard (`live-observations.js`, `live.css`)**: Maps pointer coordinates through `getScreenCTM().inverse()` to account for `max-height: 300px` wide-screen SVG letterboxing, restricting mouse-wheel anchor zooming and the `crosshair` cursor strictly to the chart plot area and its borders (`[l - 4, w - r + 4]`) so scrolling in the left/right outer margins smoothly scrolls the page instead of zooming the chart.

## [1.3.4] - 2026-12-21

### Fixed
- **Forwarding Route Drawer & Modal Drag-Selection Auto-Dismiss Guard (`flux_embed_hook.js`)**: Intercepts out-of-bounds `<dialog class="drawer">` backdrop clicks and cross-boundary text-selection drag `click` events in the `window` capture phase so creating or editing forwarding routes never auto-closes when dragging across input fields (such as **Landing Address**) or clicking outside the drawer (closing cleanly via `×`, `取消`, `Escape`, or form save), while also protecting `.modal-backdrop` and `.pulse-sb-modal-backdrop` dialogs from accidental drag-selection dismissal.

## [1.3.3] - 2026-12-21

### Added
- **Zero-Touch Online Agent Forwarding Activation (`ForwardEnrollRunner` · Agent `v2.13.0`)**: Clicking **Enable Forwarding (`＋ 开启转发`)** on an online probe-enrolled machine now automatically dispatches a one-time `/fl` enrollment task over the `pulse-agent` heartbeat channel—seamlessly triggering an in-place OTA upgrade first when the node runs an older agent (`< 2.13.0`), installing the passwordless SSH key and `Realm` binary in the background without shell-string concatenation, binding the machine automatically upon `/api/agent/forward-enroll` callback, and making it immediately available in **Web SSH Terminal**, **Forwarding Routes**, and **Proxy Nodes** with zero manual command pasting or SSH password entry.

### Improved
- **Unified Route Tracing Control (`选机器 + 全国 31 省 × 三网网格`) & `4 / 4` Baseline Machine Probes**: Removed `route` (`去回程路由追踪`) from Add/Edit Machine dialogs (retaining 4 purely machine-intrinsic probes: `ipquality`, `bgp`, `block`, `benchmark`); upgraded **Quality Checks → Return & Outbound Route Tracing** with machine selection pills and a full **31-province × 3-carrier** checkbox grid (defaulting to all 93 targets selected, seamlessly migrating existing route-enabled machines on upgrade, and unlocking full IPv4/IPv6 dual-stack tracing across any selected province), while removing the duplicate `2. 选择追踪范围` section from the **Targeted Run / Schedule (`选机 / 定时`)** modal.
- **Primary CTA Batch Selection Button on Proxy Nodes**: Upgraded the `批量选择` toggle button under **Proxy Nodes (`代理节点`)** to match the solid primary pill CTA (`btn primary` + multi-select icon) and right-edge alignment of `+ 创建节点`.

### Fixed
- **Automatic `/fl` Mount Path Self-Healing for Forwarding Enrollment URLs**: Automatically normalizes empty or root-only same-origin `PULSE_FLUX_PUBLIC_URL` values to `<admin_url>/fl` on startup, preventing `404` responses on `/enroll.sh` during bare-metal or dual-domain deployments and ensuring one-click unified machine enrollment installs both forwarding (Web SSH + Realm) and probe capabilities in a single run.

## [1.3.2] - 2026-12-21

### Improved
- **Unified Latency Task Governance & Strict Zero-Default Telemetry**: Removed per-machine latency and speedtest switches (`latency_cn`, `latency_intl`, `latency_custom`, `speedtest`) and per-machine CN range boxes from Add/Edit Machine dialogs (retaining 5 baseline machine probes: `route`, `ipquality`, `bgp`, `block`, `benchmark`); consolidated all latency probing under **Latency Tasks (`延迟任务`)** and single-thread speedtests under **Quality Checks (`质量检测`)**, defaulting to zero active probing and zero blank placeholders on the public dashboard until explicitly enabled.
- **Dual-Track CN 3-Carrier 5s Fast Probing & 60s Silent National Fallback**: Upgraded **Latency Tasks → CN 3-Carrier Latency (`全国三网延迟`)** with machine selection pills, a probe interval selector (`5s` / `10s` / `15s` / `30s` / `60s`), and 31-province × 3-carrier checkboxes—probing checked provinces at up to **5-second** real-time resolution for default public display while automatically running **60-second** background fallback across all remaining domestic provinces on selected machines so temporary visitor province switching never shows uncollected gaps.
- **Global International Latency Master Switch & Independent Return-Path Traceroute Fallback**: Added a one-click **International Node Latency (`国际节点延迟`)** master switch (`GET/POST /api/admin/latency/intl-config`, off by default) that dynamically shows or hides public international latency views/tabs, and decoupled `agent.py` return-path traceroute scheduling via `route_config.trace_targets` so return-route analysis continues operating even when zero latency tasks are active.

## [1.3.1] - 2026-12-20

### Improved
- **Symmetric Zero-Bias Latency Display (`自定义延迟任务` + `全国三网展示`)**: Decoupled background silent telemetry (which continues automatically collecting all 31 domestic provinces and 61 international targets for heatmaps, return-path traceroutes, and temporary visitor dropdowns) from public display selection; replaced the 154-row global target catalog table under **Latency Tasks** with a clean global **CN 3-Carrier Display (`全国三网展示`)** checkbox grid (`GET/POST /api/admin/latency/cn-display`) that defaults to unselected with zero hardcoded Sichuan / Beijing-Shanghai-Guangdong regional presets.
- **Unified Public Home, Overview Card (Max 6) & Latency Chart Sync**: Synchronized public dashboard home views, single-machine Overview latency cards (displaying up to the first 6 checked items or collapsing cleanly when nothing is checked), and single-machine Latency monitoring charts (displaying all checked items) while retaining province dropdown menus for temporary visitor exploration with one-click reset to admin defaults.
- **Neutral Opt-In Single-Thread Speedtest Configuration**: Removed hardcoded `Sichuan / Chongqing` and `Beijing-Shanghai-Guangdong` speedtest presets, default selections, and Sichuan-first ordering in `speed_catalog.py` and **Quality Checks → Single-Thread Speedtest**, defaulting to unselected (`targets: []`) and supporting zero-target clearing.

## [1.3.0] - 2026-12-20

### Added
- **Native IPv6, Dual-Stack & NAT Endpoint Support for `sing-box` Proxy Nodes (`flux_singbox.py`)**: Create and edit `sing-box` proxy nodes directly with **`IPv4` / `IPv6` / `双栈 (v4 + v6)`** address family selection (automatically resolving live machine public IPv6 from Pulse probe telemetry and defaulting pure-IPv6 machines to `IPv6`) plus optional custom public entry host and NAT external port mapping (blocking non-routable `fe80::/10` link-local and `fc00::/7` ULA addresses); seamlessly rewrites single-node share URIs, client outbound JSON, zero-dependency crisp SVG QR codes, and all 5 client subscription formats (`clash`, `base64`, `shadowrocket`, `loon`, `qx`, automatically expanding `dual` nodes into paired IPv4 + `[IPv6]` entries).
- **Batch Selection & Multi-Machine Parallel `sing-box` Node Management**: Added React-19 reconciliation-safe card/list checkboxes and a floating batch toolbar (`POST /fl/api/pulse-singbox/batch`) supporting one-click batch deletion, batch expiry extension/reduction or fixed/permanent expiry updates (auto-restarting expired services upon extension), batch quota top-up/reduction/override/usage-reset (auto-restarting quota-paused services upon top-up), and batch enable/disable with per-machine serialization and cross-machine bounded concurrency.
- **Compact Checkbox Grid & Atomic Batch Toggle for Global Latency Targets (`全球测速点`)**: Added a compact 31-province × 3-carrier and grouped international checkbox/pill panel as the default view under **Latency Tasks → Global Speed Targets** (with one-click province/group toggles, quick presets, a `点选面板 / 详细列表` switch, and `POST /api/admin/targets/batch-toggle` single-transaction persistence).

### Improved
- **Clearer Admin Workspace Naming**: Renamed the sidebar item and view title from `观测端点` to `质量检测`, simplified `IP 质量免费 API Key 与周期配置` to `IP 质量检测`, and renamed `观测端点目录` under Latency Tasks to `全球测速点`.

## [1.2.1] - 2026-12-20

### Fixed
- **Triple-Layer Embedded Workspace Lock & Top-Level `/fl` Redirect Guard**: Direct top-level browser navigation to `/fl`, `/fl/`, or `/fl/?tab=*` (`Sec-Fetch-Dest: document`) now automatically `302` redirects back to the unified **Pulse Observatory** Admin Console (`/#fl-*` on dedicated admin domains, `/admin#fl-*` on single-domain deployments) instead of exposing the standalone `fluxlite` shell, while normalizing embedded HTML `<title>` tags to `心率跳动 · 控制台` to keep browser autocomplete history clean.
- **Reverse-Proxy Query Self-Healing & CSS Shell Safeguard**: Synchronously restores stripped `?embed=1`, `brand`, `tab`, and `theme` parameters inside the same-origin admin `<iframe>` before the SPA bundle boots (preventing misconfigured third-party Nginx / panel proxies from falling back to standalone layout) and enforces a strict CSP-safe CSS guard hiding standalone sidebar, mascot, and topbar elements.

## [1.2.0] - 2026-12-20

### Added
- **Native Streamable HTTP & Zero-Dependency `stdio` MCP Server (`mcp_server.py` + `pulse_mcp_stdio.py`)**: Built-in pure Python standard-library Model Context Protocol server supporting multi-version protocol negotiation (`2025-06-18` / `2025-03-26` / `2024-11-05`), stateful and stateless `Mcp-Session-Id` operation, dual-domain physical isolation (`404` on public dashboard hosts), zero-Caddy-reload remote endpoint `/api/admin/mcp` (plus `/api/mcp` alias), and a one-click downloadable single-file `pulse_mcp_stdio.py` local bridge for **Antigravity, Claude Code, Codex, and Cursor**.
- **18 Full-Stack Observatory, Smart Selection & Forwarding Orchestration Tools**: Exposes read-only and read-write tools covering cluster health summaries, 9-dimension single-machine inspection, carrier/province/evening-peak latency analysis, return-path traceroutes, daily traffic ledger & billing-cycle calibration, multi-criteria smart VPS recommendation, instant diagnostic triggers, multi-hop `Realm` route creation/editing/toggling/instant deletion via `FluxRouteOrchestrator`, `sing-box` proxy node inspection/control, and 5-format client subscription management.
- **Controlled Non-Interactive Node SSH Execution & Command Guardrails (`mcp_ssh.py`)**: Optional `pulse_ssh_exec` tool reuses the built-in forwarding engine's `AES-256-GCM` encrypted node credentials over loopback WebSSH with clean ANSI/echo stripping, deterministic exit-code framing, concurrency semaphores, and sliding-window truncation safety; enforces command-position high-risk guardrails (blocking destructive power/format/credential-tampering commands while allowing `last reboot`, `cat /etc/passwd`, `journalctl`, `mtr`, `ss`, etc.) with full security audit logging.
- **Multi-Token MCP Access Panel in Personal Center (`个人中心 -> MCP 智能接入`)**: New zero-inline-style collapsible management panel supporting `pmcp_` high-entropy token issuance (storing only `SHA-256` hashes and masked prefixes with constant-time comparison and independent brute-force rate limiting), live per-token `只读监控` / `读写编排` and independent `允许节点 SSH` permission pills, call count / last-tool telemetry, instant disable/revocation, and ready-to-copy configurations for Antigravity, Claude Code, Codex, and Cursor across both remote HTTP and local `stdio` transports.

## [1.1.6] - 2026-12-19

### Improved
- **Save-to-Deploy Automatic Forwarding & Four-State Sync UX**: Creating (`POST /fl/api/routes`) or editing (`PUT /fl/api/routes/{id}`) an enabled forwarding route now automatically queues background SSH deployment through `FluxRouteOrchestrator`—closing the drawer immediately while coalescing rapid consecutive edits by generation, avoiding redundant SSH runs on display-name or quota-only edits, masking transient 10-second sampler false-negative states during initial rollout, refreshing embedded React route states within `< 0.3s` of completion, and adapting route action buttons across card, compact, and lane views (`同步中…` / quiet secondary `重下发` when healthy / highlighted `重新同步` on drift or error) with zero inline styles.
- **Sub-100ms Instant Forwarding Route Deletion & Per-Node FIFO Serialization**: Deleting a forwarding route (`DELETE /fl/api/routes/{id}`) now verifies session ownership, applies dual server/client tombstones across `/routes`, `/status`, `/traffic`, `/quotas`, `/online-ips`, and `/routes/order`, and returns in `< 0.1s` while tearing down remote `Realm` units and `FLUXLITE_ACCT` byte counters asynchronously; an all-or-nothing per-node-set and route-name FIFO reservation scheduler serializes same-machine socket/NAT scans, `iptables` updates, and node deletions to prevent port/name conflicts on immediate recreation and surface offline node leftovers non-blockingly in the console header.

## [1.1.5] - 2026-12-18

### Added
- **MB Precision Option for Billing-Cycle Traffic Calibration**: Added `MB` alongside `GB` and `TB` in both the **Edit Machine** (`校准本周期已用`) and **Add Machine / Enrollment Preset** (`本周期已用流量`) unit selectors so freshly reset cycles with sub-gigabyte usage (e.g., `381.11 MB`) can be entered directly without manual unit conversion.

## [1.1.4] - 2026-12-18

### Improved
- **Sub-100ms Instant Machine & Target Deletion**: Replaced synchronous multi-million-row `latency_samples` / rollup B-Tree erasures during `POST /api/admin/nodes/{id}/delete` and `POST /api/admin/targets/{id}/delete` with a durable `latency_purge_queue` and background micro-batch reaper (lock-free `rowid` / PK pre-reads + `< 4ms` micro-transactions + automatic resume on restart), eliminating 15–35s write-lock stalls on multi-gigabyte databases and avoiding empty `peer_node_id` full-table scans on `route_traces`.
- **Non-Blocking Forwarder Node Unlink on Delete**: Admin Console machine deletion now skips synchronous remote SSH teardown by default (`force_flux: true`, avoiding 3–10s SSH timeouts on offline or destroyed VPS instances while preserving all `< 3ms` active-route, jump-host, and subscription `409` safety guards), with an optional checkbox on online forwarding nodes when remote SSH component removal is desired.

## [1.1.3] - 2026-12-18

### Fixed
- **Forwarding Route Landing Flags & Probe-Only Node Recognition**: Forwarding route cards and lane lists now automatically match landing target IPs/IPv6s against all Pulse probe nodes (including probe-only machines that have not enabled forwarding, displaying both their region flag and `落地目标 · <机器名>`), and properly unpack linked forwarder node snapshots when resolving & caching country flags for external non-panel landing IPs.

## [1.1.1] - 2026-12-17

### Added
- **Manual Billing-Cycle Traffic Calibration**: Added a `GB` / `TB` current-cycle used traffic calibration input to both the **Edit Machine** dialog (`校准本周期已用`) and **Add Machine / Enrollment Preset** (`本周期已用流量`), allowing operators to align mid-cycle or reinstalled VPS traffic quotas directly with upstream provider panels without altering the permanent daily traffic ledger; cycle-scoped offsets automatically expire on the next billing reset date.

## [1.1.0] - 2026-12-17

### Added
- **All-in-One Default Docker Image & Installer**: Official `ghcr.io/kukumi1/pulse-observatory` multi-arch container (`amd64` / `arm64`) and `install.sh` now bundle and enable both the 1-second Pulse probe server and the built-in forwarding engine (`Realm` + `sing-box` + `Clients Subscriptions` + `Traffic Audit` + `Web SSH`) out of the box—no second container or extra flags required (`PULSE_ENABLE_FORWARDER=false` or `--without-forwarder` remains available for pure probe-only deployments).
- **Single-Port HTTP / SSE / WebSocket Transparent Proxy (`flux_proxy.py`)**: Native loopback reverse proxy inside `pulse-server` transparently serves `/fl/*`, `/sub/*`, `/telegram*`, chunked SSE (`/fl/api/events`), and detached full-duplex WebSockets (`/fl/api/nodes/{id}/console`, `/api/agent/ws`) over a single container/host port while strictly blocking external access to `/api/internal*` (`404`) and enforcing dual-domain isolation boundaries.
- **Zero-Touch Forwarder Account Bootstrap & Password Sync**: Fresh installations and upgrades from `v1.0.0` automatically initialize the empty forwarding database with the administrator's Pulse credentials on startup/login and keep Web SSH terminal unlock passwords synchronized when changed in the Pulse account center.
- **Comprehensive Full-Feature Documentation & Quick Navigation**: Expanded `README.md` quick navigation and the VitePress documentation site with in-depth guides covering all 4 public views, 9-tab node diagnostics, single-machine unified base, NAT port pools, IPv6 single-stack/mapped entries, `sing-box` 8-protocol isolation & external adoption, 5-format subscriptions, 3-second memory-only traffic audit, and Telegram Bot / Mini App management.

### Fixed
- Fixed single-domain Caddy and single-port proxy routing rules so `/api/agent/ws` and `/api/agent/binary` never collide with Pulse probe endpoints (`/api/agent/enroll`, `/api/agent/heartbeat`) and `/enroll.sh` remains orthogonal to `/fl/enroll.sh`.
- Upgraded `install.sh` pre-upgrade SQLite backup to `VACUUM INTO` for lock-free snapshots under high-frequency heartbeats.

## [1.0.0] - 2026-12-17

### Added
- **1-Second Real-Time Observatory**: High-frequency SSE live stream (`/api/nodes/stream`, `/api/admin/stream`) with sub-second CPU, memory, disk, and bandwidth telemetry, 3D interactive globe, Komari-style multi-density monitor view (4 density modes), multi-node side-by-side latency comparison, and cross-region mesh calculator.
- **Multi-Carrier Dual-Stack Latency & 5s Custom Pulses**: Province-level China Telecom / Unicom / Mobile IPv4 & IPv6 latency tracking, 5-second custom TCP/ICMP latency tasks with per-node overview card pinning, automatic IPv4/IPv6 grouping, and smart hiding of IPv4-only nodes in IPv6 views.
- **Deep Network Diagnostics**: Return-path traceroute tracking with route-change alerts (CN2 GIA / 9929 / CMIN2 / 163 / 4837), multi-carrier speed tests, RIPEstat BGP & RPKI inspection, IP quality scoring, and TCP/ICMP block detection.
- **Permanent Daily Traffic Ledger & Quota Circuit Breaker**: Persistent daily RX/TX ledger with configurable billing cycles, unidirectional/bidirectional accounting, threshold alerts, and automatic suspension of bandwidth-heavy speed tests upon quota exhaustion.
- **Dynamic Site Branding & Hero Plaque**: Runtime-configurable site title and hero illustration plaque slogans directly from the Admin Console (`Personal Center -> Site Branding`) without modifying source code.
- **Privacy-First Architecture & Dual-Domain Isolation**: Zero public exposure of raw server IPs, hostnames, custom probe endpoints, or machine expiration dates; first-class physical domain isolation between public dashboard and admin console; strict zero-inline Content Security Policy (CSP).
- **Lock-Free Online Backups & Open-Source Packaging**: MVCC `VACUUM INTO` online SQLite backups (paired dual-database rotation when the forwarding companion engine is enabled), one-line Linux installer (`install.sh`), non-root multi-arch Docker image (`amd64` / `arm64`), and full unit + headless browser E2E test suites.
