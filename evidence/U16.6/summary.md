# U16.6 · Country Profiles — READY FOR REVIEW

## 改在哪里
新增纯函数边界 `features/country_profile.py`（Agent A，1137 行，导入零 Streamlit/Plotly/DB），按产出·物价·劳动·货币·结构五区组装一国「dated snapshot→趋势→覆盖→定义→证据」，每指标给最新实际值+单位+上一可比期变化+来源，区分调查波次与年度。Country 视图复用既有国家选择器与同一缓存抓取（每国一次网络请求、原子切换无残值），完整保留原详细视图/图表/全历史表。新增同伴选择器与「打开比较」动作：内联同口径比较并预置 Comparison 页（同指标/同经济体/共同期/兼容变换）。版本 0.1.4→0.1.5 防云端旧轮子。

## 如何验收
切换 USA→CHN→BRA→USA 原子无残值；非美利率显式 Unavailable 并点名 BIS 替代；调查波次 prior 为「上一波」；同伴比较只在共同期作图、稳定国别色+文字标签；无共同期与跨货币水平拒绝作图并给出支持替代。验收口令：切换三个国家，打开同口径同伴比较，检查无共同年份的解释。

## 测试与成本
全套 pytest 一次 **2579 通过**（2516 基线 + Agent B 50 + 主 AppTest 13），0 失败；ruff 六文件 check+format 洁净；CLI smoke 本地+staging 均 ok/database；定向浏览器 u166 在 staging 终码 **PASS**（12 步、~58s、0 错误、0 截图、0 付费，真实数据精确对账）。修复一处重复 preamble 标题引发的 count-of-4 回归（未弱化任何断言、未删任何测试）。

## Git 与恢复
分支 innovationlab-upgrade；PREV=0ba3a136（U16.5）；标签 macropulse/r20261215a/U16.6；远端待推送验证。23 个旧标签不动、origin/main 不变；最近人工验收恢复目标 2be1493（U16.3）。

## 限制与下一步
staging 对齐面板无真实不相交年份对，「无共同期」解释由 AppTest 确定性钉住；完整导航回归留待 U20。下一步 U16.7 Releases and Economic Timeline。

验收通过，执行下一编号 ／ 退回当前编号，修改……