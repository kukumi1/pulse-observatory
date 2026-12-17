# 内置转发全能模式（可选）

## 架构原理

心率跳动默认作为**纯粹的探针观测平台**运行：未配置转发桥接密钥时，管理后台左侧边栏不会显示任何转发菜单，系统仅运行单个 Python 进程。

当你希望在同一套后台内同时管理 **探针监控 + Realm 多跳端口转发 + sing-box 代理节点 + 客户端订阅 + 流量审计 + Web SSH 终端** 时，可一键启用内置转发子内核（由同作者 Apache-2.0 开源项目 [FluxLite](https://github.com/kukumi1/fluxlite) 提供引擎）：

- **进程隔离与最小权限**：`pulse-server` 与 `pulse-forwarder` 同属 `pulse` 系统用户伴生运行，通过 `127.0.0.1` 本机回环与 `HMAC-SHA256`（`±30s` 防重放签名）通信，公网网关硬拦截所有 `/api/internal/*` 路径。
- **单点登录（SSO）与同色无界工作区**：管理员只需登录一次心率后台，即可毫秒级切换 `转发链路`、`代理节点`、`客户端订阅`、`流量审计` 与 `SSH 终端`（Web 终端仍保留独立密码/TOTP 二次解锁保护），浅色与深色主题实时联动。
- **双库统一热备**：心率后台「数据备份与配置导出」会自动同时对探针主库与内置转发库执行无锁 `VACUUM INTO` 快照并独立轮转。

## 开启方式

### 宿主机一键开启

在安装或升级命令后附加 `--with-forwarder` 即可自动完成双引擎下载校验、主密钥生成、HMAC 桥接配置与 Caddy 路由挂载：

```bash
curl -fsSL https://raw.githubusercontent.com/kukumi1/pulse-observatory/main/install.sh | sudo sh -s --   --domain pulse.example.com   --admin-domain pulse-admin.example.com   --with-forwarder
```

### Docker Compose 开启

使用仓库 `docker-compose.yml` 中的 `forwarder` profile 启动：

```bash
PULSE_PUBLIC_URL=https://pulse.example.com PULSE_FLUX_BRIDGE_SECRET=$(openssl rand -hex 32) docker compose --profile forwarder up -d
```

## 单一机器底座

启用转发全能模式后，无需在两处重复添加机器：

1. **添加一次 = 探针 + 转发双能力**：在「工作空间 → 机器 → ＋ 新增机器」弹窗中默认直接生成一条全能单行命令（同时支持 NAT 端口池预设与 SSH 密码/私钥免登直连部署），跑一次即自动完成 `pulse-agent` 探针注册、SSH 免密授权、Realm 内核与转发审计 Agent 部署，并确定性 `1:1` 绑定。
2. **统一维护与告警整合**：在机器「编辑」弹窗中可直接调整转发端口池、SSH 端口与跳板机；转发业务通知（支持一键复用探针已配好的 Telegram 机器人）与转发审计日志均作为可折叠卡片统一收纳于「系统与账号 → 告警与备份」。
