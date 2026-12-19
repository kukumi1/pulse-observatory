---
layout: home

hero:
  name: 心率跳动
  text: 1 秒级实时脉冲 VPS 观测与转发一体化平台
  tagline: 单一机器底座一次接入，集探针实时大屏、分省三网双栈延迟、回程路由追踪、流量账本熔断、Realm 多跳转发、sing-box 节点订阅、流量审计、Web SSH 终端与原生 MCP 智能运维于一体
  actions:
    - theme: brand
      text: 快速部署与运维
      link: /OPERATIONS
    - theme: alt
      text: 探针与网络观测
      link: /OBSERVATIONS
    - theme: alt
      text: 转发链路与 Web 终端
      link: /FORWARDER
    - theme: alt
      text: sing-box 与订阅
      link: /SINGBOX
    - theme: alt
      text: GitHub
      link: https://github.com/kukumi1/pulse-observatory

features:
  - title: 1 秒级 SSE 实时大屏与 9 维详情
    details: 涵盖探针卡片（3D 地球仪 + 动态插画展牌）、Komari 4 档密度监控矩阵、多机对比与组网计算器；单机详情覆盖概览、规格、延迟、测速、国际、路由、BGP、IP 质量与性能。
    link: /OBSERVATIONS#四大公开视图与三种脉冲
  - title: 分省三网双栈与 5 秒自定义脉冲
    details: 支持全国分省电信/联通/移动 IPv4 & IPv6 双栈独立切换与纯 v4 机器自动过滤；支持最快 5 秒一次自定义延迟任务并固定为单机概览默认卡片。
    link: /OBSERVATIONS#分省三网与-5s-自定义延迟
  - title: 单一机器底座 + Realm 多跳转发
    details: 后台添加一次机器同时具备探针与转发能力；三源端口池避让 NAT DNAT 占用，支持任意跳数串联、IPv6 单栈入口、末跳 tcpdump 抓包验证与 5m 漂移自愈。
    link: /FORWARDER#链路生命周期与端口池分配
  - title: sing-box 8 协议独立节点与 5 格式订阅
    details: 每个节点独立系统用户隔离运行，支持 30 天循环额度、tc 限速与外部配置无损扫描接管；一键打包 Mihomo、v2rayN、Shadowrocket、Loon、QX 订阅。
    link: /SINGBOX#独立用户隔离与支持协议
  - title: 原生 MCP Server 与受控节点 SSH
    details: 内置 Streamable HTTP 与零依赖 stdio 桥接，支持 Antigravity、Claude Code、Codex、Cursor 直连智能选机、转发编排与带高危护栏的节点 SSH 诊断。
    link: /OPERATIONS#mcp-智能接入ai-客户端运维
  - title: 永久流量账本熔断、TG 管理与双库热备
    details: 支持双向/仅出站流量计费并在超额时自动暂停高耗流测速；内置 3 秒内存流量审计、Telegram 管理 Bot / Mini App 与 SQLite VACUUM INTO 双库无锁热备。
    link: /ALERTS#探针被动告警与-hmac-webhook
---
