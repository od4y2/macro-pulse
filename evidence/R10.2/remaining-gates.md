# R10.2 · R10 未完成门禁补齐报告（Main）

> 候选 `b2420af9f9d4b0c7534d104b686c929851e8b403` · 全部 **NEWLY-EXECUTED**
> 私有工作区根：`/Users/henryliu/.macropulse/refactor/refactor-20261217/`（下称 `PRIV`，不进入 Git）
> 对照基准：`evidence/R10/readiness.md` 第 4 节

**总览：G15–G21 七项 + 额外 A/B 两项，全部执行完毕，全部通过。**
唯一需要人类裁决的遗留项不在本文件，而在 `debt-register.md` §3（SCC 口径歧义）。

| 门禁 | 检查数 | 结果 | 主要证据（`PRIV/R10.2/…`） |
|---|---:|---|---|
| G15 第二隔离环境 | 61 + 浏览器 10 会话 | **PASS** | `main/env2-identity-isolation.json`、`browser-env2/` |
| G16 数据库重建与恢复演练 | 46 | **PASS** | `main/rebuild-drill-…r102drill.json` |
| G17 BASE↔候选兼容性 | 34 + 35 | **PASS** | `main/compat-matrix.json`、`main/compat-surface.json` |
| G18 冷导入与安装包兼容性 | 62 + 31 | **PASS** | `main/cold-imports-run.log`、`wheel/wheel-proof.json` |
| G19 双环境完整数据链路 | 60 × 2 | **PASS** | `main/chain-trace-…r102env1.json` / `…r102env2.json` |
| G20 Provider 追踪 | 58 | **PASS** | `main/provider-trace-env2.json` |
| G21 并发一致性与模型隔离 | 51 × 2 + 36 × 2 | **PASS** | `main/snapshot-timeline-env{1,2}.json`、`main/generation-shift-env{1,2}.json` |
| 额外 A 三次匹配性能 | 3 trials | **PASS** | `main/timing-trials.json` |
| 额外 B 独立 SQL 重算 | 51 × 2 + B 55 | **PASS** | `main/snapshot-timeline-env{1,2}.json`、`reproduction.md` §1 |

---

## G15 · 第二隔离环境

**目的**：证明结论不是单一环境的偶然，且环境之间无缓存 / 状态污染。

**独立实例**：env2 = API `127.0.0.1:8003`（pid 92631）+ DASH `127.0.0.1:8133`（pid 92632），
数据库 `mp_refactor_20261217_r102env2`，与 env1（8002 / 8132，`…_r102env1`）**完全分离**。

**候选代码加载路径核验**：两服务的进程环境与命令行均指向独立重构工作树；
`ps -p PID -wwE -o command=` 核实端口与 cwd；导入身份断言 `macropulse.__file__` 前缀。

**数据指纹 / revision / generation 核对**（G20 之前）：

| 项 | env1 | env2 | 相等 |
|---|---|---|---|
| normalized_observations | 16065 | 16065 | ✓ |
| alembic_head | `c3d4e5f6a7b8` | `c3d4e5f6a7b8` | ✓ |
| generation | 49809 | 49809 | ✓ |
| preserved_md5 | `4e1bbcfd2207cd05b682cbd60c06cd41` | 同 | ✓ |
| alias | `r102-env1` | `r102-env2` | **必须不同 ✓** |
| revision namespace | `…r102env1.1613075` | `…r102env2.1691648` | **必须不同 ✓** |
| host_tail | `127.0.0.1` | `127.0.0.1` | ✓（无敏感泄漏） |

**核心 journeys 独立复现**：env2 完整运行 **10 个会话 / 90 步**，
`cold-1, u04-overview, u05-comparison, u07-research-lab, u08-regression, u09-revision,
u10-replay, u14-gdpc1, u167-releases-timeline, db-sentinel`，
**10/10 `passed=true`**，consoleErrors 0 / pageErrors 0，会话耗时合计 526,429 ms，
`SMOKE RESULT: PASS`（07:27:59Z → 07:36:59Z）。

> **口径声明**：env2 跑的是**核心 journeys 子集**，用于第二环境独立复现；
> **完整 25 会话门禁只在 env1 执行一次**（见 `checks.md`）。
> 本文件**不**以子集冒充完整门禁。

**无缓存 / 状态污染**：两环境 alias、namespace、DB 名互异；
`no_cross_indicator_contamination` 在两环境均通过；进程环境不含对方的 URL。

**结果：61 检查 ALL_TRUE + 浏览器 10/10。PASS。**

---

## G16 · 数据库重建与恢复演练

在**本轮拥有的**一次性库 `mp_refactor_20261217_r102drill` 上执行，**原始数据库零写入**。

**删除保护先行验证**（6 项）：守卫拒绝 target=staging、target=postgres、
drop staging、drop postgres、drop 外名；演练开始前该库**不存在**。

**空库 → 迁移链完整重建**：`upgrade head` 后
`rebuild_table_set_exact`（15 业务表 + `alembic_version` = 16）、`rebuild_single_head`（`c3d4e5f6a7b8`）。

**触发器 / 世代机制**（本轮关键取证）：

- `trigger_table_set_exact`、`generation_triggers_present`；
- `trigger_count_is_one_per_table`：**10 行 `pg_trigger`**，每表一个多事件触发器；
- 期望 `tgtype = 60` = BEFORE(2) + INSERT(4) + DELETE(8) + UPDATE(16) + TRUNCATE(32)。
  **一个多事件触发器 = 一行**，故 10 行 = 40 个事件覆盖 = 完整，**不是缺陷**。
  （R10 曾把"行数 ≠ 事件数"误判为缺口，本轮以 `tgtype` 位掩码独立澄清。）
- `insert_update_delete_each_bump_once`：三种写入各精确 +1 世代；
- `truncate_fires_on_all_ten_trigger_tables`：十表 TRUNCATE 均触发；
- `event_probe_left_no_rows`：探针不留残行。

**临时数据恢复与一致性**：13 张表逐表计数全部还原，**合计 56,831 行**
（normalized 16065 / raw 26577 / briefing_claims 6996 / derived_metrics 3534 / metric_versions 3534 /
vintage_import_batches 44 / briefing_runs 20 / refresh_runs 6 / countries 10 / indicators 15 /
source_catalog 15 / release_calendar 15 / data_quality_flags 0）；`restore_generation_advanced`。

**降级 / 重升级往返**：降到 BASE head `b7e3f1a9c2d4` → 附加两表被移除、
`base_schema_13_tables_plus_alembic`、世代触发器被移除、**数据存活**；
再 `upgrade head` → 表集与 head 还原、**数据存活**、`second_upgrade_is_noop`、`idempotent_head`。

**原始库保护**：`staging_fingerprint_captured`（md5 `14eabf5edfae4772c12f775866841746`）、
`staging_untouched_by_drill` = true、`drill_db_still_owned_by_run`。

**结果：46 检查 ALL_TRUE。PASS。**

---

## G17 · BASE 与 R10.1 兼容性

### G17-a 五组兼容性排练（34 检查 ALL_TRUE）

在 `…_r102drill` 上按 A→E 五格切换 **代码树 × schema**：

| 格 | 代码 | schema | 结论 |
|---|---|---|---|
| A | BASE `809d8ba` | R10.1 head | BASE 代码可读新 schema；多出的表**恰为**附加两表 |
| B | — | 降级至 `b7e3f1a9c2d4` | 附加两表移除 |
| C | R10.1 | BASE schema | **快照功能明确拒绝**（`UndefinedTable`），而核心读取与哨兵仍工作 |
| D | BASE | BASE schema | 原生正常 |
| E | R10.1 | 重新 upgrade | 数据存活，功能恢复 |

关键断言（本轮修正 D15 后）：`C_r101_metadata_exceeds_base_schema`（已扣除 `alembic_version`）、
`C_absent_tables_are_exactly_the_additive_pair` = `["briefing_paid_ledger","dataset_generation"]`、
`C_no_unexpected_extra_tables`。
四格**全部** 16065 行 / preserved_md5 `4e1bbcfd…` / catalog 15 指标。

> **运维事实（记录，非缺陷判定）**：降级 + 重升级会把 `dataset_generation` **重新播种为 0**，
> 使既有客户端 pin 全部失效。这是破坏性降级的固有后果，应在运维手册中明示。

### G17-b API / 导入 / 导航 / 导出 / 同数据结果面（35 检查 ALL_TRUE）

进程内 ASGI TestClient 对照，两棵树各自 byte-verified checkout：

- **API wire contracts**：BASE 9 路径 / 候选 11 路径；**共有 GET 路径 7 条响应体逐字节相同**
  （`/countries /health /indicators /methodology/formulas /methodology/metrics/{metric_key} /metrics /observations`）；
  **无 BASE GET 路径被移除**；新增恰为 `/dataset-revision`、`/diagnostics`；
  未 exercising 的共有路径**恰为** `/briefing/{run_id}`（需真实 run_id，且 POST `/briefing` 会触发付费面，故不跑）。
  分页：8 个指标全部页 200。
- **legacy imports**：从 BASE 树推导的 **95 个模块 + 14 个包初始化器**，
  在两棵树中 **95/95 全部可导入**，零拒绝；14 个钉住符号在两棵树均可解析。
- **navigation**：`TAB_LABELS` 六项**逐字且同序**相同。
- **export + same-data parity**：20 个用例，**0 分歧**；
  其中 **16 个数值用例** fit 与 CSV 字节完全一致；
  **4 个"匹配的文档化拒绝"**（`gdp_real_level_usa` 季度 × `cpi_inflation` 年度）
  在两棵树抛出**同类型同消息**的 `ValueError` —— 这是**正确的一致行为**，不是错误。
  另有 `all_cells_same_normalized_row_count` / `all_cells_same_preserved_md5` /
  `preserved_md5_matches_staging_fingerprint` / `all_cells_catalog_15_indicators` 交叉格断言。

**结果：34 + 35 = 69 检查 ALL_TRUE。PASS。**

---

## G18 · 冷导入与安装包兼容性

### G18-a 冷导入（62 检查 ALL_TRUE）

每例**全新解释器** + **中性工作目录**（仓库 `src/` 不会被偶然导入）+ PYTHONPATH 钉住工作树，
子进程内断言导入身份；运行期边界由 `sys.modules` 测量，**不用源码子串**。

- **27/27 计划模块**全部冷导入成功；
- 不同导入顺序（包先 / 子模块先 / 聚合先 / from 形式）均通过；
- 模块边界：纯计算层不拉入 UI / DB 重型依赖；
- `cold_import_total_ms` **4547.7**。

> **执行披露**：本探针本轮共执行两次——首次在 Agent 并发负载下（7152.2 ms），
> 第二次为**把结果落盘为可审计 artifact** 而重跑（4547.7 ms）。
> **两次检查结论完全一致（62/62 ALL_TRUE，27/27）**，仅墙钟因负载不同而异。
> 这不是"重跑刷绿"：首次即已经全绿，重跑的唯一目的是持久化证据。

### G18-b 已安装 wheel（31 检查 ALL_TRUE）

- 由 **byte-verified 候选 checkout** 离线构建 `macropulse-0.1.6-py3-none-any.whl`
  （sha256 `2163cdf46c32140576a1b88229aade94dd9dc0a749bcf0beab56cd6346402dbd`）；
- 装入**独立 wheelenv**，导入身份 = `…/R10.2/wheelenv/lib/python3.13/site-packages/macropulse/__init__.py`；
- **113/113 模块**从 wheel 导入成功（远超计划的 27，`beyond_planned_27` 逐一列明，**新增模块无遗漏**）；
- **6 种导入顺序**、**8 项模块边界**、包导出与对象身份均通过；
- **wheelenv 路径不含原仓库 `src`**，**不依赖工作树 PYTHONPATH** —— 排除 editable 假通过。

**结果：62 + 31 = 93 检查 ALL_TRUE。PASS。**

---

## G19 · 双环境完整数据链路

`Source → Normalization → Storage → API → Analysis → UI → Export` 七段，
在 **env1 与 env2 各自独立**执行，**各 60 检查 ALL_TRUE**。

以 phillips 预设（`unemployment_rate` × `cpi_inflation`）为链路样本，两环境实测一致：

| 段 | 实测（两环境相同） |
|---|---|
| Source | `source_catalog` 15 行；raw 各 1320 行 |
| Normalization | 单位 `percent` / `percent_per_year`；频率与目录一致 |
| Storage | normalized 660 / 941；`uq_observation_identity = UNIQUE (indicator_id, country_iso3, period, vintage, source_id)` |
| API | 全分页（2 页，末页 160 / 441），**每页** pin header 均匹配；行数 == 库内行数 |
| Analysis | 唯一引擎 `compute_pair_research`：points **349**、exclusions **311**、fit `ok`、n 349、slope **−0.26787067466874503**、intercept **21.850063067875148** |
| UI | 视图层 `build_pair_sample` / `fit_sample` 与引擎**对象身份 `is` 相同**；21 字段全结构逐点相等；exclusions 具名不零填 |
| Export | pairs CSV sha256 `7da233a525cb5ea2…`、regression CSV sha256 `b8dacd6a355374b9…`；manifest 可**重建两份 CSV**；`algorithm_version = r05-research-v1`；21 列 CSV 列名钉住 |

**跨环境比较**（`main/env2-results.json`）：
数值、单位、时间、状态、排除原因、来源信息、revision 语义与导出结果**全部一致**；
分页行数一致；快照派生数值一致。

**唯一差异：`research_run_id`。已根因定位并证明为预期行为**：
`research.py:1659-1679` 的 specification 含 `snapshot`，而 snapshot pin 的 namespace 内嵌数据库名。
**交叉验证证明**（`main/runid-crossover.json`，17 检查 ALL_TRUE）：
用 env1 的样本**仅替换 snapshot** 为 env2 的记录值，可**精确重现** env2 的 run_id，反向亦然；
除 snapshot 外 specification 各字段**逐项相等**。
→ 这是 run id **绑定快照**的设计意图，**不是数值分歧**。

**结果：60 × 2 + 17 检查 ALL_TRUE。PASS。**

---

## G20 · Provider 追踪（第二隔离环境，成功 + 失败）

**零真实网络**：socket 守卫拦截一切非 loopback 出站，`egress_blocked = []`（**零次尝试**）；
provider 侧一律 `httpx.MockTransport` / FakeConnector。**无真实付费模型调用。**

### 进程内分派面（成功 / 失败 / 重试 / 幂等）

- `PROVIDER_BINDINGS` **恰 4 个**（bis / fred / ilostat / world_bank），生产绑定未被改动；
  `refresh` 使用**同一** adapters 模块；bis 惰性加载；
- 未知 system 被拒绝（`unknown source system 'r10-nonexistent'`）；注册仅可加不可改；
- **成功路径**：返回 series、校验通过、period 为 date、retrieval 为 UTC；
- **误路由拒绝**：错 series_id / 错 country / 错 system 三种均被拒；
- **证据纪律**：mock 证据被拒（`scheduled refresh requires real evidence`）；
  naive / 非 UTC retrieval 被拒；datetime 型 period / vintage 被拒；
- **重试分类**：transport 错误可重试、ConnectorError 永久；默认 3 次；
  失败耗尽 `calls=3`，退避 `[0.0, 0.0]`（探针置零）。

### 第二环境**真实持久化**路径（受控写入，5 次运行）

目标为**已治理**的 `(world_bank, FX.OWN.TOTL.ZS) → account_ownership_pct`，
period 取 **2031 年**新周期以真实触发 revision-diff：

| 运行 | 结果 | attempts | new / revised / unchanged |
|---|---|---:|---|
| RUN1 成功 | `ok` | 1 | 2 / 0 / 0 |
| RUN2 幂等重放 | `ok` | 1 | 0 / 0 / **2** |
| RUN3 修订 | `ok` | 1 | 0 / **1** / 1 |
| RUN4 永久失败 | `failed` `fetch_failed` | 1 | 0 / 0 / 0 |
| RUN5 可重试失败 | `failed` `fetch_failed` | **3** | 0 / 0 / 0 |

**原始数据追踪**：raw **26577 → 26583**（每次尝试都归档，含失败）；
normalized **16065 → 16068**（仅成功且变化的 3 行）；generation **49809 → 49814**；
`raw_payload_verbatim = true`，`evidence_label` 保留 `real`。

### 本轮新取证（记为 FINDINGS，不计入门禁通过/失败）

- **F1 · 频率不与目录对账**：季度形状 payload 写入**年度**目录指标后，
  存储频率读回为 `quarterly`（`catalog_declared_frequency = annual`，`frequency_mismatch = true`）。
  `pipeline/normalize.py:140-141` 由 payload **推断**频率，**从不**与目录声明对账。
  → 由源码阅读升级为**实测事实**，进入技术债台账。
- **F2 · 封闭 enum 是正向安全属性**：`source_catalog.system` 为封闭 PostgreSQL enum；
  未治理的 `r10probe` 被数据库拒绝（`DataError`），事务回滚，**未留任何目录行**；
  已治理持久化**未使目录增长**（15 → 15）。
- **F3 · 原始 payload 逐字保真**（6 行 raw 全部 verbatim）。
- **F4 · 检索代理**：每一探针行 `release_time == retrieval_time`，**实证**支撑 E1。

**S1 / S2 同步复核**：四个等待均有界（connect 10 / read 250 / write 10 / pool 5，名义 worst-case **275 < 300**）；
key 仅走 header；transport / HTTP 状态 / malformed JSON / 空 prose 四类上游详情**全部脱敏**，
响应仅 `{error_code, correlation_id}`；日志脱敏器对配置密钥与含密钥模式值均整值屏蔽。

**结果：58 检查 ALL_TRUE，零出站。PASS。**

---

## G21 · 并发一致性与模型隔离

### G21-a 固定世代下的快照 / 缓存 / 时间线 / 重放（env1 与 env2 各 51 检查 ALL_TRUE）

- **24 路并发钉住读** × 4 个指标：缓存稳定、revision header 稳定、**无跨指标污染**；
- **漂移 pin 真实 409**：`error_code = dataset_revision_conflict`，
  回显 `pinned_revision` 与 `current_revision`，响应 header 携带当前 revision；
- **读不推世代**；API 行数 == 库内行数；**多重集相等**（含 NULL 计数相等）；
- **时间线独立 SQL 推导**（不引用 harness 期望值）：
  **638** 个去重发布键 + **15** 个多 vintage 组 = **653** 事件；
  类型分布 `{confirmed_release: 638, revision: 15}`；指标过滤时**无上下文事件**；
- **2024Q1 三时点**：首次发布 **2024-04-25** 首值 **22768.866**；
  修订 **2024-05-30** 值 **22749.846**；**精确 delta −19.020**；
  cutoff **2024-04-24** 不可用且**具名排除**（不是静默缺失）；
- **Proxy-only 展示限制**：`gdp_real_growth` 660 行**全部**为检索代理，
  USA 66/66 全代理，**API 不暴露任何 confirmed release**，archive-only。

### G21-b 世代**真实推进**时的行为（本轮新增，env1 与 env2 各 36 检查 ALL_TRUE）

在**本轮拥有**的克隆上以合成国家 `ZZZ` 的 INSERT / DELETE 推动世代（**不改任何既有行**）：

| 步 | env1 | env2 |
|---|---|---|
| 基线 pin P0 服务 | 200 | 200 |
| INSERT → G+1 | 49809 → 49810 | 49814 → 49815 |
| **旧 pin P0** | **409** + 完整 conflict 信封 | **409** + 完整 conflict 信封 |
| 新 pin P1 / 无 pin | 200，且**响应体逐字节相同** | 同 |
| DELETE → G+1 | 49810 → 49811 | 49815 → 49816 |
| P1 变为陈旧 | **409** | **409** |
| **24 路并发钉住读** | **PEAK = 24**，全部 200，header 唯一，**body sha256 唯一** | 同 |
| 10 轮读不推世代 | ✓ | ✓ |
| 行数与 preserved_md5 还原 | ✓ `4e1bbcfd…` | ✓ `874cabee…`（G20 后基线） |

**反 vacuity 强化**（D26）：原探针误用 `GDPC1`（FRED code）会返回**空列表**，
使"并发体一致"空转通过。修正后新增：payload 非空（**500 行**）、
与独立 SQL 计数一致（`sql_total = 638`，limit 500）、
服务端指标恰为 `gdp_real_level_usa`、并发 payload 与基线**同尺寸**。
409 亦由"仅看状态码"加严为**必须携带文档化 conflict 信封且两个 revision 值精确匹配**。

**模型隔离**：全程 `LLM_*` / `MACROPULSE_PAID_*` / `NEON_*` / `FRED_API_KEY` 被剥离，
`briefingGenerationTriggered = false`，**零真实付费请求**。

**结果：51 × 2 + 36 × 2 = 174 检查 ALL_TRUE。PASS。**

---

## 额外强制项 A · 三次匹配焦点性能测试

**范围钉住**（与 R10 G3 同一焦点集，R10.1 未触碰这四个文件）：
`test_u16_3_market_adapter.py`、`test_u16_7_releases_timeline.py`、
`test_u16_7_timeline_ui.py`、`test_r09_point_in_time.py`。

**运行前断言**：HEAD == `b2420af`；导入身份为工作树 `src`；
**无浏览器 harness 在跑**；**无其他 pytest 在跑**。

| trial | exit | wall (s) | pytest reported (s) | 结果 | loadavg(1m) before |
|---|---|---:|---:|---|---:|
| 1 | 0 | 7.467 | 6.87 | **134 passed** | 4.49 |
| 2 | 0 | 7.214 | 6.64 | **134 passed** | 4.42 |
| 3 | 0 | 7.588 | 7.09 | **134 passed** | 4.46 |

**统计**：n = 3，**中位数 7.467 s**，min 7.214 / max 7.588，**极差 0.374 s**，
均值 7.423 s，标准差 0.191 s。CPU 数与每次 loadavg 均已记录。
**范围同一性为实测**：三次的 outcome counts 均为 `{"passed": 134}`（`scope_identical_across_trials = true`）。

**可比性诚实声明**：

1. 三次试验**彼此匹配**（同机、同 venv、同范围、同守卫库设置、负载 4.42–4.49 相近），
   可作为**本轮**的分布证据。
2. **不与 R10 的单次 8.44 s 样本比较**。R10 那一次在其他工作在跑时取得，
   本轮三次在浏览器 harness 结束后取得，**负载条件不同**。
3. **本轮不宣称任何性能改善。** 不同负载 / 不同范围的数字不得直接相减。
4. 三次 loadavg ≈ 4.4 **并非空闲机器**（前序工作的衰减负载），已如实记录，
   不将其描述为"静默环境"。

**结果：三次全部通过，分布已记录。PASS。**

---

## 额外强制项 B · 独立 SQL 重算

**分工**：Main 负责 GDPC1 / proxy / 时间线 / 修订 / 重放 / delta 的独立 SQL 推导；
Agent B 负责 Overview 卡片与 feed、修订链、history==chart==CSV 的独立 oracle。
**两者在 653 事件处交叉核对一致。**

### Main 侧（`main/snapshot-timeline-env{1,2}.json`，各 51 检查）

**独立推导式**（不使用 harness 期望值）：

```sql
-- 去重发布键（country, indicator, unit, period, vintage）
SELECT count(*) FROM (SELECT DISTINCT period, vintage, unit …) k;              -- 638
-- 多 vintage 链（同 country/indicator/unit/period 下 >= 2 个 vintage）
… GROUP BY period, unit HAVING count(DISTINCT vintage) >= 2;                   -- 15
-- confirmed 判据：窗口胜出行的 release_time IS DISTINCT FROM retrieval_time
… DISTINCT ON (period, vintage, unit) … ORDER BY release_time DESC NULLS LAST; -- 638
expected_events = 638 + 15 = 653
```

实测 `len(timeline.values) == 653`，类型分布 `{confirmed_release: 638, revision: 15}`，
319 个不同 period；`event_types_sum_to_total` 通过。

| 项 | 独立 SQL 结果 |
|---|---|
| GDPC1（`gdp_real_level_usa`）行数 | 库 638 / API 638，**多重集相等**，NULL 计数相等（10 个 NULL 两侧均保留） |
| code→id 映射 | `fred / GDPC1 → gdp_real_level_usa`（**独立断言映射本身**） |
| 2024Q1 首次发布 / 首值 | 2024-04-25 / **22768.866** |
| 最新 eligible confirmed 修订 | 2024-05-30 / **22749.846** |
| **精确 delta** | **−19.020**（Decimal，非 float） |
| cutoff 前一日 | 2024-04-24 **具名排除**，非静默缺失 |
| Proxy（`gdp_real_growth`） | 660 行全代理；USA 66/66；**API 零 confirmed**；多重集与 NULL 计数均相等 |

### Agent B 侧（`reproduction.md` §1，55/55 自有 SQL + Decimal）

- **Overview**：USA latest-vintage **2847 行 / 2847 组**；
  **8/8 卡片**（USA/BRA × gdp_real_growth / cpi_inflation / unemployment_rate / policy_rate）
  值、前值、delta 与产品字符串**逐字一致**；BRA policy_rate 正确显示 `Unavailable` 并给出目录原因；
- **latest-updates feed**：独立算法 top-8 与产品 `build_latest_updates` **逐项相等**
  （全为 `policy_rate_international` 的 stored_update，recency 2026-12-16，`n_confirmed=0, n_stored=8`）；
- **CPI 修订链**：31 个多 vintage 周期，浮点伪影 delta ∈ {−1e-13, −1e-14, −1e-15}，
  **逐周期** 31/31 与 pin 吻合（B 自我披露并修正了早期的过度泛化）；
- **history == chart == CSV**：GDPC1 全 319 组、四个 cutoff 下
  `replay_history_rows` / `replay_export_csv`(19 列) / `chart_traces(selected_rows)` **三者一致**；
  UTC 日 inclusive 边界正确（发布日当天可用，前一日排除）。

**结果：Main 51 × 2 + Agent B 55，交叉核对一致。PASS。**

---

## 本文件的 NOT-EXECUTED / 限制声明

1. **env2 未跑完整 25 会话**——完整门禁只在 env1 执行一次；env2 的 10 会话是**第二环境复现**，不冒充完整门禁。
2. **`/briefing/{run_id}` 未 exercising**——需真实 run_id，且其生成路径涉及付费面；已**具名**列为唯一未覆盖的共有 GET 路径。
3. **G20 之后不再断言两环境 preserved_md5 相等**——受控写入使其必然不等，排序已在 §G20 与 readiness §3.4 声明。
4. **性能不与历史样本比较**——见额外 A 的可比性声明。
5. **冷导入探针执行两次**——为落盘取证，两次结论一致，已披露。