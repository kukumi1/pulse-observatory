import { defineConfig } from "vitepress";

export default defineConfig({
  lang: "zh-CN",
  title: "心率跳动 · Pulse Observatory",
  description: "零外部依赖、1 秒级实时脉冲 VPS 网络观测与可选转发一体化平台",
  base: "/pulse-observatory/",
  cleanUrls: true,
  lastUpdated: true,
  themeConfig: {
    nav: [
      { text: "首页", link: "/" },
      { text: "架构说明", link: "/ARCHITECTURE" },
      { text: "部署与运维", link: "/OPERATIONS" },
      { text: "观测与配额", link: "/OBSERVATIONS" },
      { text: "转发联动", link: "/FORWARDER" },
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
        text: "部署与日常运维",
        items: [
          { text: "部署与运维手册", link: "/OPERATIONS" },
        ],
      },
      {
        text: "观测指标与转发联动",
        items: [
          { text: "网络观测与流量配额", link: "/OBSERVATIONS" },
          { text: "内置转发全能模式", link: "/FORWARDER" },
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
