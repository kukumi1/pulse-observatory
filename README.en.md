<div align="center">

# ❤️ Pulse Observatory

Self-hosted VPS real-time monitoring, network quality observability, multi-hop port forwarding, and node subscription panel.<br>
Deploy with a single command. Enroll each machine once to unlock 1-second telemetry, Realm relays, sing-box nodes, Web SSH, and AI operations.

[![Release](https://img.shields.io/github/v/release/kukumi1/pulse-observatory?style=flat-square&color=111827)](https://github.com/kukumi1/pulse-observatory/releases)
[![CI](https://img.shields.io/github/actions/workflow/status/kukumi1/pulse-observatory/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/kukumi1/pulse-observatory/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/kukumi1/pulse-observatory?style=flat-square&color=2563eb)](LICENSE)
[![Engine](https://img.shields.io/badge/Engine-Python%20Stdlib%20%2B%20Go-3776ab?style=flat-square&logo=python&logoColor=white)](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE)
[![Docker](https://img.shields.io/badge/GHCR-amd64%20%7C%20arm64-0f7a5a?style=flat-square&logo=docker&logoColor=white)](https://github.com/kukumi1/pulse-observatory/pkgs/container/pulse-observatory)

[简体中文](README.md) · **English**

[Documentation](https://kukumi1.github.io/pulse-observatory/) · [Quick Install](#-quick-install) · [Features](#-features) · [Screenshots](#-screenshots) · [AI Ops (MCP)](#-ai-ops-mcp) · [Docs](#-documentation) · [Releases](https://github.com/kukumi1/pulse-observatory/releases)

</div>

![Pulse Observatory · 3D Globe & Real-Time Dashboard](docs/public/screenshots/home-overview.webp)

## 🚀 Quick Install

Ships out of the box as an **all-in-one observability + forwarding & proxy panel** for Linux (`x86_64` / `arm64`), available via a single-line host installer or a single rootless Docker container.

### Option 1: One-Line Linux Installer

```bash
# 1. Bind to local 127.0.0.1:18080 (ideal behind existing Nginx / 1Panel / Caddy / Cloudflare Tunnel)
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh

# 2. Single-domain automatic HTTPS (configures Caddy; public dashboard at /, admin console at /admin)
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com

# 3. Recommended for production: dual-domain physical isolation (public host returns 404 on admin paths)
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s -- \
  --domain pulse.example.com \
  --admin-domain pulse-admin.example.com
```

After installation, the terminal prints the initial `admin` username and a **16-character random password**. Sign in to enroll machines—see the [Deployment & Operations Guide](https://kukumi1.github.io/pulse-observatory/OPERATIONS) for details. Re-run the exact same command anytime for an automatic hot-backed seamless upgrade, or append `--without-forwarder` for a pure probe-only setup.

### Option 2: Docker / Docker Compose

The official multi-arch image `ghcr.io/kukumi1/pulse-observatory:latest` bundles all components in a single container without requiring `--privileged` or `NET_ADMIN`:

```bash
docker run -d --name pulse-observatory --restart unless-stopped \
  -p 127.0.0.1:18080:8080 \
  -e PULSE_PUBLIC_URL=https://pulse.example.com \
  -v "$(pwd)/pulse-data:/data" \
  ghcr.io/kukumi1/pulse-observatory:latest

# View the auto-generated initial admin credentials
docker logs pulse-observatory | grep -A 6 'admin'
```

Or launch and upgrade with [`docker-compose.yml`](docker-compose.yml):

```bash
curl -fsSLO https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/docker-compose.yml
PULSE_PUBLIC_URL=https://pulse.example.com docker compose up -d

# Upgrade an existing deployment
docker compose pull && docker compose up -d
```

> **Master Key Backup**: First startup generates `pulse-data/forwarder/master.key` (`/etc/pulse-observatory/forwarder-master.key` on bare-metal installs) to encrypt node SSH credentials and proxy secrets with `AES-256-GCM`. Always keep an offline backup copy.

<details>
<summary>Environment Variables, Reverse Proxy, Password Reset & Running from Source</summary>

<br>

| Variable | Default | Description |
| --- | --- | --- |
| `PULSE_PUBLIC_URL` | `http://127.0.0.1:18080` | External HTTPS URL of the public dashboard (used in agent enrollment commands) |
| `PULSE_ADMIN_URL` | Empty (same-origin `/admin`) | Dedicated admin HTTPS URL (enables strict dual-domain isolation when set) |
| `PULSE_ENABLE_FORWARDER` | `true` | Enables the built-in forwarding & node engine; set to `false` for probe-only mode |
| `PULSE_HOST_BIND` | `127.0.0.1:18080` | Host bind address and port mapped in `docker-compose.yml` |
| `PULSE_DB` | `/data/pulse.sqlite3` | Primary probe SQLite path (forwarder DB defaults to `/data/forwarder/fluxlite.db`) |

- **Reverse Proxy Notes**: Proxy only the single port `127.0.0.1:18080`, pass WebSocket upgrade headers (`Upgrade` / `Connection`), and set `proxy_buffering off;` on `/api/nodes/stream`, `/api/admin/stream`, and `/fl/api/events` for smooth 1-second streaming.
- **Reset Admin Password**: Run `sudo sh install.sh --reset-password` on host installs, or `docker exec -it pulse-observatory reset-password` on Docker.
- **Run from Source** (requires Python `3.11+` stdlib and Node.js `22+`):
  ```bash
  node pulse-server/frontend-live/build-release.cjs
  PULSE_SERVE_PUBLIC_DIR=pulse-server/frontend-live/public python3 pulse-server/server.py
  ```

</details>

## ✨ Features

| Feature | Description |
| --- | --- |
| **1s Real-Time Dashboard** | Live SSE updates for CPU, RAM, disk, and bandwidth across 3D Globe cards, Komari matrix, multi-node compare, and mesh calculator |
| **9-Tab Node Diagnostics** | Per-node overview, hardware specs, latency charts, speedtests, international latency, MTR routes, BGP / RPKI, IP quality, and benchmarks |
| **Carrier & Custom Latency** | Zero active probing by default; supports 5s custom TCP/ICMP probes plus 5s priority-province CN 3-carrier monitoring with 60s national fallback |
| **Global Latency & Speedtest** | One-click master toggle for 61 built-in AWS / CDN / Telegram dual-stack anchors; opt-in scheduled or targeted single-thread speedtests |
| **Dual-Stack Route Tracing** | 31-province × 3-carrier outbound & return traceroutes with automatic tier badges (`CN2 GIA`, `9929`, `CMIN2`) and route-degradation alerts |
| **Traffic Ledger & Circuit Breaker** | Permanent daily traffic ledger supporting bidirectional, outbound-only, or max billing rules, mid-cycle usage calibration, and auto speedtest cutoff |
| **Unified Machine Base** | Enroll a VPS once for probes, relays, and Web SSH; existing probe-only online machines can activate forwarding automatically in one click |
| **Multi-Hop Realm Forwarding** | Arbitrary-hop TCP / UDP chains, 3-source NAT port-pool collision avoidance, IPv6 single-stack/mapped entries, last-hop `tcpdump` verification, and 5m drift healing |
| **Isolated sing-box Nodes** | 8 protocols (`SS2022`, `VLESS Reality`, `AnyTLS`, `Hysteria2`, `TUIC`, `Trojan`, `VMess`) isolated per Linux user, native IPv4 / IPv6 / dual-stack, and batch operations |
| **Subscriptions & Live Audit** | 5 subscription formats (Clash / Mihomo, v2rayN, Shadowrocket, Loon, QX); memory-only 3s connection audit with offline `ip2region` geolocation |
| **Web SSH & Telegram Ops** | Browser terminal with secondary password/TOTP lock, ProxyJump, and saved snippets; Telegram alerts, interactive Bot menu, and Mini App |
| **AI Operations (Native MCP)** | Built-in remote Streamable HTTP and zero-dependency `stdio` MCP server for Claude Code, Codex, Cursor, and Antigravity with guarded node SSH |

The probe server and node agent run purely on the Python 3.11+ standard library (zero third-party `pip` packages), paired with a static Go forwarding engine and static `musl` builds of Realm. Relay and proxy services run as independent native system daemons on managed nodes—restarting or upgrading the panel never interrupts active traffic, and public dashboard endpoints never serialize real server IPs or renewal dates.

## 🖼️ Screenshots

| Komari Matrix (Dark Theme · Live Carrier Pulses) | 9-Tab Node Detail (China Latency Heatmap & 24h Curve) |
| :---: | :---: |
| ![Komari Matrix](docs/public/screenshots/komari-matrix.webp) | ![Provincial Latency Heatmap](docs/public/screenshots/node-latency-map.webp) |
| **Dual-Stack Route Tracing (CN2 GIA / 9929 / CMIN2)** | **Unified Admin Console (Probe + Relay + Nodes + SSH)** |
| ![Route Tracing](docs/public/screenshots/node-route-trace.webp) | ![Unified Admin Console](docs/public/screenshots/admin-console.webp) |

## 🤖 AI Ops (MCP)

Issue a `pmcp_` token under **Personal Center → MCP Smart Access** to connect **Antigravity, Claude Code, Codex, or Cursor** directly to live telemetry, route orchestration, and node diagnostics:

```bash
claude mcp add --transport http pulse-observatory "https://admin.example.com/api/admin/mcp" \
  --header "Authorization: Bearer pmcp_your_secret_token_here"
```

Ready-to-copy configurations for all four AI clients and a zero-dependency single-file `pulse_mcp_stdio.py` local bridge are available right in the console. Each token supports live toggling between **Read-Only Monitoring** and **Read-Write Orchestration**, plus an independent **Allow Node SSH** switch protected by command-position high-risk guardrails and full security audit logging.

## 📚 Documentation

Visit the **[Pulse Observatory Documentation Site](https://kukumi1.github.io/pulse-observatory/)** for full setup and operational guides:

| Guide | Topics Covered |
| --- | --- |
| **[Deployment & Operations](https://kukumi1.github.io/pulse-observatory/OPERATIONS)** | Bare-metal & Docker setup, Nginx / 1Panel reverse proxy, machine enrollment, NAT port pools, MCP setup, hot backups, and upgrades |
| **[Views & Network Observability](https://kukumi1.github.io/pulse-observatory/OBSERVATIONS)** | Public dashboard views, 9-tab node details, unified latency governance, route tracing, traffic ledger calibration, and quota cutoff |
| **[Realm Forwarding & Web SSH](https://kukumi1.github.io/pulse-observatory/FORWARDER)** | Multi-hop relay orchestration, 3-source NAT port allocation, last-hop packet verification, memory-only traffic audit, and Web SSH |
| **[sing-box Nodes & Subscriptions](https://kukumi1.github.io/pulse-observatory/SINGBOX)** | Per-user isolated 8-protocol nodes, IPv6 / dual-stack & NAT endpoints, batch management, non-destructive external adoption, and 5-format subscriptions |
| **[Alerts & Telegram Management](https://kukumi1.github.io/pulse-observatory/ALERTS)** | 6 probe alert types, signed HMAC webhooks, one-click forwarder notification sync, Telegram interactive Bot, and Mini App |
| **[Architecture](https://kukumi1.github.io/pulse-observatory/ARCHITECTURE)** | Dual-engine topology, single-port transparent proxy, dual-domain isolation, key engineering decisions, and dual SQLite schema |
| **[Roadmap & Limitations](https://kukumi1.github.io/pulse-observatory/ROADMAP)** | Design trade-offs, operational boundaries, and upcoming milestones |

## 📄 License & Credits

- The built-in forwarding engine originates from the author's open-source project [FluxLite](https://github.com/kukumi1/fluxlite) (Apache-2.0); map and flag assets are sourced from [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/), [DataV GeoAtlas](https://datav.aliyun.com/portal/school/atlas/area_selector), and [Flagcdn](https://flagcdn.com/); dashboard layout inspirations include [PickMyVPS](https://www.pickmyvps.com/) and [Komari](https://github.com/komari-monitor/komari) (no third-party code imported).
- Licensed under the [Apache-2.0](LICENSE) License. Intended strictly for personal learning, server performance observability, and lawful network administration.
