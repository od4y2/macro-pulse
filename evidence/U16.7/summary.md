# U16.7 · Releases and Economic Timeline — READY FOR REVIEW

改在哪里：新增纯模块 features/releases_timeline.py（时间线/最新动向/三截止日回放，零 I/O、零额外 API 请求）。Overview 增"最新动向"feed；Provenance 增可筛选时间线（事件类型/日期窗口/重置）与三截止日回放控件，历史==图表==CSV 同源重算，排除项带原因展示。四种日期（观测期/确认发布/存储版本/检索时间）分列，排序绝不把检索当发布；仅 release≠retrieval 才算确认发布（DATE 精度）。2024Q1 修订链 22768.866→22749.846，差值 −19.020 精确。市场对齐（TSTX 16:00Z 收盘约定 + close_time 扩展点）与年度宏观逻辑隔离。版本 0.1.6 防云端旧轮子。修复真实 UI 缺陷：react-aria 单选在选项标签随期间变化后丢失可视选中——改用稳定标签+专用日期行（断言迁移未削弱）。

如何验收：Provenance 选 USA / Real GDP level (US)，回放期间选 2024-01-01，依次切换三个截止日：发布前全部 unavailable（无前瞻）、首次发布后仅 22768.866 公开、修订后 22749.846 与 −19.020 公开；时间线 653 事件（638 确认+15 修订）；代理序列 Real GDP growth 仅 stored_update、永不进入回放。

测试与成本：全套件一次性 2682 通过（测试库显式钉在本地回环 macropulse_test，业主批准）；聚焦 114 通过；浏览器 u167 PASS（11 步，桌面+移动，0 报错，独立 API 参照全匹配，0 额外请求）；ruff 干净；CLI 冒烟本地+staging ok；wheel 0.1.6 含新模块。零付费、零生产写入、无截图。

Git 与恢复：PREV=a15316c（U16.6）；标签 macropulse/r20261215a/U16.7；推送后远端核验记于外部回执（本文件为推送前副本，远端待验）；回退即回到 PREV；24 个既有标签与 origin/main 0d2fbbe 不动。

限制与下一步：按业主架构审计指令，U16.7 完成后暂停，不自动进入 U16.8，不做架构重构；conftest 环境派生脚枪已记录（运行期显式 unset/钉住缓解）。全量浏览器回归留待 U20。

验收通过，执行下一编号／退回当前编号，修改……