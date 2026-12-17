# U16.5 · One Click Research Cases — READY FOR REVIEW

## 改在哪里
Overview 新增四张可访问研究问题卡片，一次点击即内联打开已配置结果，复用既有纯引擎（pairing/regression/indexing/annual_comparison/vintage_archive），不新增数据逻辑。新增纯模块 `features/research_cases.py`（注册表+描述符+四构建器，导入无 streamlit/plotly/DB）；每个结果带样本期/国家/变量/滞后/来源/样本量、一条描述性发现+局限+证据链接；控件可编辑+重置，返回不串页；测试用第五案例仅经 register 注册即出现。版本 0.1.3→0.1.4 + requirements 缓存破除（云轮子守卫，独立构建 wheel 已验证）。

## 如何验收
逐一点开四个研究问题，修改一次参数，返回后确认样本没有串页。菲利普斯美国年度失业X/CPI通胀Y滞后0散点+拟合斜率（不预设负号）；美中GDP世行 NY.GDP.MKTP.KN 恒定LCU共同基期=100仅比例变化；利率+通胀完整日历年均值+标注一年滞后（允许滞后0、解释内生性、拒绝不兼容配对）；GDPC1一个修订季度首次发布vs修订可选截止日绝不前瞻。

## 测试与成本
完整 pytest 2516 通过（208.54s，最终树一次）；B 独立经济夹具 54 全过（不同方法 tol 1e-9，未降低断言）；ruff check+format 5 文件清洁；CLI ok/database 本地+staging。按测试优化指令做定向浏览器冒烟：staging 3 会话（u165+u163+哨兵）PASS、本地 u165 PASS，桌面+移动 390×844 无溢出，零截图零付费、/observations 全缓存无重复。完整 22/23 会话回归推迟至 U20。

## Git 与恢复
UNIT=U16.5 TITLE="One Click Research Cases"；前一好 SHA b284ef8（U16.4-fix01）；标签 macropulse/r20261215a/U16.5；恢复目标 2be1493（U16.3）。两远程引用待推送验证，22 旧标签未移动，origin/main 0d2fbbe 不变；回执在测试提交之外。（远程状态：pending）

## 限制与下一步
两处浏览器门 bug 已修复且未弱化断言：st.dataframe(key=) 在 Streamlit 1.68 不产生 .st-key- 类→用 st.container(key=) 包裹验证三点区；原生 date_input 仅真实点击失焦才提交→改为点击中性标题失焦+事件驱动等待（失败运行保留 fail01/02/03）。AI Briefing 审计：生成在 API 进程，运行中 API 缺 LLM_* 环境变量（.env.local 已有），启用真实简报需在 API 进程环境注入 LLM_BASE_URL/MODEL/API_KEY（未做付费调用/未改凭据，Token Plan 独立）。下一步 U16.6 Country Profiles。

---
验收通过，执行下一编号
退回当前编号，修改……
