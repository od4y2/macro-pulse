# R01 中文总结（推送前副本 · Git SHA 见 receipt / 推送后总结）

> 本文件随 R01 checkpoint 提交，故第 19/20 项的实际 commit / remote / peeled SHA 在推送后写入
> `~/.macropulse/refactor/refactor-20261217/R01/receipt.txt` 并在响应中的最终中文总结里给出。
> 本副本只记录代码完成 + 本地验证状态，绝不臆造远端结果。

## 1. 任务编号与完成状态 / 2. 核心问题 / 3. 审计问题编号
- **任务**：R01 Database Safety（MODE B 架构重构序列 R01→R05 的第一单元，RUN `refactor-20261217`）。
- **状态**：代码完成 + 本地全部门禁 GREEN，**待 Git checkpoint 远端核验**（code-complete / local-verified；remote-verified 与 deployed 均未达成，本单元不部署）。
- **核心问题**：遗留测试夹具的破坏性数据库生命周期不安全——`conftest.py` 由 env 或 `database_url()` 经字符串切片推导目标，并对**固定名** `macropulse_test` 每测试 `DROP DATABASE IF EXISTS` 重建；`test_u16_2_union_reconcile.py` 仅用 `assert` 守卫且 teardown `WITH (FORCE)`。一旦环境变量指向真实库即可能误删受保护数据。
- **审计编号**：**T1**（DB test isolation，最高优先级、永久未决项）。U16.7 的显式 loopback `macropulse_test` pin 只是**临时缓解**，非解决；破坏性授权绝不从 U 系列继承。

## 4. 实际修改文件 / 5. 架构改善与债务变化
- **修改/新增（仅 tests/ 与 evidence/，无 src/app 改动，无 schema 迁移）**：
  - `tests/refactor_db_guard.py`（新增，Agent A，~545 行）：fail-closed 守卫模块。
  - `tests/test_r01_database_safety.py`（新增，Agent B，~2552 行，160 个黑盒测试）。
  - `tests/conftest.py`（重写，main）：`session`/`seeded` 夹具改走守卫生命周期。
  - `tests/test_u16_2_union_reconcile.py`（改造，main）：session 级 `_engines` 夹具改走守卫。
  - `evidence/R01/`（contract.md / guard-matrix.md / test-results.md / browser-summary.md / checks.md / summary.md / smoke-report.json / 精简 run log）。
  - 状态文档：TASKS.md / STATUS.md / SESSION_STATE.md / docs/decisions.md / docs/CoBuildLog.md（增量追加，保留历史）。
- **架构改善**：以**显式异常分类** `DatabaseSafetyError(RuntimeError)` → `TargetRejectedError` / `IdentityMismatchError` / `OwnershipError` 取代 assert-only（`-O` 下 assert 会消失）；**任何连接之前**先离线拒绝非法目标；**13 布尔身份协议**（admin 6 项含 live `pg_control_system().system_identifier` → marker `run_registry` run 行 2 项 → target 5 项）；run 作用域 DB 白名单正则 `^{db_prefix}[a-z0-9_]{1,40}$` 且总长 ≤63；`PROTECTED_DB_NAMES` frozenset；**所有权登记表同时门禁 create 与 drop**；drop 前重验身份 + 本次 run 所有权 + `pg_stat_activity`（排除自身 pid）；**无 DROP IF EXISTS 启动、无 WITH (FORCE)、无 pg_terminate_backend、无仅凭名字清理**；URL 由**单一解析目标**经 `make_url().set(database=…)` 派生；`database_digest`（schema_sha256 + rows_sha256 PK 序稳定 JSON，Decimal str/日期 ISO/None 区分）；`isolated_session`（外层事务 + `create_savepoint`，恒 rollback+close）；模块级 `create_engine` 导入即可打桩 spy 面；不导入 `macropulse.db.base`；无导入期副作用。
- **债务变化**：T1 由"永久未决"转为**本地已闭合（sound-with-notes）**；`src/macropulse/db/base.py` 生产 URL 解析**未改动**；无新增循环依赖；无新 schema 迁移。

## 6. 用户可见变化 / 7. 原有功能保留 / 8. 手动验收位置
- **用户可见变化**：**无**。R01 仅改测试基础设施，不改任何 src/app 代码、不改 UI、不改 API、不改生产配置。
- **原有功能保留（U16.7 强制保全）**：全量 2842 passed 证明所有 U16.7 功能/测试保留——`releases_timeline.py` 89 domain + 14 AppTest = **103 回归测试**未削弱；稳定 cutoff radio 标签；四种 date kind；无 look-ahead；archive-only 代理；history==chart==CSV；精确 −19.020 delta；TSTX 16:00Z close 语义；market 扩展点；widget 身份/导航/默认值/移动端/a11y。
- **手动验收位置**：`evidence/R01/guard-matrix.md`（守卫语义 + B 验证表 + C 评审处置 + 残留风险）、`evidence/R01/test-results.md`（全量/聚焦/回归数字 + slowest-20）、`evidence/R01/browser-summary.md`（5 场景）、`evidence/R01/checks.md`（lint/CLI/secret scan/部署安全）。私有恢复账本 `~/.macropulse/refactor/refactor-20261217/R01/state.md`。

## 9. 实际多 Agent 分工
- **main（编排）**：冻结接口契约（contract.md）、改造两个共享调用方文件（conftest/union）、DB  provisioning/身份核验、集成、Git、最终门禁、中文总结。**仅 main 做 Git/DB provisioning**。
- **Agent A（实现）**：`tests/refactor_db_guard.py`（4 轮：初版 → ValueError wrap → ≤63 限制 → create 名字检查前置 → drain_timeout）。
- **Agent B（独立验证）**：`tests/test_r01_database_safety.py`（3 轮：137 → +23 addendum = 160；黑盒，**仅依据契约、从不读 A 实现**；mock 零 socket 轨道 + live socket 白名单仅 127.0.0.1:5439 + DDL 安全网）。
- **Agent C（只读评审）**：集成后评审，verdict "T1 closure sound-with-notes; no write path to an unverified target found"，6 项发现。
- **独立核验**：main 对每条 agent 声明读 diff + 重跑 ruff + 重跑测试独立核验。可写路径互斥，契约先冻结，无嵌套 spawn，无并行编号单元，无重复全量套件。**真实发生了并行**（A/B/C 并发），非声称。

## 10. 聚焦与回归测试结果 / 11. CLI Smoke / 12. Browser Smoke / 13. 全量测试
- **聚焦/回归（Tier 1，最终候选）**：B 黑盒 160 passed 4.11s（negatives-first 门禁 GREEN）；遗留聚焦 DB 55 passed 7.20s；受影响重跑（B 全文件 + api_briefing + 聚焦 DB）**224 passed 12.17s**。采集纯净性 15 tests 零连接。
- **CLI Smoke**：`python -m macropulse.smoke` → `{'status':'ok','data_mode':'database'}` exit 0（只读 SELECT 1）；:8001 health 200 ok/database；:8131 HTTP 200。
- **Browser Smoke**：`scripts/smoke_browser.js`，`MACROPULSE_SMOKE_NO_CAPTURE=1`，staging :8131/:8001，pins `evidence/U16.2/staging-pins.json`。**5/5 场景 PASS**（cold-1 / warm-switch / u12-integration / u166-country-profiles / u07-research-lab），sessions_reported 5==requested 5，每场景 passed=true，0 console/page/request error，`briefingGenerationTriggered=false` → **零付费 AI**，无截图/视频/trace。总 239.92s。
- **全量测试（Tier 2，R01 强制）**：**已执行**。首次 1 failed+1 error/2841 passed 251.53s（fingerprint `teardown-backend-reap-race`）；修复后**最终候选 ONCE：2842 passed 1 warning 267.16s exit 0**（`--durations=20`，import identity 钉在 worktree/src）。1 个 warning 为既有第三方 StarletteDeprecationWarning（httpx/starlette.testclient）。slowest-20 全为 integration/journey/replay/comparison/research，**无 DB-guard 测试入榜** → 守卫开销可忽略。套件后所有权检查 = 仅 anchor `mp_refactor_20261217_suite`，**零泄漏 scratch DB**。
- **失败修复**：fingerprint `teardown-backend-reap-race`，**修复尝试 1（上限 2）成功**。根因非守卫缺陷：conftest 在 `engine.dispose()` 后立即 drop，PostgreSQL **异步**回收已关闭 backend，守卫严格 `pg_stat_activity` 检查瞬时看到"other backends"而正确拒绝；遗留 conftest 在**下一测试 setup** 才 drop（时间差掩盖了竞态）。修复 = 可选 `drain_timeout` 自然排空轮询（0.1s sleep + monotonic deadline，**绝不 force/terminate**；默认 0.0 保持立即严格拒绝，160 个 B 测试不变）；conftest/union 传 `drain_timeout=2.0`。

## 14. 数据库安全与数据完整性验证
- **新隔离 disposable 集群**（本 run 专用，无付费云）：`mp-refactor-20261217-pg`，postgres:16-alpine，volume `mp-refactor-20261217-pgdata`，**仅发布 127.0.0.1:5439**；roles `mp_refactor_admin`(superuser/maintenance) / `mp_refactor_test`(LOGIN CREATEDB/fixtures)；marker DB `mp_refactor_run`(run_registry + db_ownership)；anchor `mp_refactor_20261217_suite`；db_prefix `mp_refactor_20261217_`。`verify_cluster.py` **16/16 ALL_TRUE**。
- **既有环境零改动**：pre-existing :5432 dev / :5433/:5434 restore / :5435 staging 集群与 Neon **均未触碰**；无生产数据修改、无凭证变更、无 secret 暴露、无 live provider 导入、无自动 DB restore。
- **零写入证明**：B 用模拟错误目标 + 打桩 connection/SQL 边界证明非法目标 → **零写入/零 socket**；负向测试**绝不**对真实受保护库执行。
- **partial-config 语义**：三个守卫 env 全缺 → SKIP；部分存在(1–2/3)或存在但非法 → **RAISE**（fail closed，typo 的 gated run 绝不能靠跳过全部 DB 覆盖而变绿）。
- **secret scan**：对最终 staged diff 实测，真实集群密码私下解析（绝不打印），`REAL_SECRET_HARD_FAIL=0`（2 个真实密码各 0 次出现，scan exit 0；此为绑定门禁）。通用标记仅作人工复核：可执行测试代码中唯一的 `neon.tech` 是 B 测试 `wrong_host_cloud_alias` 负向用例的**合成**云别名主机名（placeholder + 合成编号 + canary PW，须离线 raise TargetRejectedError，零 socket/零写入），非真实 Neon 端点；其余为合成 canary（`r01-canary`/`canary.invalid`）、概念性凭证词汇、loopback URL 及文档对标记名的自指；无真实云端点/凭证/私钥。evidence 仅含 loopback URL + 布尔/结构化结果。
- **数据完整性**：`database_digest` loss/rebuild 演练 schema+rows digest 复现；`isolated_session` 事务隔离恒 rollback；套件后所有权 anchor-only 零泄漏。

## 15. 总耗时与各阶段耗时 / 16. 主要瓶颈 / 17. Token 消耗
- **墙钟总耗时**：~07:18:16Z → ~09:25Z ≈ **2h07m（~127 min）**（含一次上下文压缩中断；wall-clock 与并行累加时间分别记录）。
- **各阶段（本地 +0800 / UTC，~ 为近似边界）**：上下文 gathering 7min（07:18–07:25Z）；worktree+解释器身份 2min；disposable 集群 provisioning+身份纠正+核验 7min（07:27–07:34Z）；契约冻结 3min；A 实现+B 测试+C 评审**并行** ~30min wall（A 07:51Z / C 08:07Z 完成）；C 发现修复（A wrap + main conftest/union 改造 + B addendum）~58min（08:07–09:05Z）；A create 名字检查前置 ~5min；negatives-first B 160 tests 4.11s；遗留聚焦 DB 7.20s；首次全量 251.53s（失败）；竞态诊断+drain 修复+受影响重跑 12.17s；最终全量 267.16s；browser 239.92s；CLI/ruff 数秒；evidence/docs 装配 ~12min。
- **并行累加 > 墙钟**：A/B/C 并发，agent 等待时间不计入串行关键路径。
- **主要瓶颈（关键路径）**：C 评审后的**契约修订→A 重实现→B 重验证**循环（partial-config 语义修订波及 conftest/union/B 测试），以及**全量套件 teardown 竞态的诊断+修复**。最长串行链是契约 amendment 涟漪。
- **Token 消耗**：本单元未单独精确计量 per-unit token；会话起始余量充足（~14.9M）。仅记录可测量项，不臆造。

## 18. 剩余风险限制
- **C 残留发现（契约固有，已记录未改码）**：#3 digest 跨类型强制碰撞（同一固定列类型内不会发生；NULL/0/"" 保持区分；演练比较相同 schema/seed）；#5 release-before-DROP 孤儿窗口（仅泄漏，**绝不**误删目标；恢复 = main 在显式授权下重新登记所有权再守卫 drop）；#6 同凭证 marker interlock 非安全边界（disposable 集群 loopback-only + run 作用域；sysid+run 行身份协议为主边界）。
- **T1 状态**：本地闭合 sound-with-notes；**最终独立评分另行进行**，本单元不自评分。
- **未触及**：R02–R05 的审计项（A1/A4/E4/S1/S2/A3/E2/E3 等）仍开放；无 src/app 改动故无生产回归风险，但守卫仅覆盖测试基础设施。

## 19. Git Commit SHA / 20. 远端分支与 Tag 核验 / 21. 上一可回退版本 / 22. 下一任务
- **Git Commit SHA**：*（推送后记录于 receipt + 最终中文总结；本副本提交于推送前，故此处不填实际 SHA，避免自指提交。）*
- **远端分支与 Tag 核验**：分支 `codex/macropulse-refactor-20261217`（NON-DEPLOYING）；annotated tag `macropulse/refactor-20261217/R01`；推送后核验 remote SHA + tag object + peeled。*（实际值见 receipt / 最终总结。）*
- **上一可回退版本 / BASE / PREV(R01)**：`809d8ba369dbc51396affc506c9e72c962c2954a`（U16.7）。origin/main `0d2fbbe` 未变；25 个 U 系列 tag 未移动；refactor tag 命名空间推送前为空。
- **下一任务**：**R02**（A1 pagination — `QueryServiceClient._get_all` empty-page-before-total 静默截断 + 每请求 counts），按 MODE B auto-proceed；R02 全量套件为 impact-based（`_get_all` 改动通常需全量）。**STOP after R05**；不启动 R06–R10、不恢复 U 系列、不部署、不 merge main。
