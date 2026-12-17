# U16.4-fix01 · 图表系统与跨国比较（云端轮子缓存刷新）— READY FOR REVIEW

## 改在哪里
前向修正，保留 U16.4 标签 a61181b（绝不移动）。U16.4 修改了运行时导入的 views/theme.py、views/charts.py，但包版本仍为 0.1.2；推送后只读云端探针发现测试站健康却仍渲染旧 U16.3 布局（图例 orientation null、底边距 40、高 450、autosize null）。根因：requirements 安装 `.`，Streamlit Cloud 按版本缓存轮子（U16.2-fix01 已实证），未 bump 版本则改后的模块到不了云端。修正：pyproject.toml + src/macropulse/__init__.py 版本 0.1.2→0.1.3，requirements.txt 加缓存刷新注释。无逻辑/schema/API/数据改动，未降低任何断言；chart_spec 仅测试用、运行时不导入，故无需导入守卫，仅 bump 版本即可送达改后模块。

## 如何验收
推送后只读探针复测测试站，应见横向图例 h / 底边距 76 / 高 420 / autosize true（新 0.1.3 轮子）；本地/隔离 staging 十国图例与恢复按钮行为不变。

## 测试与成本
全量 pytest 2462 通过（188.32s）exit 0（仅 __init__ 版本变、零逻辑改动）；ruff __init__.py 洁净；CLI ok/database；版本 0.1.3 一致；独立构建 macropulse-0.1.3 轮子证明含 chart_spec + 改后 theme（h/b76）/charts + features + db_sentinel；两应用按环境重启（local 22208 / staging 22210，staging 环境保留）；staging 浏览器 22 会话/201 步 PASS（sentinel staging-local·16065·b7e3f1a9c2d4，零截图）、local 21/198 PASS。零付费、零截图。

## Git 与恢复
分支 innovationlab-upgrade；提交“U16.4-fix01: Chart System and Comparison (cloud wheel cache-bust)”；标签 macropulse/r20261215a/U16.4-fix01；父提交 a61181b（U16.4）；人类接受恢复目标 2be1493（U16.3）。远端验证待推送后确认（pending）。

## 限制与下一步
云端只读复探待推送后执行（结果记于外部 receipt，不在受测提交内）；测试站 DATABASE_URL 切换仍 owner-only PAUSED，绝不写生产。按夜间批次指令技术验证后自动进入 U16.5（一键研究案例）。

验收通过，执行下一编号
退回当前编号，修改……
