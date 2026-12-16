# U16.2 · Isolated Data Integration — READY FOR REVIEW（云端切换 PAUSED，待业主操作）

## 改在哪里
- 本地预览 http://127.0.0.1:8130（正式本地库，未改动）；隔离预演 http://127.0.0.1:8131（staging 并集库 16065 行）。测试站 https://macro-pulse-hl-test.streamlit.app 仍服务 Neon 正式库，切换到子分支待业主操作。
- 路径：Provenance 标签 → 底部“Database sentinel”展开 → 只见别名/库名/主机尾段/alembic 头/行数/保留子集 md5，无 URL/密码/完整主机。新增可复用接口 `ops/union_reconcile.py`（插入式并集+冲突隔离+单事务单清单+中途失败回滚+幂等重跑）与 `ops/db_sentinel.py`（脱敏只读身份面板），供后续单元复用；本次不改 API 契约、不改 U04.1 显示。

## 如何验收
- 中美 GDP 基期 100：Comparison 选 gdp_real_level、基期 1960，USA/CHN 均=100，66 个共同年（独立复算 USA@1960 原始 3715459348000.0）。
- 美国 GDP 修订前后两值：Provenance GDPC1 2024Q1 首发 22768.866 → 二次 22749.846，修订 −19.020（精确）。
- 边界/缺数据：美国以外两国政策利率 CHN/BRA 序列+完整定义可见；USA 2026-09 政策 3.75（Neon 独有 S20，本地原库无）保留；缺数据按 missing 标注、不补零。

## 测试与成本
- focused 19 PASS；完整 pytest 2335 PASS（1 既有警告，153.66s，项目 venv）；ruff check/format 13 文件 PASS；CLI smoke 本地+staging ok/database PASS；桌面 staging 20/20、本地回归 19/19 PASS（零截图，仓库截图数 2053 不变）；7 项实测案例独立复算 PASS；密钥扫描 PASS；提交后复测待推送。
- 并行 main 编排 + 子代理 A 模块/B 不变量测试/D 哨兵/E 数据集感知 harness（分阶段，并发≤3），main 独占写库与 Git；一次传输事故（误判卡顿→kill→原子回滚验证→分块修复→同 sha 演练）已诚实记录并重试。Credits 未测量（零付费）。

## Git 与恢复
- 分支 innovationlab-upgrade；上一稳定 SHA `9f9482a3ecc3758478b49225e9d66be560d1833e`（U16）；annotated tag `macropulse/r20261215a/U16.2`。提交 SHA、远端分支/标签对象/peeled 校验于推送后写入外部回执 `~/.local/state/macropulse/r20261215a/U16.2/receipt.txt`（远端未完成不写通过）。证据 `evidence/U16.2/`（含被接纳的 U16.1 审计件，U16.1 无 tag）。代码恢复：另行授权后 `git revert` 本单元提交回到 U16；数据恢复：两原库只读未改，并集仅在隔离子库/子分支，已演练中途失败回滚与幂等重跑。

## 限制与下一步
- 未验证：测试站切换到子分支后的云端一致性（业主-only Secrets 操作，PAUSED）；切换前不宣称 cloud parity（本地成功为 PARTIAL）。用户最小操作：按 `owner-handoff.md` 切换 DATABASE_URL 并重启进程。下一编号 U16.3（Overview Redesign）按夜间批次指令自动推进，不在此启动。
- 可复制回复：“验收通过，执行下一编号” / “退回当前编号，修改……”。
