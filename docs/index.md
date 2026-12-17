---
layout: home

hero:
  name: 心率跳动
  text: 1 秒级实时脉冲 VPS 网络观测平台
  tagline: Python 标准库 + SQLite WAL 零依赖驱动，集探针大屏、分省三网双栈延迟、回程路由追踪、流量配额熔断与可选多跳转发于一体
  actions:
    - theme: brand
      text: 快速部署与运维
      link: /OPERATIONS
    - theme: alt
      text: 架构说明
      link: /ARCHITECTURE
    - theme: alt
      text: 网络观测与配额
      link: /OBSERVATIONS
    - theme: alt
      text: GitHub
      link: https://github.com/kukumi1/pulse-observatory

features:
  - title: 1 秒级 SSE 实时脉冲大屏
    details: 涵盖探针卡片（3D 交互地球仪 + 9 维详情）、Komari 四档密度监控矩阵、多机同屏对比与跨区组网计算器，支持深浅双色无缝切换。
    link: /ARCHITECTURE#实时推送与分层聚合
  - title: 分省三网双栈与 5 秒自定义脉冲
    details: 支持全国分省三网（电信/联通/移动）IPv4 & IPv6 双栈独立切换，支持最快 5 秒一次的自定义 TCP/ICMP 延迟任务并设为单机概览默认展示。
    link: /OBSERVATIONS#延迟与自定义脉冲
  - title: 回程路由、BGP、测速与封锁检测
    details: 自动识别 CN2 GIA / 9929 / CMIN2 / 163 / 4837 等线路并在劣化时推送告警；聚合 RIPEstat BGP、IP 质量评级与端口封锁状态。
    link: /OBSERVATIONS#回程路由与-bgp
  - title: 永久流量账本与超额自动熔断
    details: 持久统计日度与计费周期流量（支持单向出站或双向统计），超阈值即时告警并自动熔断高耗流测速任务。
    link: /OBSERVATIONS#流量账本与配额熔断
  - title: 前后台物理域名隔离与零 IP 暴露
    details: 公开端严格白名单输出，隐藏所有机器真实公网 IP 与到期时间；支持公开站与管理站双域名隔离，Agent 仅单向出站零监听端口。
    link: /ARCHITECTURE#安全与隐私边界
  - title: 可选一键启用内置转发全能模式
    details: 默认纯粹探针零冗余；加 --with-forwarder 即可联动内置转发内核，统一管理端口池、Realm 多跳转发、sing-box 节点、订阅与 Web SSH。
    link: /FORWARDER
---
