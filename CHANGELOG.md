# Changelog

All notable changes to **Pulse Observatory (心率跳动)** are documented in this file.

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
