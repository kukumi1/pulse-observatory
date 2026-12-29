---
layout: home

hero:
  name: 心率跳动
  text: VPS 实时监控、网络观测与转发面板
  tagline: 一条命令自托管部署，机器添加一次即可同时打通 1 秒级实时探针、三网延迟与路由追踪、Realm 多跳转发、sing-box 节点订阅、Web SSH 终端与 AI 运维。
  actions:
    - theme: brand
      text: 开始安装
      link: /OPERATIONS
    - theme: alt
      text: 监控与延迟配置
      link: /OBSERVATIONS
    - theme: alt
      text: 多跳转发与节点
      link: /FORWARDER
    - theme: alt
      text: GitHub
      link: https://github.com/kukumi1/pulse-observatory

features:
  - title: 实时监控与 9 维详情
    details: 1 秒级刷新资源与带宽；提供 3D 地球卡片、Komari 矩阵、多机对比与单机 9 维详情页。
    link: /OBSERVATIONS#四大公开视图与三种脉冲
  - title: 延迟任务与去回程路由
    details: 默认零检测；支持 5 秒自定义探测、全国三网重点省 5 秒高频 + 60 秒全国静默兜底，以及 31 省三网去回程路由。
    link: /OBSERVATIONS#延迟任务统一管控
  - title: 单一机器底座 + 多跳转发
    details: 机器录入一次即可同时启用探针与转发；支持 NAT 端口池避让、IPv6 单栈入口、末跳抓包验证与漂移自愈。
    link: /FORWARDER#链路生命周期与端口池分配
  - title: sing-box 节点与 5 格式订阅
    details: 8 种协议每节点独立用户隔离，原生支持 IPv4 / IPv6 / 双栈与批量运维，一键生成 Mihomo、v2rayN、小火箭等订阅。
    link: /SINGBOX#独立用户隔离与支持协议
  - title: AI 运维 (原生 MCP)
    details: 内置远程 HTTP 与本地 stdio MCP Server，让 Claude、Codex、Cursor、Antigravity 智能选机、建转发与受控 SSH 排障。
    link: /OPERATIONS#mcp-智能接入
  - title: 流量熔断、分机告警与双库热备
    details: 支持三种流量计费口径、周期用量校准与超额停测速；探针 Telegram / Webhook 告警支持按规则指定机器，并内置双库无锁自动备份。
    link: /ALERTS#探针被动告警与-hmac-webhook
---
