# MacroPulse 4.4

[打开正式站](https://macropulse-production-ccc51b9c.up.railway.app/) · [查看部署和核验说明](../publish/RELEASE-4.4.md)

本目录整合 4.1 至 4.4 的改动。构建时按 [共享输入清单](inputs.json) 组合本目录与主库源码。公网使用 [生产快照清单](production.json)，本地启动器和 [release.json](release.json) 仅适用于已有本机预览构建的开发环境。

## 代码和行为

- [Vite 配置](web/vite.workspace.mjs) 使用 [Preact](https://github.com/preactjs/preact) 11.3.0 兼容层，保留 React 接口与类型。构建保留第三方许可，按需载入专题、搜索解析、判断与研究模块。首个 HTML 同时携带单份样式表。整页重新导航会重传样式，站内切页沿用已加载文档。
- [文本插件](web/packedText.mjs) 只处理可逆的静态文本字面量，构建时逐条解码比对。原始中英文字典、指标名、输入数据、模板和公式仍可直接审阅。
- [启动读取](web/src/initialOverview.js) 只在本机有批次标识且比较条件完整时提前并行发出比较请求。[交接逻辑](web/src/shared/request.ts) 只接受匹配的路径和批次。超时、刷新或变更选择会取消旧请求。
- [就业专题](web/src/home/jobsWindow.ts) 对本机冻结的完整相邻年使用同批次的四项原值。已见时间按实际显示记录，返回位置在服务器确认后更新。缺值、失败和批次更改走正常错误或重读流程。研究接口和导出保持单次研究格式。
- [导航](web/src/app/usePanelHistory.ts)、[年表](web/src/research/EconomyStudy.tsx)、[判断记录](web/src/workspace/journalStorage.ts) 和 [比较表单](web/src/app/CrossPlan.tsx) 各自维护对应职责。搜索仍可在问句解析器加载前输入。
