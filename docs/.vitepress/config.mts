import { defineConfig } from "vitepress";

export default defineConfig({
  lang: "zh-CN",
  title: "心率跳动 · Pulse Observatory",
  description: "1 秒级实时脉冲 VPS 网络观测、多跳端口转发与节点订阅一体化平台",
  base: "/pulse-observatory/",
  cleanUrls: true,
  lastUpdated: true,
  themeConfig: {
    nav: [
      { text: "首页", link: "/" },
      { text: "架构说明", link: "/ARCHITECTURE" },
      { text: "部署与运维", link: "/OPERATIONS" },
      { text: "探针与观测", link: "/OBSERVATIONS" },
      { text: "转发与节点", link: "/FORWARDER" },
      { text: "下载发布", link: "https://github.com/kukumi1/pulse-observatory/releases" },
    ],
    sidebar: [
      {
        text: "架构与规划",
        items: [
          { text: "架构说明", link: "/ARCHITECTURE" },
          { text: "路线图与限制", link: "/ROADMAP" },
        ],
      },
      {
        text: "部署、机器与日常运维",
        items: [
          { text: "部署与运维手册", link: "/OPERATIONS" },
        ],
      },
      {
        text: "探针大屏与网络观测",
        items: [
          { text: "探针视图与网络观测", link: "/OBSERVATIONS" },
        ],
      },
      {
        text: "转发、节点、订阅与告警",
        items: [
          { text: "Realm 多跳转发与 Web 终端", link: "/FORWARDER" },
          { text: "sing-box 节点与客户端订阅", link: "/SINGBOX" },
          { text: "告警中心与 Telegram 管理", link: "/ALERTS" },
        ],
      },
    ],
    socialLinks: [
      { icon: "github", link: "https://github.com/kukumi1/pulse-observatory" },
    ],
    search: { provider: "local" },
    outline: { level: [2, 3], label: "本页目录" },
    docFooter: { prev: "上一页", next: "下一页" },
    lastUpdated: { text: "最后更新" },
    returnToTopLabel: "回到顶部",
    sidebarMenuLabel: "菜单",
    darkModeSwitchLabel: "外观",
  },
});
