# R10.2 独立复现验证 · Agent B

> 本文件是 Agent B 在 R10.2 单元中**唯一独占写入**的仓库产物。
> 所有数值期望均由本人**从克隆库原始 SQL 或手工算术独立推导**，
> 实现者（Codex）/ harness / Agent A 的数字一律只作**被比对对象**，不作 oracle。
> 全程只读仓库（本文件除外）、只读克隆库（仅 SELECT）、零对外出口、零付费调用、
> 不运行全套 pytest / 浏览器 harness（该二者归 Main）。

---

## 0. 身份与方法

| 项 | 值 |
|---|---|
| 角色 | Agent B —— 独立复现验证者（Independent Reproduction Verifier） |
| 单元 | R10.2（R10 HOLD 后的纠正性再验证） |
| 工作树 | `/Users/henryliu/Developer/macro-pulse-refactor-20261217` |
| 分支 | `codex/macropulse-refactor-20261217` |
| 候选 HEAD | `b2420af9f9d4b0c7534d104b686c929851e8b403`（`git rev-parse HEAD` 实测） |
| BASE（U16.7） | `809d8ba369dbc51396affc506c9e72c962c2954a` |
| R09（PREV） | `d6442a8469857ad7512720be4a4b0ceb2b410ac8` |
| RUN | `refactor-20261217` |
| 专用只读克隆 | `mp_refactor_20261217_r102b`（URL 由 `db.env` admin URL 换库名派生，**全程未打印**） |
| 解释器 | `~/venvs/mp-dev/bin/python`（3.13.14）；每次运行均钉 `PYTHONPATH=<worktree>/src` 并断言 `macropulse.__file__` 以工作树开头 |
| 活体 env1 / env2 | API `127.0.0.1:8002` / `127.0.0.1:8003`（仅 loopback 回环**只读 GET**，`trust_env=False`；env2 于 Main 供数后纳入，未写入） |
| 工作起始（UTC） | ≈ `2026-12-18T06:36Z`（首个 scratch 产物 `dbcheck.py` 落盘时刻；会话本身更早，压缩前 transcript 路径已失效，无法取精确首条时间戳） |
| 工作结束（UTC） | `2026-12-18T08:16Z`（`date -u` 权威；含 Main 供 env2 数据后的双环境独立判定补完） |
| scratch | `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.2/B/`（全部脚本与 JSON 结果） |

**方法**：
1. 纯 SQL 重算（Part A）→ 2. 把 SQL 行喂给产品函数做交叉验证（Part B）→ 3. 活体 API 全分页比对（Part C）→ 4. 离线反例 / 破坏判别（B3/B4）→ 5. 独立 AST+Tarjan 环扫描。
**证据标签**：每条声明标注 `REPRODUCED`（本人独立重算复现）/ `REUSED-VERIFIED`（引用他人数字但本人独立佐证）/ `NEWLY-EXECUTED`（本人新执行）/ `PARTIAL` / `NOT-EXECUTED`。

**安全合规声明**：未修改 `src/ tests/ scripts/ migrations/ app/` 及任何配置 / prompts / 既有 evidence；未做任何改 ref 的 git 操作（仅 `rev-parse / log / diff / show / archive` 只读）；未创建 / 更改 / 删除任何数据库，未启停任何服务，未向任何库写入；未触碰外部用户服务 :8000 / :8001；零数据商 / 付费模型出口；未运行全套 pytest 或浏览器 harness；无嵌套委派；所有输出已脱敏（无连接 URL / 密码 / token / 完整主机名，host_tail ≤ 12）。

---

## 1. B1 —— 从原始 SQL 独立重算（最高优先级）

脚本：`B/b1_sql.py`（55 项检查，**55/55 通过**，结果 `B/b1_results.json`）。
克隆库连接仅 SELECT；`preserved_md5` 用 `ops/db_sentinel.py` 的配方**亲自执行**。

### 1.1 库身份与计数口径 【REPRODUCED】

亲自执行 `SELECT count(*)` 逐表精确计数：

- **16 张物理表 / 56,833 行**（精确）。
- 排除 `alembic_version`(1)、`dataset_generation`(1)、`briefing_paid_ledger`(0) 后 = **13 张数据表 / 56,831 行** —— 与 Main / R10 约定的「13 表 / 56,831」**完全吻合**。差异纯属口径（物理表 vs 数据表），非数据漂移。
- `dataset_generation.max = 49809`；`alembic_version = c3d4e5f6a7b8`；`normalized_observations = 16,065`。
- `preserved_md5`（配方：`md5(string_agg(id::text || ':' || coalesce(value::text,'NULL'), ',' ORDER BY id))`，`WHERE indicator_id NOT IN ('gdp_real_level','policy_rate_international')`）= **`4e1bbcfd2207cd05b682cbd60c06cd41`**，与 R10 staging 指纹一致。

### 1.2 GDPC1 时间线 653 事件 【REPRODUCED】

`gdp_real_level_usa` / USA 全 vintage 原始行：

- 行数 = **638**；去重键 `(country,indicator,unit,period,vintage)` 后仍 638（无精确重复）；**638 行全部 confirmed**（`release_time != retrieval_time`）。
- 周期数 = **319**；多 vintage 周期数 = **15**。
- **独立推导事件数 = 638（每去重行一个 confirmed/stored 事件）+ 15（每条 n_vintages≥2 链一个 revision 事件）= 653**。
- 产品 `build_timeline(...)` 实产 **653** 事件，kind 分布 `{confirmed_release: 638, revision: 15}` —— 与推导逐字吻合。

### 1.3 2024Q1 故事（源精度 Decimal 算术）【REPRODUCED】

2024-01-01 周期共 **31 个 vintage**（2024-04-25 → 2026-11-25），`release_time` = vintage 当日午夜 UTC，`retrieval_time` = 2026-12-16（confirmed）：

| 量 | 本人 SQL + Decimal 推导 | 产品 `three_timepoints` | U14 pin |
|---|---|---|---|
| 首次确认发布 | 2024-04-25，值 **22768.866** | first_release=2024-04-25 / first_value=22768.866 | 22768.866 / 2024-04-25 ✓ |
| 首次后续修订 | 2024-05-30，值 **22749.846** | revision_cutoff=2024-05-30 / revision_value=22749.846 | 22749.846 / 2024-05-30 ✓ |
| 修订 delta | `Decimal(repr(22749.846)) − Decimal(repr(22768.866))` = **−19.020** | delta=−19.02（float(Decimal)） | −19.020 ✓ |
| before_cutoff | 首次发布 − 1 天 = **2024-04-24** | before_cutoff=2024-04-24 | — |
| 链 delta（latest−first） | 23115.975 − 22768.866 = **347.109** | `build_revision_chains` delta=347.109，n_vintages=31 | — |
| verified | 双确认 + delta 可得 → True | verified=True | — |

**archiveBefore = 2023-04-26 的独立解释**：u14 pin 的 `archiveBefore` 对应 **2023Q1**（period 2023-01-01），其首次确认发布 = **2023-04-27**，减一天 = **2023-04-26**。本人从 SQL 独立推出，与 pin 吻合（此前摘要中曾误记为 2024Q1 的 before，现更正：2024Q1 的 before 是 2024-04-24，2023Q1 的 before 才是 2023-04-26）。
**archiveToday = 2026-12-17** 是 harness 写死的归档 cutoff 字面量（非「今天」，非漂移），本人确认其为固定常量。

### 1.4 代理增长序列（archive-only）【REPRODUCED】

`gdp_real_growth` / USA：**66 行 / 66 周期（1960–2025），全部 `release_time == retrieval_time`，confirmed = 0**。

- `replay_at_cutoff(px, 2026-12-16)`：`archive_state = unavailable`，`confirmed_release_count = 0`，`n_ok = 0`，所有 selection 状态 = `no_confirmed_release`。
- `vintage_marks`：66 周期全部 `n_vintages == 1` → `tl_multi = []`。
- **cutoff 控件不出现的独立解释**：`ui/renderers/provenance.py:582-680` 的门控 —— `tl_multi` 为空 → 仅 info「No multi-vintage period」；即便有多 vintage，`tl_modes` 为空（无 confirmed）→「archive-only, never enters replay」info。`st.radio("Cutoff", key="timeline-cutoff-mode")` **仅在 `tl_modes` 非空时渲染**。故代理序列 `cutoffRadio=false` 是**正确语义**，非缺陷。（数据/函数层 + 静态门控验证；浏览器层断言归 Main harness。）
- `build_timeline(px)`：66 事件全 `stored_update`，0 confirmed。

### 1.5 Overview 卡片与 latest-updates feed 【REPRODUCED】

**USA latest-vintage（SQL max-vintage join）= 2847 行 / 2847 组**（每指标单源）。

**卡片**（本人独立实现 `latest_observed` + `consecutive_prior`「恰好一个频率步长、无跨缺口比较」+ `Decimal(repr)` 差）：

| 经济体 | 指标 | SQL 最新值@周期 | 前值@周期 | delta | pin 值 / caption | 产品字符串 |
|---|---|---|---|---|---|---|
| USA | gdp_real_growth | 2.16138195623856@2025 | 2.79318715363841@2024 | −0.63180519739985 | 2.16 / −0.63 pp | `2.16 % per year` · `2025-01-01 · -0.63 pp vs 2024-01-01 (down)` ✓ |
| USA | cpi_inflation | 2.94952520485207@2024 | 4.11633838374487@2023 | −1.16681317889280 | 2.95 / −1.17 pp ✓ |
| USA | unemployment_rate | 4.198@2025 | 4.022@2024 | +0.176 | 4.2 / +0.18 pp ✓ |
| USA | policy_rate | 3.75@2026-09-01 | 3.63@2026-08-01 | +0.12 | 3.75 / +0.12 pp ✓ |
| BRA | gdp_real_growth | 2.2857464902475@2025 | 3.41931516501906@2024 | −1.13356867477156 | 2.29 / −1.13 pp ✓ |
| BRA | cpi_inflation | 5.01675279604836@2025 | 4.36746407652336@2024 | +0.64928871952500 | 5.02 / +0.65 pp ✓ |
| BRA | unemployment_rate | 5.97@2025 | 6.801@2024 | −0.831 | 5.97 / −0.83 pp ✓ |
| BRA | policy_rate | 无值行 | — | — | Unavailable | reason=`No observations served for this economy. The catalog covers USA only.` ✓ |

8/8 卡片：本人 SQL 算术与 pin 数值一致，且产品 `overview_cards` 输出字符串与 pin **逐字**一致。

**Feed**（本人独立算法：按组取 `(vintage,release,retrieval)` 最大行；recency = confirmed 发布日否则 stored vintage；按 `(recency,economy,indicator,period)` DESC，cap 8）：
top-8 全部为 `policy_rate_international` 的 **stored_update**，recency=**2026-12-16**，周期 2026-11→2026-04，值 3.875×3 + 3.625×5。产品 `build_latest_updates` top-8 与本人 SQL top-8 **逐项相等**（`n_confirmed=0, n_stored=8`）。
**独立解释**：年度 WB 指标 vintage 停在 2026-09-10，而 BIS 月度 `policy_rate_international` vintage=2026-12-16（最近导入），故 recency 最大者全是该指标的 stored 更新；GDPC1 confirmed 2026-11-25 < 2026-12-16 排不进前 8。这与 harness `maxRecency=2026-12-16 / paintedRows=8` 一致。

### 1.6 CPI 修订链（浮点伪影）【REPRODUCED】

`cpi_inflation` / USA：**31 个多 vintage 周期，每周期 2 vintage**。latest−earliest 的 `Decimal(repr)` 差 ∈ **{−1E-13, −1E-14, −1E-15}**（按周期不同），全部 |delta| < 1e-10。u09 pin 对**其所列各周期**钉 `deltaRepr="-1e-14"` —— 本人逐周期比对，**31/31 吻合**。
> 自我披露：本人最初过度泛化为「所有周期 delta 都是 −1e-14」，实测发现伪影按周期异质，已修正为逐周期比对（见 §6 分歧/自错 #2）。产品 `build_revision_chains` 产 66 链（31 多 vintage + 35 单 vintage delta=None），多 vintage 链 delta 与 pin 逐周期吻合。

### 1.7 replay / revision 语义与 history==chart==CSV 【REPRODUCED】

对 GDPC1 全 319 组，在四个 cutoff 跑 `replay_at_cutoff`，并比对 `replay_history_rows` / `replay_export_csv`(19 列) / `chart_traces(selected_rows)`：

| cutoff | 2024Q1 状态 | 2024Q1 值 | archive_state | history==CSV==chart |
|---|---|---|---|---|
| 2024-04-24 | after_cutoff | None（CSV 空串，chart 无该点） | incomplete | ✓ |
| 2024-04-25 | ok | 22768.866 | incomplete | ✓ |
| 2024-05-30 | ok | 22749.846 | incomplete | ✓ |
| None（latest） | ok | 23115.975 | available | ✓ |

- **UTC 日 inclusive 边界**：发布日当天（2024-04-25）available；前一天（2024-04-24）excluded。
- `build_replay_timeline` parameters 与 `three_timepoints` 一致（before/first/revision/delta/verified）。
- 三时间点在各自 cutoff 经 U10 引擎重放，verdict 复用而非重导。

### 1.8 活体 API 全分页交叉验证（env1 :8002）【NEWLY-EXECUTED】

`httpx trust_env=False` 仅回环；`limit=500` 全分页：

| 查询 | X-Total-Count | 实取 | 与克隆 SQL 身份多重集 |
|---|---|---|---|
| GDPC1 USA 全 vintage | 638 | 638 | **相等** |
| gdp_real_growth USA latest | 66 | 66 | 全 release==retrieval ✓ |
| USA latest_vintage=true | 2847 | 2847 | **相等** |

- `/health` = `{status: ok, data_mode: database}`。
- `/dataset-revision` = `mp_refactor_20261217_r102env1.1613075:49809`，generation 49809。
- `/diagnostics` 嵌套 sentinel：`normalized_observations=16065 / alembic_head=c3d4e5f6a7b8 / preserved_md5=4e1bbcfd…` **与本人克隆 SQL 完全一致**；`alias=r102-env1 / dbname=mp_refactor_20261217_r102env1 / host_tail 长度 9（≤12）`。
- **feed 链路**：feed(SQL) == feed(API) == 产品 feed top-8。

### 1.9 与 U16.7 / harness pin 的差异独立解释 【REPRODUCED / NEWLY-EXECUTED】

1. **16 表/56,833 vs 13 表/56,831**：口径差（§1.1），非漂移。
2. **referenceRows=3197 vs USA latest 2847**：本人实测 USA **全 vintage** 行数 = **3197**。harness `overviewFeedReference()`（`smoke_browser.js:6849`）用查询参数 `vintage_mode=latest`，但 **`vintage_mode` 不是 API 参数**（`routes.py` 仅有 `latest_vintage`；grep 全 `src/` 零命中）→ FastAPI 静默忽略 → 该 reference 实际分页**全部 3197 行**再客户端按组取最大。其结果语义仍有效（组内 max），但**并未行使服务端 `latest_vintage` 路径**；本人 C4 直接验证了服务端路径（2847，多重集相等）。**这是 harness 的一处口径瑕疵（非产品缺陷），新发现并记录。**
3. **CPI delta 异质**（§1.6）：pin 按周期钉，本人逐周期吻合。
4. **archiveBefore/archiveToday**（§1.3）：2023Q1 before=2023-04-26；archiveToday 为写死字面量。

---

## 2. B2 —— 哨兵修复未改任何经济计算 / import 行为保持 / 双环境

### 2.1 research.py 一行 import 行为保持 【REPRODUCED】

- R10.1 增量 diff（`git diff --stat R09..HEAD`）：**恰 4 文件 +97/−9**（`checks.md` +58、`smoke_browser.js` +24/−9 区间、`research.py` 2 行、`test_import_boundaries.py` +22）。
- `research.py:74`：R09 `from macropulse.analysis import aggregation as aggregation_kernel` → HEAD `import macropulse.analysis.aggregation as aggregation_kernel`。**唯一改动行**。
- 本人构造 R09 scratch 副本（`B/r09pkg/`，仅替换 research.py 为 R09 版），对 HEAD 与 R09 各跑 **125 项手工推导数值检查**（`B/b2_numeric.py`：配对 / 回归 OLS（Fraction 精确 oracle）/ 年度政策 / 聚合 / manifest / sample_identity sha256 独立重算 / resolve_latest 25 次洗牌 / confirmed_publication 跨偏移代理 / complete_12 月度配对等）。
- 结果 blob `head_numeric.json` 与 `r09_numeric.json` **逐字节相同（3035 bytes，125/125）**，`cmp` 确认 `BYTE_IDENTICAL`。两次运行均断言 `macropulse.__file__` 根正确。
- **结论：该 import 改动行为保持，未改任何经济计算。**
- 焦点测试 `tests/test_import_boundaries.py`：**9 passed**（本人新跑，`PYTHONDONTWRITEBYTECODE=1 -p no:cacheprovider`，无仓库写入）。

### 2.2 独立 AST + Tarjan 环扫描（1→2→1）【REPRODUCED】

本人自有实现（`B/scc_scan.py`，静态模块名边约定；BASE/R09 树用只读 `git archive` 提取到 scratch）：

| 变体 | 模块数 | 非平凡 SCC | 成员 |
|---|---|---|---|
| BASE | 95 | **1** | `views / views.labels / views.regression`（既有） |
| R09 | 113 | **2** | 上述 + `analysis / analysis.research`（新环） |
| HEAD | 113 | **1** | 仅既有 `views/labels/regression` |

- BASE 无 `analysis/research.py`（analysis 包 R09 才引入）。
- **SCC 1→2→1 声明独立复现**；R09 新环在 HEAD 已消。
- **N6 约定注记**（与 Agent A 一致但本人独立表述）：静态模块名边消环 ≠ 运行时父包初始化边消失 —— `import macropulse.analysis.aggregation` 运行时仍先执行 `analysis/__init__.py`（其 re-export research）。但 HEAD 的 research 不再 `from macropulse.analysis import aggregation`（那会要求半初始化 facade 的属性），故运行时链可正常完成；本人 125 项数值检查在 HEAD 全过即其行为佐证。门禁「No new cycle」按**静态模块名边**口径已满足。

### 2.3 哨兵 alias / normalized_observations / alembic_head 对应服务库 【REPRODUCED】

- `api/snapshot.py:110-140` `/diagnostics`：sentinel 由**服务自身绑定 engine**（`session_factory.kw.bind`）活读，非客户端供靶。
- `views/client.py:467 diagnostics()` = GET `/diagnostics`；`ui/renderers/provenance.py:758` 点击门控，渲染时零连接、零自建 engine。
- `ops/db_sentinel.py` allowlist：`alias/branch/host_tail(≤12)/dbname` 恒在；`alembic_head/normalized_observations/preserved_md5` 廉价可得才含；**绝不**含密码 / 用户名 / URL / 完整主机名。
- 本人 C1 实测：env1 sentinel 数据指纹 == 本人克隆 SQL；`alias=r102-env1 / dbname=…r102env1` 与克隆 `…r102b` **按设计不同**（不同库名/别名，同一 staging 数据指纹）。对应关系成立。

### 2.4 双环境对比 【REPRODUCED / NEWLY-EXECUTED】（Main 供数，本人独立判定）

数据源：`main/env2-results.json`（43,513 B）+ `main/runid-crossover.json` + 成对 artifact。**Main 仅供数据，结论由本人独立作出**；本人对 env2 仅做**只读 loopback GET（:8003）**，未写入；克隆仅 SELECT 复核。脚本 `B/b2_inspect.py`、`B/b2_runid.py`（44/44）、`B/b2_f1.py`（12/12）。

#### 2.4.1 跨环境数据 parity（本人逐字段独立比对，不采信 `identical` 标志）【REPRODUCED】

- 自有脚本对 `cross_env_numeric_parity` **21 字段**逐一 canonical-JSON 比对：**恰 1 字段异 = `research_run_id`；20 字段全同**，与 Main 声明一致（本人独立复算）。
- `cross_env_snapshot_derived` env1 vs env2 **深度相等**；其 GDPC1 **653={confirmed_release:638, revision:15}**、`three_timepoints`（first 22768.866 / rev 22749.846 / delta −19.02 / before 2024-04-24）、USA proxy **66** —— **与本人 B1 独立 SQL 推导逐项吻合**。
- `snapshot-timeline-env1.json` vs `env2.json` **逐字节相同**（10,422 B，零差异）。
- `pins-env1` vs `pins-env2`：仅 `diagnosticsUrl`(端口) + `sentinel.alias` 异（身份字段），全部数据 pin 相同。
- `chain-trace` env1 vs env2：仅 `api_port/db/revision(namespace)/research_run_id` 异；`sample_points 349 / exclusions 311 / fit slope −0.26787067466874503 / intercept 21.850063067875148 / pairs_csv_sha 7da233a5… / regression_csv_sha b8dacd6a… / sample_id 2abb883d…` **全同**。
- **结论：除 `research_run_id` 外，所有经济/数据字段跨环境字节级一致。**

#### 2.4.2 `research_run_id` 差异根因 —— 本人独立重建 + 交叉复现 【REPRODUCED】

- **源码核实**：`research.py:1659-1679` specification 含 `snapshot`，`run_id = sha256(canonical_json(spec))`；`canonical_json = json.dumps(sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",",":"))`（`research.py:1536`）。snapshot pin 的 `namespace = dbname.oid`（`snapshot.py:54-71`，取 `pg_database` OID；**恢复副本得新 OID → 新 namespace，即便 generation 相同**）。
- **本人从每个环境自身 served 行独立重建 phillips 样本**（`b2_runid.py`，只读 GET :8002/:8003，X=unemployment_rate / Y=cpi_inflation，latest_vintage，全国别）：
  - 两环境各得 points **349** / exclusions **311** / fit ok n349 slope **−0.26787067466874503** intercept **21.850063067875148**；`sample_id` 均 **2abb883d…**；`pair_export_csv` sha256=**7da233a5…**、`regression_export_csv` sha256=**b8dacd6a…** —— 与记录逐项吻合（**本人计算，非采纳**）。
  - `run_id`：**产品 `research_manifest`** 与 **本人自有 `canonical_json`+`sha256`** 两路计算，env1 pin→**b67a8c38…**、env2 pin→**b68e556f…**，均与记录一致；两路 canonical-JSON 字节相等。
  - **交叉复现**：env1 样本 + env2 snapshot → env2 run_id；env2 样本 + env1 snapshot → env1 run_id；两环境 `sample_id` 相同、namespace 相异。**crossover 核心声明由本人独立重算复现**。
- **API 计数口径（自纠 #8）**：latest_vintage unemp **660** / cpi **660**（每组一行）；全 vintage unemp **660** / cpi **941**（= bundle `normalized_by_indicator`）。本人最初误以为 latest cpi=941，实测 latest=660、941 为全 vintage 表计数；已修正（不影响样本/parity，selector 内部取 max vintage）。
- **本人判定：接受为 intended 行为（实例级溯源绑定），非数值/可复现性缺陷。** `run_id` 绑定「物理数据集实例（`dbname.OID`）+ generation」这一**溯源事件**，而非纯内容哈希；两个隔离克隆即便内容字节相同也是不同物理实例 → run_id 必然不同，这正是溯源所需。**经济内容可复现性完整保留**（`sample_id` + 双 CSV sha256 + fit + 全部数据字段跨环境字节相同）。**注记（建议文档化）**：跨环境/跨克隆产物比对或 join **不得以 `run_id` 为内容等价键**，应以 `sample_id`+`csv_sha256` 为键（或对 snapshot namespace 归一化）；run_id 随物理库 OID 而定，**同库重启不变、异库必变**。

#### 2.4.3 排序与变更披露 —— 本人独立判定 【NEWLY-EXECUTED + REPRODUCED】

- **本人活体只读 GET 复核终态**：env1 `/diagnostics` normobs **16065** / md5 **4e1bbcfd…** / head c3d4e5f6a7b8，`/dataset-revision` generation **49811**；env2 normobs **16068** / md5 **874cabee…** / head c3d4e5f6a7b8，generation **49816**；两环境 health ok/database、alias r102-env1/env2。**与 bundle 披露终态逐项吻合**。
- **克隆仅 SELECT 复核**：normobs 16065 / raw 26577 / gen 49809 / md5 4e1bbcfd… **原封未动**，且 == env1 恢复后数据指纹。
- **算术自洽（本人核算）**：G20 norm 16065→16068(**+3**)、raw 26577→26583(**+6**，F3 `raw_rows_for_probe=6`)、gen 49809→49814(**+5**)；G21 shift 各 **+2**：env1 49809→49811、env2 49814→49816，**各环境行数与 preserved_md5 恢复到各自 shift 前基线**（env1 回 4e1bbcfd，env2 回 874cabee）。
- **本人判定：该排序对「双环境 parity」声明充分，但必须按时间索引限定范围。** 全部 env2 只读门禁（browser/identity/snapshot/chain）在 G20 写入**之前**完成，跨环境指纹相等在**该时点**断言（`pre_g20_cross_env_fingerprint_equal=true`；本人活体+克隆佐证 env1 恢复态 == 原始 staging）。G20 故意仅向 env2 写 3 探针行 → **G20 之后 env1/env2 preserved_md5 不再相等（4e1bbcfd vs 874cabee），Main 明确不再重新断言相等**——**有意且已披露**，非漂移。**必须陈述的限制**：parity 声明仅对 **pre-G20 原始态**成立；env2 现含 3 探针行（`account_ownership_pct`，quarterly），不再是原始副本；任何「env1/env2 数据相同」表述须限定到 G20 之前。generation 单调计数器两环境永久分叉（49811 vs 49816）属预期。本人 B1 克隆钉（16065/49809/4e1bbcfd）匹配 env1 恢复态与 env2 **pre-G20** 态，**不**匹配 env2 现态。

#### 2.4.4 G20 经验发现 F1/F2/F4 —— 本人独立机制复核与定级

- **F1 频率不对账【本人定级 P2 · R10.2 新增；机制 REPRODUCED，经验持久化 REUSED-VERIFIED】**：catalog `account_ownership_pct` 声明 **annual**（`catalog.py:281`）；`normalize.py:140-141` `frequency is None → infer_frequency(points)`，**从不与 catalog 声明频率对账**（对比 `seasonal_adjustment` 在 134-135 默认取 catalog）。本人离线反例（`b2_f1.py`，纯函数无 DB）：quarterly 形 payload（2031-01-01/2031-04-01，gap 3）喂 annual 指标 → **静默存 frequency='quarterly'，无异常无警告**；显式 `frequency='annual'` 可覆盖；annual 形 payload 存 annual。G20 经验持久化（Main）REUSED-VERIFIED。**影响**：stored frequency 被 `overview.consecutive_prior`（`overview.py:126` `consecutive_periods` 用 `latest["frequency"]`）与研究配对消费；`account_ownership_pct` **非 HEADLINE**（HEADLINE=gdp_real_growth/cpi_inflation/unemployment_rate/policy_rate），当前 staging 数据一致（本人 B1 已验）→ **无当前功能损坏**；属潜在摄入校验缺口，payload 形状漂移时静默误分类频率 → 破坏 cadence 相关逻辑。**P2**：不阻断当前宏观-only 发布；须修于未来多提供商生产化硬化。建议：推断频率与 catalog 声明对账（raise 或披露式 coerce）+ 摄入校验测试。工作量 **S**。
- **F2 闭合枚举【正向安全属性，非风险；机制 REPRODUCED，经验拒绝 REUSED-VERIFIED】**：`source_catalog.system` 为闭合 native PostgreSQL enum（`models.py:85 Enum(*SOURCE_SYSTEMS, name="source_system")`；迁移 `bcc78be651f0:85` sa.Enum fred/world_bank/ilostat + `b7e3f1a9c2d4` `ALTER TYPE source_system ADD VALUE IF NOT EXISTS 'bis'`）。本人离线核实 `SOURCE_SYSTEMS=(fred,world_bank,ilostat,bis)`、模型列 Enum enums 闭合、未知键不在词表。G20 经验：ungoverned provider 键被 DB 拒（**DataError，回滚事务，无 catalog 行**）REUSED-VERIFIED。**纵深防御**：dispatch `binding_for` + DB 闭合枚举双重拒绝。正向属性确认。
- **F4 摄入代理【佐证 E1；机制 REPRODUCED，经验 REUSED-VERIFIED】**：`normalize.py:179-180` `release_time=retrieval_time.date()  # documented proxy`、`retrieval_time=retrieval_time.date()` → release==retrieval 按构造（日粒度）。本人离线核实所有探针记录 release==retrieval；G20 经验探针行 release==retrieval REUSED-VERIFIED。**佐证本人 E1**（发布 vs 可交易时间未建模，P1 盘中保持）：新摄入序列以 retrieval 日为 release 代理，非发布时刻；staging GDPC1 的 release!=retrieval 系 U14 导入真实 ALFRED vintage 发布日，与此摄入路径不矛盾。

#### 2.4.5 Main 门禁计数的采纳边界

- G15 61 / G19 60×2 / G21 51×2 + 36×2（peak concurrency 24）/ G20 58 / browser 10/10 90 步：**归 Main 测量**。本人**不采纳其 check 计数为自身验证**；仅就本人可独立佐证者（跨环境 parity、derived==本人 B1、活体终态、run_id 交叉、克隆未动、F1/F2/F4 机制）给出 REPRODUCED/NEWLY-EXECUTED。browser journeys 与全套门禁本人**未运行**（NOT-EXECUTED by me）。
- **与 Main 测量无分歧**：本人独立核对的所有数值（parity 字段、derived、算术、活体指纹、run_ids、CSV/sample 哈希）与 Main 记录**逐项一致**；唯一更正为本人自错 #8（latest vs 全 vintage 计数口径），非 Main 测量错误。

### 2.5 文件 SHA-256 独立佐证 【REUSED-VERIFIED】

本人 `shasum -a 256` 实测三文件，与 `evidence/R10.1/checks.md` 声明**逐字一致**：
`smoke_browser.js 5febe9b7…`、`research.py e84467b5…`、`test_import_boundaries.py 5175c01e…`。
checks.md 的 3371 passed / 浏览器 25 会话 239 步等数字归 Main，本人**不采纳为自身证据**，仅佐证可独立核对的部分（哈希、克隆钉、9 边界测试、SCC）。

---

## 3. B3 —— 21 项风险台账（13 字段）+ 五项原始 P1 独立再判

### 3.0 五项原始 crosswalk P1 的独立再判（不继承范围性非阻断结论）

> 原始严重度取自 `AUDIT_CROSSWALK.md`：A1·P1 / E1·P1 / T1·P1 / S1·P1 / S2·P1。
> 本人**不继承** Agent A 在 R10 的范围性降级，亦**不为抬分而降级**；以下每项均由本人 HEAD 反例/探针独立定级。

| 原 ID | 原级 | 本人 HEAD 独立证据 | 本人现级 | 理由 |
|---|---|---|---|---|
| **A1** 分页截断 | P1 | 21 项 MockTransport 反例全过：101 宣布/100 服务→raise、drift/disappeared/oversized/overrun/dup-identity/early-empty/non-list/negative-total/revision 三态/坏身份 全部正确拒绝 | **P3** | 原始 P1 失效模式（静默截断）在 HEAD **已被反例证明修复**；残留仅 `offline_legacy` MockTransport 豁免（测试专用异味，非 Mock 传输不豁免，本人探针证实）。降级因**失效模式已消**，非范围话术。 |
| **E1** 发布 vs 可交易时间 | P1 | 探针：同一 UTC 日 00:30Z 与 23:30Z 两发布在该日 cutoff **均 available** → 盘中发布-可交易时刻**未建模**；`align_publication_to_session` 存在但隔离于宏观、合成不构成授权 | **P1（盘中/生产）** | 失效模式仍在，**不降级**。阻断未来盘中/实盘范围；不阻断当前宏观-only。 |
| **T1** 测试库靶向/抖动 | P1 | 探针：partial config → `TargetRejectedError`（连接前 fail-closed）；三 guard 全缺→skip；`DEDICATED_DB_MODULES` 正确；`worker_` 与 `suite_` 命名分离 | **P3** | 原始 P1（误靶向/抖动）由 fail-closed 守卫**已消**；残留 `create_all` 掩盖归 N2、惰性 URL 归 N7。 |
| **S1** 付费边界/超时 | P1 | `LLM_TIMEOUT_MAX=250`，名义 275 < client `BRIEFING_TIMEOUT=300`；但 `llm.py:424-425` slow-drip 总时限 watchdog「deferred R08 debt」注释**仍在**；`ops/scripts` 中 `pending_reconcile` 对账 worker **零引用** | **P1（付费启用）** | watchdog/对账两项 defer **从未落地**，**不降级**。付费一旦生产启用即阻断；当前付费关闭不阻断。 |
| **S2** 上游细节泄漏 | P1 | 探针：递归按值脱敏（URL/bearer/sk-/赋值/嵌套/env 密钥）全红act；`_json_record` 异常串脱敏；哨兵活体脱敏 C1 通过；llm 闭合错误面 | **P3** | 主泄漏面已闭合。残留 `client.py:188-189` 错误文本含 `base_url + response.text[:200]`（base_url 为回环非密；body 摘录在服务自身错误面闭合前提下为条件性残留）。降级因主失效模式已闭合。 |

### 3.1 完整 21 项台账（§10E 口径）

> 字段：① 原 ID ② 原级 ③ file:line ④ 可复现条件 ⑤ 影响面 ⑥ 本人独立发现 ⑦ 现级 ⑧ R10.1 已解? ⑨ 阻断当前功能发布? ⑩ 阻断未来多资产生产化? ⑪ 建议修复 ⑫ 工作量 ⑬ 优先级+责任阶段。
> 「现级」为本人 HEAD 独立定级；R10.1 仅动 4 文件，故仅 N6/M6、§2/N3、A4 三项可被判已解。

#### P1 族（5）

**1. A6 · 资产身份仅宏观**
① A6 ② P1（多资产） ③ `db/models.py:206 uq_observation_identity`；`catalog.py FREQUENCIES` ④ 同 symbol 双 venue 一行源服务两 venue → 身份碰撞；`country_iso3` NOT NULL+FK；无 daily/intraday ⑤ 多资产/股票身份不可存储 ⑥ 本人 P3-base 反例实测：persisted 身份列 `[indicator_id,country_iso3,period,vintage,source_id]` 无 venue/listing，`country_iso3` nullable=False，FREQUENCIES 仅 monthly/quarterly/annual ⑦ **P1（多资产）** ⑧ 否 ⑨ 否（宏观身份按 source 唯一，当前无损坏） ⑩ **是** ⑪ schema 身份维度+频率扩展+专门多资产单元 ⑫ **L** ⑬ P1 · 多资产生产化单元。

**2. E1 · 生产盘中时间语义**
① E1 ② P1 ③ `views/replay.py:306 replay_at_cutoff`（UTC 日）；`features/releases_timeline.py:1058 align_publication_to_session` ④ 同日不同时刻发布均 available（本人探针） ⑤ 盘中/实盘决策不可表达 ⑥ UTC 日粒度截断仍在；合成 session 对齐隔离、非生产授权 ⑦ **P1（盘中）** ⑧ 否 ⑨ 否 ⑩ **是** ⑪ 真实交易所日历+时段对齐+盘中语义 ⑫ **L** ⑬ P1 · 多资产/盘中单元。

**3. S1 · 总时限 watchdog + pending_reconcile 对账 worker**
① S1 ② P1 ③ `briefing/llm.py:424-425`（defer 注释）、`:81 LLM_TIMEOUT_MAX=250`；`views/client.py:38 BRIEFING_TIMEOUT=300`；`ops/scheduler.py`（仅 next_run_at/run_forever） ④ slow-drip 服务器拉伸总墙钟；未知超时留 pending_reconcile 无 worker 对账 ⑤ 付费生产启用 ⑥ 两项 defer R08 从未落地（grep 零 pending_reconcile worker）；竞态仅 5 线程 ⑦ **P1（付费）** ⑧ 否 ⑨ 否（付费关闭） ⑩ **是（付费生产）** ⑪ 落地总时限 watchdog + 对账 worker + 多进程竞态 ⑫ **M** ⑬ P1 · 付费启用前置单元。

**4. N1 · 版本未 bump（云端 stale-wheel）**
① N1 ② P1 ③ `pyproject.toml:7 version="0.1.6"`；`app/dashboard.py:64-76` 无保护导入 15 新模块 ④ 云端装旧 wheel → 新模块 ImportError ⑤ 云端部署 ⑥ 本人实测版本仍 0.1.6，dashboard 顶部裸导入 renderer 模块 ⑦ **P1（云部署）** ⑧ 否 ⑨ 否（非部署） ⑩ **是（云部署）** ⑪ bump 版本 + wheel-proof + 保护导入 ⑫ **S** ⑬ P1 · 部署前置。

**5. N6/M6 · 新增 analysis SCC**
① N6/M6 ② P1 ③ `analysis/research.py:74`；`analysis/__init__.py` facade ④ R09 research↔facade 静态环 ⑤ 门禁「No new cycle」 ⑥ **本人自有 Tarjan 复现 1→2→1，HEAD 环已消**（§2.2） ⑦ **已解（closed）** ⑧ **是** ⑨ 否 ⑩ 否 ⑪ 无需（已消环）；保留运行时父包初始化注记 ⑫ **—** ⑬ 已关闭 · R10.1。

#### P2 族（7）

**6. §2 哨兵 harness 契约漂移（N3）**
① N3/§2 ② P2 ③ `scripts/smoke_browser.js:7256 runSentinelSession`；`ui/renderers/provenance.py:758` ④ R09 harness 不点击「Load service diagnostic」→ stJson 永不出现 → 哨兵会话必败 ⑤ 哨兵浏览器回归面 ⑥ **HEAD 已补显式点击 + 点击前 no-JSON/no-connection 断言 + `parsed?.sentinel ?? parsed`**，本人逐行核实；Main R10.1 db-sentinel 4 步过 ⑦ **已解** ⑧ **是** ⑨ 否 ⑩ 否 ⑪ 无需 ⑫ **—** ⑬ 已关闭 · R10.1。

**7. T3 · 111 静态等待**
① T3 ② P2 ③ `scripts/smoke_browser.js`（`waitForTimeout`） ④ 静态睡眠致 flake/慢 ⑤ 浏览器门禁稳定性 ⑥ 本人 HEAD 实测 `waitForTimeout` = **110**（R10.1 移除哨兵 1200ms 一处）；仍大量存在 ⑦ **P2** ⑧ 否 ⑨ 否 ⑩ 否（但不得称「浏览器门禁稳定」） ⑪ 事件驱动等待替换静态睡眠 ⑫ **M** ⑬ P2 · harness 维护。

**8. A2 · renderer 复杂度门禁文档缺失**
① A2 ② P2 ③ 六个 `ui/renderers/*.py`；`docs/`（无逐项复杂度理由） ④ new>15/depth>5 需逐项理由+直接测试，未见文档 ⑤ 维护性 ⑥ 本人 grep docs/ 仅 CoBuildLog/decisions 泛提 complexity，无六 renderer 逐项门禁文档 ⑦ **P2** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 补复杂度门禁逐项理由+直接测试 ⑫ **S** ⑬ P2 · 文档/维护。

**9. A4 · 哨兵回归面失效**
① A4 ② P2 ③ 同 §2/N3 ④ 哨兵面静默失效 ⑤ 回归覆盖 ⑥ 与 N3 同源，HEAD 点击门控修复后回归面恢复可达 ⑦ **已解** ⑧ **是** ⑨ 否 ⑩ 否 ⑪ 无需 ⑫ **—** ⑬ 已关闭 · R10.1。

**10. N2 · 模型/迁移列类型分歧**
① N2 ② P2 ③ `db/models.py:294-296 BriefingClaim.briefing_run_id`（无显式类型→推断 Integer）vs `alembic/versions/bcc78be651f0_initial_schema.py:49 sa.BigInteger`；`tests/conftest.py:86-95 create_all` ④ 测试库(create_all)与迁移库对同表发布不同列类型 ⑤ schema parity ⑥ 本人实测：模型该列无显式类型、迁移 BigInteger、`test_db_models.py` BigInteger 断言 **0**；`BriefingPaidLedger.briefing_run_id` 显式 BigInteger（作者知问题仅修新表） ⑦ **P2** ⑧ 否 ⑨ 否（当前量 Integer 未溢出） ⑩ 否（但须补 parity 测试否则永不被门禁发现） ⑪ 显式列类型 + 列类型 parity 测试 ⑫ **S** ⑬ P2 · db/models 维护。

**11. N4 · numpy/pandas 未声明测试依赖**
① N4 ② P2 ③ `pyproject.toml:12 dev=["pytest>=8","ruff>=0.6"]` ④ 全套依赖契约外 numpy/pandas ⑤ 「可从声明依赖复现全套」 ⑥ 本人 grep pyproject 无 numpy/pandas ⑦ **P2** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 声明测试依赖 ⑫ **S** ⑬ P2 · 构建/依赖。

**12. P2-2 · 身份约束缺 venue**
① P2-2 ② P2 ③ `db/models.py:206`（同 A6） ④ ZZTEST 同 symbol 双 venue 碰撞 ⑤ 多资产身份 ⑥ 与 A6 同源，本人反例证实 ⑦ **P2** ⑧ 否 ⑨ 否 ⑩ **是**（与 A6 同） ⑪ 同 A6 ⑫ **L** ⑬ P2（多资产阻断归 A6）· 多资产单元。

#### P3 族（9）

**13. E4/M5 · assembly 显示标记无 parity 测试**
① E4(M5) ② P3 ③ `views/assembly.py:74-104 provenance_rows`；`tests/test_views.py:283-311` ④ 显示标记与 resolve_latest 无 parity 测试 ⑤ 维护性/语义混淆风险 ⑥ **M5 精化在 HEAD 成立**：`is_latest_vintage` 仅 DISPLAY FLAG，按周期 max-vintage 字符串计算，与行序无关（本人 B10：洗牌不变，319 标记==319 周期），**绝不**喂 resolve/replay；已有行为测试但无 resolve_latest parity 测试（test_views 不 import resolve_latest） ⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 补「显示标记 vs 选择器」语义文档+边界测试（注意二者**应当**在 eligibility 过滤下分歧，非字面 parity） ⑫ **S** ⑬ P3 · views 维护。

**14. T2 · 48 行子串断言未迁移**
① T2 ② P3 ③ `tests/test_u16_7_releases_timeline.py:2074-2078`（残留子串）等约 19 文件 ④ 源串式断言脆弱 ⑤ 测试可维护性 ⑥ 本人实测该处仍 `"import streamlit" not in src` 等子串断言；中央 AST 检查器已 RESOLVED，全量迁移 partial ⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 迁移残留子串到 AST ⑫ **M** ⑬ P3 · 测试维护。

**15. M1 · load_rows 零覆盖**
① M1 ② P3 ③ `tests/r09_market_fixture.py:266 load_rows` ④ ISO 字符串输入静默失败/未捕获异常 ⑤ 扩展接缝证明 ⑥ **本人新反例**：`grep -c load_rows tests/test_r09_point_in_time.py = 0`（零覆盖）；ISO-string day → **静默 unavailable**（无类型警告）；ISO-string event → **AttributeError**（'str' no 'utcoffset'，非 ValueError）；string value "10" → 边界**未验证接受**，下游 quote() TypeError ⑦ **P3** ⑧ 否 ⑨ 否 ⑩ **是（削弱扩展性证明）** ⑪ load_rows 类型硬化 + 接缝测试 ⑫ **S** ⑬ P3 · 多资产前置接缝。

**16. M2 · harness 报告层缺陷**
① M2 ② P3 ③ `scripts/smoke_browser.js:7501`（`results.length < 23` 过期阈值）、`:7533` flow 标志缺 u167 ④ 报告阈值过期/flow 标志遗漏 ⑤ 报告完整性（非功能） ⑥ 本人 HEAD 实测：`:7501` 仍 `<23`（R10.1 另加 `:7502 SENTINEL<24`）；`u167ReleasesTimelineFlow` grep **零命中**（仍缺） ⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 修阈值+补 u167 flow 标志 ⑫ **S** ⑬ P3 · harness 维护。

**17. M3/P3-1 · R03 mock-ledger 缺失 / R09 探针无 artifact**
① M3/P3-1 ② P3 ③ `evidence/R03/`（无 mock-ledger.md） ④ 指名强制 artifact 缺失 ⑤ 证据完整性 ⑥ 本人 `ls evidence/R03/` 实测无 mock-ledger.md（实质内容在 checks/contract） ⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 记录缺口（不得回填他单元证据） ⑫ **S** ⑬ P3 · 证据治理。

**18. P3-2 · fixture 输入硬化**
① P3-2 ② P3 ③ `tests/r09_market_fixture.py`（eligible/adjusted/quote/select_vintage/load_rows） ④ zero/neg/NaN/错类型价格、 malformed event ⑤ 测试助手（非产品） ⑥ 本人重跑 adapt 反例：equity zero/neg/NaN eligible=**accepted**；fx zero/neg→ValueError、NaN→InvalidOperation；negative/string revision 单候选 accepted；mixed revision types→TypeError；naive published_at→False ⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否（测试助手） ⑪ fixture 输入校验 ⑫ **S** ⑬ P3 · 测试助手。

**19. N5 · PROFILE_REGISTRY 死赋值**
① N5 ② P3 ③ `app/dashboard.py:120` ④ 赋值后无使用 ⑤ 死代码 ⑥ 本人 grep app/ + ui/ 无其他使用 → 死赋值确认 ⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 删除或使用 ⑫ **S** ⑬ P3 · 清理。

**20. N7 · 遗留测试 URL 夹具（inert）**
① N7 ② P3 ③ `tests/test_u14_alfred_history.py:763`（硬编码 `macropulse_test` URL） ④ 惰性（import 被 monkeypatch，不建连接） ⑤ 测试卫生 ⑥ 本人实测该行仍在；惰性不构成连接风险 ⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 移除遗留 URL ⑫ **S** ⑬ P3 · 测试卫生。

**21. N8/§0.2 · 授权溯源未落盘**
① N8 ② P3 ③ `docs/decisions.md:163`；`evidence/R10/readiness.md §0.2` ④ 授权溯源记录缺口 ⑤ 记录完整性 ⑥ Main 已在 readiness §0.2 显式记录（不追溯补写他人文件）；decisions.md 未回填 ⑦ **P3（部分缓解）** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 记录治理 ⑫ **S** ⑬ P3 · 证据治理。

### 3.2 台账汇总（本人 HEAD 独立口径）

- **P0 × 0**。
- 原始 21 项：**R10.1 已解 3**（N6/M6、§2/N3、A4）；**仍 open 18**。
- open 按现级：**P1 × 4**（A6/E1/S1/N1，均为**未来范围**阻断：多资产/盘中/付费/云部署）；**P2 × 5**（T3/A2/N2/N4/P2-2）；**P3 × 9**（E4-M5/T2/M1/M2/M3-P3-1/P3-2/N5/N7/N8）。
- **当前界定范围（宏观-only、非部署、付费关闭、不合并主分支）内：无 P0、无功能性阻断**；五项原始 P1 中 A1/T1/S2 的**原始失效模式已被本人反例证明在 HEAD 修复/闭合**（故降 P3），E1/S1 **失效模式仍在故保持 P1**（仅阻断未来范围）。
- **系统性模式**（本人独立复核同意）：「已披露但无人承接」—— E4/N2/N3/S1 watchdog 均曾披露移交但后续未承接；R10.1 终于承接了 N3/N6 两项。

### 3.3 R10.2 新增经验发现（ canonical 21 项之外，Main G20 供数 + 本人独立机制复核）

> 不改动 §10E canonical 21 项计数；以下为 R10.2 双环境/G20 轮新增，详见 §2.4.4。

- **F1 · 摄入频率不对账（本人定级 P2，新增）**：`normalize.py:140-141` 推断频率从不与 catalog 声明对账；quarterly payload 静默存于 annual 指标。本人离线反例复现机制；`account_ownership_pct` 非 HEADLINE、当前数据一致 → 无当前损坏；未来多提供商硬化须修。工作量 S。
- **F2 · 闭合 provider 枚举（正向安全属性，非风险项）**：`source_catalog.system` native PG enum 闭合（fred/world_bank/ilostat/bis），ungoverned 键 DB 层 DataError 拒绝、回滚、无残留行。纵深防御确认。
- **F4 · 摄入 release==retrieval 代理（佐证 E1，非新增风险）**：`normalize.py:179-180` 日粒度代理，强化本人 E1（P1 盘中）证据；不改变 E1 定级。

---

## 4. B4 —— 数值反例与破坏判别

### 4.1 破坏判别（`B/b4_sabotage.py`，13/13 通过）【NEWLY-EXECUTED】

每个「破坏者」实现与 HEAD 钉住语义在**具体反例**上产出**不同**答案，且产品答案经本人独立 oracle 验证：

| 破坏 | 钉住产品 | 破坏者 | 判别 |
|---|---|---|---|
| S1 错 vintage | latest 23115.975（SQL max） | earliest 22768.866 | ✓ 不同 |
| S2 错 delta 符号 | −19.02（rev−first） | +19.020（first−rev） | ✓ |
| S3 错精度 | Decimal −19.020；4.1−3.9 显示 `+0.2 pp` | float −19.020000000000437；伪影 0.19999999999999973 | ✓ 伪影不进显示 |
| S4 错 cutoff 含端 | 发布日当天 ok | strict-< 排除（空） | ✓ |
| S5 代理当 confirmed | archive unavailable / confirmed 0 | 66「confirmed」 | ✓ |
| S6 缺失当零 | partial_observed mean 15.0（2 观测） | 零填 2.5 | ✓ |
| S7 单位混用 | raise mixed_units | max-vintage 静默取 index 行 | ✓ |
| S8 E4 序依赖 | 20 洗牌全 raise conflicting_values | naive last-wins 随序变 [2.0,1.0] | ✓ |
| S8a 歧义源 | raise ambiguous_source | — | ✓ |
| S8b as_of 含端 | 23:59Z 当日 included | — | ✓ |
| S8b 无检索替代 | unknown release excluded（{}） | retrieval 替代 | ✓ |
| S9 E2 政策替代 | complete_12 该年**不产**（年预过滤） | partial_observed mean 15.0 | ✓ |
| S10 E3 导出链路 | CSV 值/状态/cutoff 链接 selection | 篡改值可被检出 | ✓ |

### 4.2 先前反例文件安全性审查 + 适配重跑 【REUSED-VERIFIED + NEWLY-EXECUTED】

- 审查 `r10_p3_counterexamples.py`：**离线、CPU-trivial、无 DB engine、无网络、无仓库写入**（仅 stdout JSON；import 模型元数据不建连接）→ **安全**，逐字复制到 `B/b4_p3_base.py` 适配重跑。
- HEAD 重跑记录（节选）：equity zero/neg/NaN eligible accepted；fx zero/neg ValueError、NaN InvalidOperation；string effective_at / None retrieved_at → AttributeError；negative/string revision 单候选 accepted；mixed revision TypeError；load_rows real-label refused；persisted 身份无 venue、country_iso3 NOT NULL；FREQUENCIES 无 daily/intraday。与 R10 记录一致，**P3-2/A6 族在 HEAD 仍 open**。

### 4.3 M5 精化复核 【REPRODUCED】

`assembly.py:74-104` `is_latest_vintage` 仅 DISPLAY FLAG（按周期 max-vintage，洗牌不变，319==319），**不**参与 resolve/replay 选择。M5「显示标记非选择器」精化在 HEAD **成立**。

---

## 5. 逐声明状态表

| 声明 | 状态 | 依据 |
|---|---|---|
| 克隆 13 表/56,831、gen 49809、head c3d4e5f6a7b8、normobs 16,065、md5 4e1bbcfd… | REPRODUCED | §1.1 亲自 SQL |
| GDPC1 653 = 638+15 | REPRODUCED | §1.2 |
| 2024Q1 first/rev/delta −19.020 / chain 347.109 / before 2024-04-24 | REPRODUCED | §1.3 |
| archiveBefore 2023-04-26（2023Q1） | REPRODUCED | §1.3 |
| 代理 66 stored / archive-only / 无 cutoff 控件 | REPRODUCED | §1.4 |
| USA/BRA 8 卡片值+caption | REPRODUCED | §1.5 |
| feed top-8 / USA latest 2847 | REPRODUCED | §1.5 |
| CPI 31 链 / delta 逐周期 | REPRODUCED | §1.6 |
| replay 四 cutoff / history==chart==CSV / inclusive | REPRODUCED | §1.7 |
| API X-Total-Count 638/66/2847 / 身份多重集 / sentinel / revision | NEWLY-EXECUTED | §1.8 |
| referenceRows 3197 = 全 vintage；vintage_mode 被忽略 | NEWLY-EXECUTED | §1.9 |
| import 一行行为保持（125×2 字节相同） | REPRODUCED | §2.1 |
| 9 边界测试 | NEWLY-EXECUTED | §2.1 |
| SCC 1→2→1 | REPRODUCED | §2.2 |
| 哨兵对应服务库 / 脱敏 | REPRODUCED | §2.3 |
| 三文件 SHA-256 | REUSED-VERIFIED | §2.5 |
| 双环境数据 parity（仅 research_run_id 异，20 字段全同 + derived 深度相等 + snapshot-timeline 字节相同） | REPRODUCED | §2.4.1 本人逐字段比对 |
| run_id 根因（spec 含 snapshot；namespace=dbname.oid）+ 交叉复现（本人重建样本+自有 sha256 两路） | REPRODUCED | §2.4.2 |
| run_id 判定：intended 实例级溯源绑定，非数值缺陷 | NEWLY-EXECUTED（本人判定） | §2.4.2 |
| 活体终态 env1 gen49811/16065/4e1bbcfd、env2 gen49816/16068/874cabee；克隆未动 | NEWLY-EXECUTED | §2.4.3 |
| 排序/变更披露判定：parity 限 pre-G20；post-G20 md5 不等属有意披露 | NEWLY-EXECUTED（本人判定） | §2.4.3 |
| F1 频率不对账机制（P2 新增）/ F2 闭合枚举 / F4 摄入代理 | REPRODUCED（机制）+ REUSED-VERIFIED（G20 经验） | §2.4.4 / §3.3 |
| Main 门禁计数 G15/G19/G21/G20/browser | REUSED-VERIFIED（仅可独立佐证者）/ NOT-EXECUTED（browser+全套由本人） | §2.4.5 |
| A1/T1/S2 原始 P1 失效模式已修/闭合 | NEWLY-EXECUTED | §3.0 探针 |
| E1/S1 保持 P1 | NEWLY-EXECUTED | §3.0 |
| 21 项台账 HEAD 再核 | NEWLY-EXECUTED / REUSED-VERIFIED | §3.1 |
| 破坏判别 13/13 | NEWLY-EXECUTED | §4.1 |
| M1 零覆盖 + ISO 反例 | NEWLY-EXECUTED | §3.1#15 |
| M5 精化成立 | REPRODUCED | §4.3 |
| checks.md 3371/浏览器 25 会话 | REUSED-VERIFIED（仅哈希/钉/9 测试/SCC 可独立佐证；其余归 Main，不采纳为自身证据） | §2.5 |

---

## 6. 分歧与自我披露（逐字保留）

### 6.1 本人 oracle 设计错误（自纠，非产品差异）

1. **complete_12 年度均值 oracle（压缩前）**：本人最初期望年度均值配对 (6.5, 13.0)；实际语义 `complete_12` 是**年预过滤**（`_complete_year_side`），配对仍**月度** → 12 对 (m, 2m) 完美拟合 slope 2 intercept 0 SSE 0。读 `research.py:1369-1412` 后修正期望（含 incomplete-year facts：observed_months 11、missing (12,)）。
2. **A6 过度泛化**：最初期望「所有 CPI 周期 delta = −1e-14」；实测伪影按周期异质 {−1E-13,−1E-14,−1E-15}，pin 按周期钉，逐周期 31/31 吻合。已修正检查。
3. **B6 链数**：最初期望 31 链；实际 `build_revision_chains` 产 66（31 多 vintage + 35 单 vintage delta=None）。已修正。
4. **时间戳格式**：SQL `iso()` 产 `+00:00`，API JSON 产 `Z`；本人 harness 归一化（非产品差异）。
5. **A1.overrun 夹具**：复用相同身份 → duplicate 先触发；改用不同身份隔离 overrun。
6. **S2 键名期望**：`{"token":"t"}` 不被脱敏（按**值模式**设计，非键名）；真实 env 密钥值由 `_configured_secrets` 等值捕获。已修正探针并记录该设计。
7. **S8 conflicting_values 夹具**：最初用两不同源 → ambiguous_source；改同源异值 → conflicting_values。
8. **cpi latest_vintage 计数口径（B2 双环境）**：本人最初期望 latest_vintage cpi API total=941；实测 latest=**660**（每组一行），**941 为全 vintage 表计数**（= bundle `normalized_by_indicator`）。已修正检查（latest unemp660/cpi660；全 vintage unemp660/cpi941）。不影响样本/parity/run_id（selector 内部取 max vintage，sample_id/fit/CSV 哈希均吻合）。**非 Main 测量错误，本人期望口径误设。**

### 6.2 与 harness / 既有记录的分歧（保留）

- **harness `vintage_mode=latest` 被 API 忽略**（§1.9#2）：reference 实分页全 3197 行客户端去重，未行使服务端 latest_vintage 路径。**新发现，非产品缺陷**；本人 C4 直接验证服务端路径。
- **archiveBefore 归属**：摘要曾误记 2024Q1 before=2023-04-26；本人 SQL 证实 2023-04-26 属 **2023Q1**，2024Q1 before=2024-04-24。更正保留。
- **A1/T1/S2 降级**：本人结论与 Agent A 的 R10 降级**表面一致**，但**独立 grounded**于本人 HEAD 反例（失效模式已消），**非继承**其范围性话术，**非为抬分**。E1/S1 本人**保持 P1 不降**。
- **M2 阈值**：R10 记 `:7493 <23`；HEAD 实测在 `:7501`（行号漂移），且 R10.1 新增 `:7502 SENTINEL<24`；u167 flow 标志仍缺。
- **与 Main 双环境测量无分歧**：本人独立核对的 parity 字段、derived 数值、变更算术、活体指纹、run_ids、sample/CSV 哈希与 Main 记录**逐项一致**；接受其 run_id 根因（本人独立重建+交叉复现佐证）。唯一更正为本人自错 #8（计数口径），非 Main 错误。本人**额外强调**（Main 已披露、本人判定为必须陈述的限制）：parity 仅限 pre-G20，post-G20 跨环境 md5 不等属有意。

---

## 7. 限制（Limitations）

1. **双环境 parity 按时间索引限定**：parity 声明仅对 **pre-G20 原始态**成立（本人独立复算 + 活体 + 克隆佐证）。G20 后 env2 含 3 探针行、preserved_md5 与 env1 **有意不等**（4e1bbcfd vs 874cabee），generation 永久分叉（49811 vs 49816）；Main 不再重新断言相等，本人亦不。env2 仅只读 GET，未写入；克隆原封未动。**browser journeys 与全套门禁本人未运行**（归 Main）；G20 经验持久化（F1/F2/F4 的 DB 层事件）归 Main，本人仅独立复核机制与终态。
2. **全套 pytest / 浏览器 harness 未由本人运行**（归 Main）；checks.md 的 3371/25 会话/239 步/1226.82s 等仅 REUSED-VERIFIED 中可独立佐证者（哈希、克隆钉、9 边界测试、SCC），其余**不采纳为自身证据**。
3. **浏览器层断言**（cutoffRadio=false、paintedRows=8、maxRecency、history==chart==CSV 的 DOM 层）本人在**数据/函数层 + 静态门控**验证；活体 DOM 归 Main harness。
4. **零出口/零付费**：仅 loopback env1；未触碰 :8000/:8001；未调用任何数据商/付费模型。
5. **Agent A 报告未作 oracle**：台账独立再判；N2/N3 等 landmark 仅用于定位，结论由本人实测。
6. **会话起始时间戳**锚定首个 scratch 产物（压缩前 transcript 路径失效，无法取精确首条）。
7. **N8 授权溯源**：Main 已在 readiness §0.2 记录，decisions.md 未回填（记录缺口仍在）。

---

## 8. 结论

- **B1 全部数值由本人从克隆库原始 SQL + 手工 Decimal 算术独立推导，55/55 与产品函数及活体 API 三方吻合**；与 U16.7/harness pin 的差异均获独立解释（口径差、vintage_mode 忽略、CPI 伪影异质、archiveBefore 归属）。
- **B2 证明 R10.1 的 research.py 一行 import 改动行为保持（125×2 字节相同）、SCC 1→2→1 独立复现、哨兵对应服务库且脱敏正确**；**双环境补完**：本人独立逐字段比对确认除 `research_run_id` 外全部数据字段跨环境字节一致；从各环境自身 served 行重建 phillips 样本（sample_id/fit/双 CSV 哈希吻合），以产品+自有 sha256 两路复现 run_id 并交叉复现，**判定 run_id 差异为 intended 实例级溯源绑定（namespace=dbname.oid），非数值/可复现性缺陷**；活体复核终态与变更算术自洽，**判定排序对 pre-G20 parity 充分、post-G20 md5 不等属有意披露须限定范围**；F1 频率不对账本人定级 **P2（新增）**、F2 闭合枚举正向属性、F4 佐证 E1。**与 Main 测量无分歧。**
- **B3 完成 21 项台账 13 字段独立再核**：R10.1 已解 3（N6/M6、N3、A4），仍 open 18；五项原始 P1 中 A1/T1/S2 失效模式已修/闭合（降 P3，独立 grounded），E1/S1 保持 P1（阻断未来范围）。**当前界定范围内无 P0、无功能性阻断。**
- **B4 破坏判别 13/13**，M5 精化成立，M1 零覆盖+ISO 反例新证。
- **本人独立结论与 R10 HOLD 后的 R10.1 纠正方向一致**：产品侧经济计算未被哨兵/import 修复改动，新环已消，哨兵回归面恢复；剩余 P1 均为**未来范围**（多资产/盘中/付费/云部署）阻断，须随附强制发布限制。**双环境 parity 已由本人独立判定补完（限 pre-G20 原始态）；全套 pytest / browser journeys 仍归 Main，本人不以其未跑冒充通过。**

---

*Agent B · R10.2 独立复现验证 · 工作结束 UTC `2026-12-18T08:16Z`（`date -u` 权威；含双环境独立判定补完）。*
*本文件为 Agent B 唯一独占仓库写入；全部脚本/JSON 见 scratch `R10.2/B/`。*