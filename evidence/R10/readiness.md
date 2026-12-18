# R10 · 最终独立验收 — 就绪度与门禁台账（Main）

> **最终判定：HOLD。强制门禁失败。未创建 R10 commit，未创建 R10 tag，未 push。**
>
> 本文件由 Main（最终独立验收负责人）撰写并拥有。Agent A 拥有
> `evidence/R10/independent-audit.md`，Agent B 拥有 `evidence/R10/reproduction.md`。
> Main **未重写、未合并、未代替** A/B 的独立报告；三者的分歧在 §7 显式保留。

---

## 0. 身份、基线与授权溯源

### 0.1 执行身份（执行前与执行后各核实一次）

| 项 | 值 | 核实方式 |
|---|---|---|
| 工作树 | `/Users/henryliu/Developer/macro-pulse-refactor-20261217` | `pwd` / `git worktree list` |
| 分支 | `codex/macropulse-refactor-20261217` | `git rev-parse --abbrev-ref HEAD` |
| RUN | `refactor-20261217` | 私有目录命名 |
| UNIT / MODE | `R10` / `A`（单单元） | 授权文本 |
| BASE | `809d8ba369dbc51396affc506c9e72c962c2954a` | `git rev-parse` |
| PREV | `d6442a8469857ad7512720be4a4b0ceb2b410ac8` | `git rev-parse HEAD` |
| PREV TAG | `macropulse/refactor-20261217/R09`（annotated，peeled == PREV） | 本地 + 远端双向核实 |
| HEAD tree | `cd342f1085e3cb802d3e833d1d78759efd34f70e` | `git rev-parse HEAD^{tree}` |
| 受审代码树 | **与 R09 完全一致**：`git diff --name-only HEAD -- src app tests scripts alembic pyproject.toml requirements.txt package.json .streamlit` → **0 行** | 执行前 / A 完成后 / B 完成后 / 收尾前共 4 次 |
| 允许的记录写入 | 仅 5 个 Main 自有状态文档被修改：`TASKS.md`、`STATUS.md`、`SESSION_STATE.md`、`docs/decisions.md`、`docs/CoBuildLog.md`；外加 4 个未跟踪的 `evidence/R10/*.md` | 收尾时 `git status --porcelain` |
| 原始项目 | `/Users/henryliu/Developer/macro-pulse` → `809d8ba [innovationlab-upgrade]`，**未修改、未切分支** | `git worktree list`（本会话禁止 `git -C <原始>`，改用 worktree 列表核实） |

- **BASE 是 PREV 的祖先**，其间 11 个 commit。远端分支 SHA == `d6442a8`。
- **受保护引用未移动**：`main` = `0d2fbbe9ec3394231bb990376dfd5d8136d10adb`；
  `innovationlab-upgrade` = `809d8ba…`。
- **R01–R09 + R05.1 + R08.1 共 11 个 tag 本地与远端全部存在、全部 annotated、peeled SHA 全部等于预期**：
  R01 `cac5889e…`/`b5917c92…`；R02 `5c32f780…`/`f010bfb9…`；R03 `fbe7662f…`/`aaf50a9f…`；
  R04 `5a52445a…`/`fb5c2b68…`；R05 `6e9b6825…`/`14901f6a…`；R05.1 `2e406935…`/`aef62947…`；
  R06 `c617cbd4…`/`4b728b6f…`；R07 `3a81ff08…`/`4bc23863…`；R08 `cd49b8de…`/`51066479…`；
  R08.1 `588bb94a…`/`a806178f…`；R09 `085bf9b7…`/`d6442a84…`。
- **R10 tag 本地与远端均不存在**（执行前核实；执行后仍不存在，见 §13）。
- 无 R10 既有 checkpoint / receipt / 未完成任务。hooks 全为 `.sample`，`core.hooksPath` 未设置，
  无 `.github/workflows`。
- 迁移链：`bcc78be651f0` → `c9af6b543047` → `f2a9c4e71b38` → `b7e3f1a9c2d4`（BASE / U16.7 head）
  → `a1b2c3d4e5f6`（r03_paid_ledger）→ **`c3d4e5f6a7b8`（r04_dataset_generation，当前唯一 head）**。

### 0.2 授权溯源 —— 对 Agent A 发现 N8 的正式回答

Agent A 在 `independent-audit.md` §5 N8 指出 `docs/decisions.md:163` 记载
"**R08 is the authorization terminus … NO R09/R10; await Codex independent re-verification**"，
并要求 Main 明示 R09/R10 的授权来源。Main 回答如下：

1. `docs/decisions.md:163` 是 **R08 执行时点**的历史约束记录，其语义是"R08 完成后不得自行续跑"。
   该记录**真实且未被篡改**，A 的引用准确。
2. R08 之后，用户**另行下达了两次显式授权**：
   - **R09 只读独立复验**（已完成，交付 PASS，无 P0/P1，留下四项观察）；
   - **R10 最终独立验收**（本次），其文本明确写明
     "**本次授权明确取代之前针对 R09 完成后停止的阶段限制**"。
3. 因此授权链为：**R08 终止点 → 用户显式授权 R09 → 用户显式授权 R10**。
   `decisions.md:163` 的阶段限制已被**后续用户授权**取代，而非被本单元自行解释绕过。
4. R10 的授权边界是**只读验收 + 记录**：禁止修改应用代码、测试、配置、迁移与既有 evidence；
   禁止部署、发布、合并、修改主分支。本次执行**严格遵守**（§0.1 的 0 行 diff 即为证明）。
5. **本条不构成对任何门禁失败的豁免。** 授权解决的是"能不能做 R10"，
   不解决"R10 是否通过"。后者由 §2 的实测结果决定，结论为 **HOLD**。

> 溯源 limitation：R09/R10 的授权文本存在于会话中，**未作为文件提交进仓库**。
> 这是记录完整性缺口（与 A 的 N8 一致），Main 在此显式记录，不追溯补写他人文件。

---

## 1. 执行摘要

- **Tier 1 / Tier 2 全部通过**；**Tier 3 完整浏览器 harness 这一强制门禁失败**。
- 全套整合 pytest **只运行一次**：**3370 passed / 0 failed / 0 skipped / 2 warnings，221.82 s**。
- 完整浏览器 harness **只运行一次**：**exit 1，passed=False，24/25 会话，1275.64 s**。
  失败点唯一且已定位到 `scripts/smoke_browser.js:7286`。
- **产品侧未发现 P0，未发现当前发布范围内的功能性阻断缺陷。**
  失败根因是 **测试基础设施契约漂移**（R04 引入、R08 原样保留），**不是产品缺陷**。
- 但契约明文：**"Stop at the first failed gate … Issue HOLD"**，
  且 **"A documented HOLD may record deferred scope, never waive failed mandatory gates"**。
  ⇒ **HOLD 成立，不因"产品没问题"而豁免。**
- 另有一项**质量门禁字面偏离**：新增 SCC `analysis ⇄ analysis.research`，
  违反 `QUALITY_GATES.md:7` "No new cycle"（A 的 N6，**Main 用自己的 Tarjan 实现独立复现**，见 §6 M6）。
- Agent A（1164 行）与 Agent B（457/457 检查）**均已完成并独立签署**，两者未互相引用结论。
- **未创建 commit / tag / push。** 剩余门禁一律记为 **NOT EXECUTED**（§4），绝不记为通过。

---

## 2. 强制门禁失败记录（脱敏反例，按契约保留）

### 2.1 门禁定义与执行参数

Tier 3 **完整**浏览器 harness，**仅运行一次**：
`ONLY` 过滤器**取消**、`MACROPULSE_SMOKE_SENTINEL=1`、`NO_CAPTURE=1`、
私有 pins 文件、私有 `EVID_DIR`、自有隔离实例。
任务 `biqhjnyhr`，起 **2026-12-18T04:50:11Z**，止 **05:11:26Z**。

| 指标 | 实测 |
|---|---|
| runner exit code | **1** |
| 墙钟 | **1275.64 s**（21 min 15 s） |
| `passed` | **False** |
| 记录会话数 | **24**（期望 **25** = 24 核心 + db-sentinel） |
| 总步骤 | **235** |
| 会话耗时合计 | **1 183 178 ms** |
| `briefingGenerationTriggered` | **False**（**零付费发送**） |
| `coldLoads` | 3 |
| `sentinelPanel` | **False** |
| 截图 / 录像 | **0**（`NO_CAPTURE=1`） |

### 2.2 脱敏反例（原文摘录，无凭据、无连接串、仅 loopback）

```
[2026-12-18T05:10:22.612Z] session db-sentinel (db-sentinel): navigating to http://127.0.0.1:8132
[2026-12-18T05:10:25.768Z] tab visited: Provenance view (exceptions=0 plotly=13 dataframes=20)
[2026-12-18T05:11:25.870Z] SMOKE FAILURE: locator.waitFor: Timeout 60000ms exceeded.
Call log:
  - waiting for locator('[data-testid="stExpander"]')
      .filter({ hasText: 'Database sentinel' }).first()
      .locator('[data-testid="stJson"]').first()
    at runSentinelSession (scripts/smoke_browser.js:7286:16)
    at async scripts/smoke_browser.js:7468:55
[2026-12-18T05:11:26.330Z] SMOKE RESULT: FAIL
```

计数守卫 `scripts/smoke_browser.js:7494`
`if (SENTINEL && results.length < 24) failed = true;` 因第 25 个会话未记录结果而触发。

### 2.3 24 个核心会话全部 individually PASSED

`cold-1/2/3`、`warm-switch`、`asset-block`、`u03-coverage`、`u04-overview`、
`u041-display-modes`、`u05-comparison`、`u06-indexed`、`u07-research-lab`、`u08-regression`、
`u09-revision`、`u10-replay`、`u11-briefing`、`u12-integration`、`u14-gdpc1`、`u15-gdp-rates`、
`u16-dashboard-ux`、`u163-overview-layout`、`u164-chart-comparison`、`u165-research-cases`、
`u166-country-profiles`、`u167-releases-timeline`。

- 每个会话 `passed=true`，`pageErrors=0`、`consoleErrors=0`、`failedRequests=0`。
- **唯一例外 `asset-block`**：27 console + 1 failedRequest 是**故意注入**的 Plotly 资源故障
  （`:4783` `context.route(/plotly/i, route => route.abort())`），其通过判据在 `:7352`
  被**设计性地**限定为 `summaryOk && noException`。**这是既有的、已声明的豁免，不是本次放宽。**
- Desktop **1440×900** 与 Mobile **390×844** 均覆盖；DOM、功能与几何断言全部保留；
  `u167` 跑满 **11 步**；`u167` 移动端断言无横向溢出。

### 2.4 根因 —— Main 独立确立，未继承任何先前结论

**产品正确，harness 期望过期。**

1. **BASE**（`809d8ba`，U16.7 基线）`app/dashboard.py:3775–3790`：
   expander 内 **UI 侧自建 engine**（`make_engine()` → `build_sentinel()` → `st.json(sentinel)`），
   **在渲染时**即产出 JSON。harness 的 `db-sentinel` 会话是针对这一行为写的。
2. **R04**（A4 配套）**刻意移除 UI 侧 engine**，改为**服务侧 + 点击门控**。
   当前受审代码 `src/macropulse/ui/renderers/provenance.py:747–764`：
   - `:747` `with st.expander("Database sentinel"):`
   - 仅 caption，随后 `st.caption(f"Source: query service {API_URL}")`
   - `if st.button("Load service diagnostic", key="load-service-diagnostic"):`
   - `st.json(diagnostic)` **只在按钮分支内**
   - 原注释："*No connection is opened on render - only on an explicit button press.*"
3. `runSentinelSession`（`:7256–7341`）**从不点击该按钮**，
   在 `:7285–7286` 等待 `stJson` 于渲染时 attached → **60 s 超时**。
4. **R08** 在 T3 sleep→readiness 优化被实测否决后，把 harness **逐字恢复到 R07**，
   过期期望因此原样存活。
5. **R 系列从未有任何已提交证据跑过这条 journey。** Main 解析了全部已提交 report：
   R01 n=5、R02 n=6、R03 n=5、R04 n=7、R05 n=7、R05.1 n=5 —— 全部 `passed=True`、
   全部 `sentinelPanel=False`、**无一包含 `db-sentinel`**；
   R06/R07/R08/R08.1/R09 **未提交任何 `smoke-report.json`**。
   ⇒ **R10 是 R 系列第一次 SENTINEL=1 的完整 harness 运行**，
   因而第一次暴露了这个 R04 引入、对所有精选子集不可见的不匹配。
6. **该缺口曾被明确披露并移交，但无人承接**：`docs/decisions.md:128` 原文记载
   "The optional MACROPULSE_SMOKE_SENTINEL harness session (default OFF, not in R04's
   scenarios) **would need the click — R08 handoff note**"。R08 未承接。
   这与 A 在 §8.2 归纳的系统性模式 **"已披露但无人承接"** 完全一致。

### 2.5 对"受审路径"的独立验证（诊断探针，**不是** harness 重跑）

Main 另写私有探针 `R10/main/sentinel_diagnostic.js`（**仓库外**，harness **零改动**），
在**同一自有隔离实例**上，按 **R04 的点击门控契约**先验证门控、再断言**与 harness 完全相同的 pin 期望**，
**Desktop 1440×900 与 Mobile 390×844 各一遍**：

| 检查 | 结果（两视口） |
|---|---|
| `click_gated_no_json_before_press` | **点击前 stJson 计数 = 0** |
| `load_service_diagnostic_button_present` | 存在 |
| `no_url_before_press` / `no_password_before_press` | 通过 |
| 显式点击后 `not_degraded_to_unavailable` / `not_degraded_to_service_unavailable` | 通过 |
| `alias_matches_pin` | **r10-env1** |
| `normalized_observations_matches_pin` | **16065** |
| `alembic_head_matches_pin` | **c3d4e5f6a7b8** |
| `no_connection_url_in_panel` / `no_password_in_panel` | 通过 |
| `host_tail_at_most_12` | **len = 9** |
| `dbname_present` / `preserved_md5_present` | 通过 |
| `no_page_errors` | 0 |
| 再次折叠 | 成功 |

**DIAGNOSTIC ALL_TRUE（17 检查 × 2 视口）。**
其中 `16065` / `c3d4e5f6a7b8` 是 Main **直接用 SQL 从一次性克隆库独立推导**的（G2b），
不是取自任何既有声明。⇒ **哨兵面板功能完整、脱敏正确、与独立期望一致 —— 经由 R04 的受审交互路径。**

### 2.6 分级与责任方

- **缺陷类型**：测试基础设施契约漂移（**T3 族**）。一条**已注册的强制 journey** 无法在受审设计上通过。
- **引入者**：R04（点击门控）；**保留者**：R08 的逐字 harness 恢复。
- **产品风险**：**未发现**。R04 的行为**严格更安全**（渲染时不开数据库连接、服务侧白名单、需显式用户动作）。
- **优先级**：**P2**。**不是 P0/P1 产品缺陷；但它是一次失败的强制门禁。**
- **建议责任方**：测试基础设施维护者，**在另行授权的修复单元中**处理。
  R10 被禁止修改 harness、测试或应用代码，故**本次未做任何修复**。
- **是否阻断当前发布范围**：**阻断"验收通过"这一结论**（强制门禁失败）；
  不构成"产品存在高风险行为"意义上的阻断。两者必须分开表述，见 §10。

### 2.7 契约后果（已执行，未豁免）

- R10 prompt §Failure："*Stop at the first failed gate. Preserve the redacted counterexample
  in readiness.md. Issue HOLD and route defects to a separately authorized repair.*"
- 用户 §6："任何正式门禁失败，严格执行 R10 failure procedure … 停止并报告 HOLD。
  **不得自动重跑整套测试刷绿。不得降低断言或修改 harness。**"
- 用户 §11："**若强制门禁失败，保留证据及状态，按契约 HOLD，不得伪造成功 checkpoint。**"

⇒ **HOLD。无 R10 commit、无 R10 tag、无 push。**
harness **未被修改、未被削弱**；全套测试**未重跑**；那一次 harness 运行即为正式记录。
剩余门禁记为 **NOT EXECUTED**（§4），** never 记为通过**。

---

## 3. 已完成门禁台账（G1–G13，全部实测）

| # | 门禁 | 实测结果 | 墙钟 |
|---|---|---|---|
| **G1** | Tier 1 保护优先：`test_r01_database_safety` + `test_r08_isolation` + `test_import_boundaries` | **184 passed, 1 warning**，exit 0 | 8.41 s（runner 8.98 s） |
| **G2** | 一次性克隆库 `mp_refactor_20261217_r10smoke`（身份/所有权验证后） | **ALL_TRUE**，13 表 / **56831 行**，generation **49809**，head `c3d4e5f6a7b8` | — |
| **G2b** | Main 直接 SQL 独立推导哨兵 | `normalizedObservations=16065`、`alembicHead=c3d4e5f6a7b8`、`preserved_md5=4e1bbcfd2207cd05b682cbd60c06cd41` | — |
| **G3** | Tier 1 焦点 U16.7 强制 + R09：`test_u16_3_market_adapter` 11 + `test_u16_7_releases_timeline` 89 + `test_u16_7_timeline_ui` 14 + `test_r09_point_in_time` 20 | **134 passed**，exit 0（collect-only 亦为 134） | 8.44 s（runner 9.19 s） |
| **G4** | **唯一一次**全套整合 pytest | **3370 passed, 2 warnings, 0 failed, 0 skipped**，exit 0 | **221.82 s**（runner 223.48 s） |
| **G5** | 全套后数据库所有权 | **零 pytest 泄漏**（无 `worker_*` / `suite_*`）；自有清单恰为 `[r10smoke, suite]`；克隆库 0 backend | — |
| **G6** | `ruff check .` | **18 errors**，与 R09 已接受基线**逐条一致**，**R 系列自有路径 0 条** | — |
| **G7** | `ruff format --check .` | **54 文件待格式化 / 473 已格式化**（18 src + 36 tests），与 R09 基线一致 | — |
| **G8** | CLI smoke | exit 0，`{'status':'ok','data_mode':'database'}`，导入身份 == 工作树 | — |
| **G9** | env1 服务 | `R10_IMPORT_IDENTITY_OK`；API pid **23588** :8002、DASH pid **23589** :8132；alias `r10-env1`；revision `mp_refactor_20261217_r10smoke.1502243:49809` | — |
| **G10** | R04 安全诊断前置条件 | `/diagnostics` 键 {revision, sentinel, source}；alias/head/norm 与独立推导 pin 一致；`host_tail` **9 ≤ 12**；**无 URL / password 泄漏** | — |
| **G11** | BASE + PREV 一次性 checkout | `checkout-base` **249 文件**、`checkout-prev` **281 文件**；**ALL_IDENTICAL，0 失配**（逐文件重算 git blob hash） | — |
| **G12** | provider 成功/失败 + S1/S2 追踪（离线，env1） | **40 检查 ALL_TRUE**；**零非 loopback 出网**、**零付费调用**、**零数据库写入** | ~2 s |
| **G13** | P2-2 / P3-1 / P3-2 独立反例 | 已执行，见 §5 与私有 `p3-counterexamples.json` | ~3 s |

### 3.1 G4 的两条 warning —— 均已解释，无一被抑制

1. 第三方 `StarletteDeprecationWarning`，位置 `fastapi/testclient.py:1`。
2. **故意构造**的重复身份 `SAWarning`，由 `tests/test_r08_isolation.py:140`
   在 `test_c_savepoint_commit_rollback_recovery` 中触发（该测试自身的反例）。

### 3.2 G4 最慢用例（实测）

3.30 s `test_integration_journey.py::test_journey_healthy_briefing_leg_real_evidence`；
2.98 s `..._shared_value_and_filters`；
2.76 s `test_replay_lab.py::test_replay_trap_never_selected_before_publication`；
2.63 s `..._stale_cache_ttl_and_paid_never_cached`；
1.43 s teardown `test_r04_snapshot.py::test_r04_diagnostics_endpoint_matches_service_sentinel`。

### 3.3 G6 的 18 条 ruff（逐条，全部在既有非 R 路径）

`alembic/env.py:8` I001；`alembic/versions/bcc78be651f0_initial_schema.py:7` UP035+I001，
`:14/:15/:16` UP007；`evidence/S11:15` I001；`evidence/S12:16` F401，`:127/:128` RUF010；
`evidence/S14:66` RUF015；`evidence/S20:25` W605 ×2；`scripts/validate_structure.py:1` I001，
`:2` F401 ×2；`tests/test_case_study.py:167/:168` RUF100。

### 3.4 pins 适配 —— 已记录，**不是削弱断言**

受保护的 `evidence/U16.2/staging-pins.json` 编码 `alembicHead=b7e3f1a9c2d4` 与
`diagnosticsUrl=127.0.0.1:8001`。受审代码要求 R04 schema（`c3d4e5f6a7b8`），
且 **:8001 是外部（非本次自有）监听端口**。依据 TEST_STRATEGY 的
"validated nonsecret matching pin file" / "recompute independently for a different approved snapshot"
路径，`r10_pins.py` **深拷贝**受保护 pins，**仅**覆盖 `diagnosticsUrl`、`sentinel.alias`、
`sentinel.alembicHead`，并断言
`sorted(diffs) == ["diagnosticsUrl","sentinel.alembicHead","sentinel.alias"]`
且 `normalizedObservations` 未被改动。结果：**3 个字段变更，13 个顶层键不变**。
**受保护文件未被修改。全部功能/DOM/几何断言与每一个 pin 数据值逐字保留。**

### 3.5 G12 的关键实测（S1 / S2 / provider）

- socket 守卫拦截并计数一切非 loopback 连接：**出网 0**。
- 注入**第五个伪造 binding `r10probe`** 验证注册接缝可用；`PROVIDER_BINDINGS` 实为**恰好 4 个**。
- 成功链路追踪 + **8 个拒绝反例**（误路由 / 非 real 证据 / 非 UTC retrieval / period·vintage 类型错误等），
  全部按 `ops/refresh.py:203 _validate_refresh_result` 的闭合短语拒绝。
- **S1 线上超时预算实测** `{connect:10, read:250, write:10, pool:5}`，合计 **275 ≤ 300**。
- **S2 四类错误**（transport / 非 200 / 畸形 JSON / 空 prose）经 `httpx.MockTransport` 触发，
  **全部**返回闭合短语 + `corr=`，**零** marker / key / URL 泄漏。
- 日志脱敏器：命中机密模式即**整值**替换为 `[REDACTED]`；非机密上游细节**仅**保留在内部日志；
  **无任何 API 路由暴露 refresh 的 `detail`**。

---

## 4. NOT EXECUTED 清单（停在第一个失败门禁，**绝不记为通过**）

按 R10 failure procedure，G14 失败后停止执行后续门禁。以下**已准备但未运行**，
私有脚本已就绪可供后续修复单元复用：

| # | 门禁 | 状态 | 已就绪的私有脚本 |
|---|---|---|---|
| G15 | 第二隔离环境（env2）独立复现 + 关键 journey | **NOT EXECUTED** | `r10_env2_up.py`（克隆 `…_r10env2` → pins-env2 → :8003/:8133 alias r10-env2） |
| G16 | 数据库重建与恢复演练 | **NOT EXECUTED** | `r10_rebuild_drill.py` |
| G17 | BASE ↔ R09 兼容性排练（5 组） | **NOT EXECUTED** | `r10_compat_rehearsal.py` |
| G18 | 冷导入 / 模块边界 / 已安装包兼容面（27 模块） | **NOT EXECUTED**（Main 侧） | `r10_cold_imports.py` |
| G19 | 双环境 Source→…→export 全链路追踪 | **NOT EXECUTED** | `r10_chain_trace.py` |
| G20 | env2 的 provider 成功/失败追踪 | **NOT EXECUTED** | `r10_provider_trace.py`（env1 已 ALL_TRUE） |
| G21 | 缓存竞态 / 快照一致性 / 模型隔离（24 并发钉住读） | **NOT EXECUTED** | `r10_snapshot_timeline.py` |
| — | performance skill 要求的**三次匹配焦点计时试验**（n / 中位数 / 极差） | **NOT EXECUTED**（仅 1 次焦点计时） | — |
| — | 活体 Overview / GDPC1 / proxy 计数的**独立 SQL 重算** | **部分**：见 §6 M4（经 harness 独立期望交叉验证，非 SQL 直算） | — |

> **部分覆盖的替代证据（明确标注，不冒充完整门禁）**：
> - G18 的冷导入：Agent A 以**自有 13/13 新鲜解释器探针**独立验证了两条环的两种导入顺序均不崩溃，
>   并验证 analysis 层加载 100 模块时**零** streamlit/plotly/sqlalchemy/httpx。
>   Agent B 的 PM5 亦独立佐证两序。**这不等于 Main 的 27 模块全量冷导入门禁已执行。**
> - G21 的快照一致性：`u167` journey 的 `history == chart == CSV` 恒等断言通过，
>   且 replay 期间 `extraApiRequests = 0`。**这不等于 24 并发钉住读的竞态探针已执行。**

---

## 5. R09 四项结转事项 —— 逐项独立验证与分级

> 契约要求：这些是**待验证线索**，不是可继承的结论。
> "不得将尝试过等同于已解决；不得将测试偶发失败自动判定为 flaky；
> 不得将已知风险自动升级为当前发布阻断；不得将 R09 内存态 proof 等同于生产多资产能力。"

### P2-1 · `setReplayMode` 固定 1500 ms 等待 + 一次性 cutoff 控件检查

- **原始问题**：可能存在 Streamlit rerun 时序竞态。
- **BASE 状态**：harness 自 U10 起即使用静态等待。
- **R09 当前状态**：`scripts/smoke_browser.js:4170 setReplayMode` ——
  `:4179–4183` 已用 `waitForFunction` 等待 radio checked（**真正的就绪等待**），
  但 `:4183` 仍有 `await page.waitForTimeout(1500);`，`:4184–4185` 仍是**一次性** `stException` 计数。
- **独立验证方法**：Main 逐行读 harness；Agent B 以 AppTest 在 headless 下验证产品行为；
  Main 的完整 harness 实跑中 `u10-replay` 与 `u167-releases-timeline` **均通过**。
- **预期与实际**：预期"若竞态真实存在，完整运行应可复现"。实际 **本次未复现**；
  机制合理但**未被证实触发**。
- **判定**：**测试 harness 同步弱点（T3 族）**，**P2**。
  **不**归类为已证实 flaky；**不**升级为当前发布阻断。
- **剩余风险**：在更慢/更负载的机器上仍可能偶发；`u10` 的历史时序风险必须保留在发布说明中。
- **适用范围**：仅测试基础设施。**是否阻断当前发布范围：否**（但见 §2 的门禁失败）。
- **建议责任方**：测试基础设施维护者（另行授权单元）。

### P2-2 · `uq_observation_identity` 缺 venue / listing 维度

- **原始问题**：未来多 venue 身份碰撞。
- **BASE 状态**：同一约束，无 venue/listing。
- **R09 当前状态**：`src/macropulse/db/models.py:199–211`
  `UniqueConstraint("indicator_id","country_iso3","period","vintage","source_id", name="uq_observation_identity")`
  —— **未变**。`:170–172` `country_iso3` **nullable=False** 且 FK → `countries.iso3`。
  `src/macropulse/catalog.py:22` `FREQUENCIES = ("monthly","quarterly","annual")` —— **无法表达 daily/intraday**。
  `:20` `SOURCE_SYSTEMS = ("fred","world_bank","ilostat","bis")`。
- **独立验证方法**：Main 读模型与 catalog；构造反例 ——
  `tests/r09_market_fixture.py:23` 的 A/B 两条腿**共享 symbol `ZZTEST`**、分属 venue `east`/`west`，
  **正是碰撞场景**；它们之所以不冲突，仅因 fixture 的键是 `Series.id` 而非该唯一约束。
- **预期与实际**：预期"生产 schema 可存储同 symbol 多 venue"。实际 **不可** ——
  只能靠**未被强制**的 `code` 命名约定规避。
- **判定**：**未来多 venue 设计阻力（A6 族）**，**非当前宏观数据损坏**（宏观身份按 source 唯一）。
- **优先级**：对任何多资产/市场范围 **P1**；对当前宏观-only 范围 **P2 记录项**。
- **剩余风险**：任何"多资产/股票/市场身份能力"的发布表述都会使本项立即成为阻断项。
- **是否阻断当前发布范围：否 —— 但有条件**（不得作多资产能力表述）。
- **本次未做任何 schema 变更**（只读）。**建议责任方**：数据模型维护者（未来多资产单元）。

### P3-1 · R09 临时探针与冷导入验证缺已提交原始 artifact

- **独立验证方法**：Main 与 A、B **各自独立**在仓库内检索。
- **实测**：`evidence/R09/fixture-proof.md:15` 声称的 **27 例微秒 / Tokyo 探针** ——
  **全仓库 grep 只找到那一句话**，无任何 artifact；已提交的 R09 文件实为 **20 例、分钟分辨率、−04:00**；
  且全套增量 **+20** 与 "+47" 矛盾。`:17` 的冷导入声明**同样无 artifact**。
- **判定**：**证据完整性缺口（P3）**，**不是契约失败**。
  A 以自有 **13/13** 冷导入探针独立验证冷导入声明**为真**；B 以 PM2/PM5 独立复现。
  ⇒ **声明为真但在记录中无支撑**；**不采信该散文作为验收依据**。
- **是否阻断当前发布范围：否。** **建议责任方**：R09 证据维护者（后续单元补齐原始 artifact）。

### P3-2 · 合成 fixture 对零价 / 非法价 / 畸形事件输入的硬化空间

Main 独立构造并执行的反例（私有 `p3-counterexamples.json`，**未修改任何仓库文件**）：

| 输入 | 实测行为 |
|---|---|
| 股票价格 0 / 负数 / NaN | `eligible()` 仍返回 **True** |
| `adjusted()` 零价 | 返回 **0** |
| float / str 价格 | **被接受** |
| revision = −3 / 字符串 `"2"` | **被接受** |
| 混合 revision 类型 | **TypeError** |
| FX = 0 / −1 | **ValueError**（正确拒绝） |
| FX = NaN | **`decimal.InvalidOperation`** |
| `effective_at` 为字符串 / `retrieved_at` 为 None | **AttributeError** |
| naive `published_at` / 外国 origin | **正确排除** |
| split = 0 / −2 | **ValueError**（正确拒绝） |
| `load_rows` 传 real 标签 | **ValueError**（正确拒绝） |
| `load_rows` 多余 event 键 | **TypeError** |

- **判定**：**超出 R09 证明契约**的输入硬化边缘；契约本身（可用性 / 身份 / vintage / split / FX）**通过**。
  生产 loader（`views/client.py`）有自身身份校验；R09 fixture 是**测试助手**。
- **优先级 P3**。**是否阻断当前发布范围：否。**
- **Main 追加的实质发现见 §6 M1**（`load_rows` 零测试覆盖），它比"硬化空间"更具体。
- **建议责任方**：测试助手维护者；**属测试助手硬化，不是产品修复**。

---

## 6. Main 独立新发现（M1–M6）

### M1 · `load_rows` 接缝零测试覆盖，且对真实形态输入静默/异常失败 【新】

- `tests/r09_market_fixture.py:266 load_rows` 是注册进 `FeatureDescriptor(id="r09-market", loader=load_rows)`
  的**唯一 feature loader 接缝实现**（`:286 register()`）。
- **`grep -c load_rows tests/test_r09_point_in_time.py` = 0** —— **该接缝从未被任何测试调用**。
- 它只校验 `series_id` / `source` / `evidence_label`，随后 `Event(**row["event"])`。
- **实测**：传入**活体 `datetime`/`date` 对象**时工作正常；
  传入 **ISO 字符串 `day`** → **静默**判为 "unavailable"（**无异常、无日志**）；
  传入 **ISO 字符串事件时间戳** → **未捕获的 AttributeError**
  （`:127 Event.available()` 只捕获 `ValueError`，而 `:16 utc()` 对非 datetime 调用 `.utcoffset()`）。
- **生产零引用**：`grep src app scripts alembic` → **无**。
- **判定**：**P3**，非当前发布阻断；但**实质削弱 R09 合成证明对"未来可扩展性"的支撑力度**
  —— 一个**未被测试**的接缝不能当作"已验证的扩展点"。直接影响 §10 判定 C。
- **建议责任方**：R09 fixture / feature 接缝维护者。**本次未修复。**

### M2 · harness 报告层缺陷（非功能失败）【新】

- `scripts/smoke_browser.js:7493` `if (results.length < 23)` 是**过期阈值**（实有 24 个核心会话）。
- `:7508–7526` 的报告 flow 标志位**遗漏 `u167ReleasesTimelineFlow`**
  （Main 在 `smoke-report.json` 顶层键中实测确认：有 `u166CountryProfilesFlow`，无 u167 对应项）。
- **P3**，非阻断。R10 禁止修改 harness ⇒ **仅记录**。

### M3 · `evidence/R03/mock-ledger.md` 缺失 【与 A 分歧 3、B 收敛】

- 该文件是 R03 prompt 第 73 行**指名的强制 artifact**。
- Main 三重核实其缺失：`git ls-tree -r HEAD evidence/`、**两个仓库**的文件系统 `find`、
  `git log --all --name-only`（空）。
- 实质内容存在于 R03 的 `checks.md` / `contract.md`。
- **P3 溯源缺口**。**R10 不得回填其他单元的证据** ⇒ 仅记录。

### M4 · 活体 U16.7 oracle 计数 —— Main 侧交叉验证通过（正面发现）

Agent B 因无 staging 访问而将活体计数标为 **NOT VERIFIED**。
Main 从**唯一一次**完整 harness 运行的报告中提取 `u167` 会话的实测观测：

| 项 | 实测 | 与契约 pin |
|---|---|---|
| Overview feed | `paintedRows=8`，`ariaRowCount=9`（8+表头），`referenceRows=3197`，`maxRecency=2026-12-16` | **8 行 ✓** |
| GDPC1 timeline | `events=653`，`ariaRowCount=654`，`confirmed=638`，`revisions=15` | **653 事件 ✓** |
| before-cutoff | `cutoff=2024-04-24`，`historyStatus=after_cutoff`，`chartTraces=0`，`exclusionRows=1` | **2024-04-24 ✓** |
| 三 cutoff | `firstValue=22768.866`、`revisionValue=22749.846`、`verifiedDelta=-19.020`、`historyChartCsvIdentity=true` | **全部 ✓** |
| proxy growth | `events=66`，`confirmed=0`，`nMulti=0`，`cutoffRadio=false` | **66 stored updates ✓** |
| 移动端 | 390×844，无横向溢出，`stException=0` | ✓ |
| replay 期间额外 API 请求 | `u167TotalApiRequests=0`、`extraApiRequests=0` | ✓ |

**关键**：harness 的期望**不是硬编码常量**，而是由
`timelineExpectation(obs)` / `replayExpectation(obs)`（`:7036–7037`）**从 API 观测独立推导**，
再与 DOM 网格逐行比对（`:7043` aria-rowcount == 独立事件数 + 1）。
⇒ 这是一次**真实的 API↔DOM 交叉验证**，不是自证。

**limitation**：数据来自 staging 的**一次性克隆**（generation **49809**），
**不是生产库**；Main **未**用 SQL 直接重算 653/8/66 这三个数（`16065` 与 head 则是 SQL 直算）。
因此本项记为 **"经独立期望交叉验证通过"**，**不记为"SQL 独立重算通过"**。

### M5 · 对 A 的 E4 残留风险的**收窄**（Main 独立复核）

A 判 E4 **partial**，理由是 `views/assembly.py:82–92 newest_by_period` 仍用 ISO 字符串 `>` 取 max-vintage，
无 eligibility / 冲突策略。Main 独立读该函数全文后**确认事实成立**，但**收窄其影响面**：

- 该 max-vintage **只用于计算 Provenance 表的显示标记** `is_latest_vintage`（`:92`），
  该视图的输入是**全部 vintage**（`:75` docstring）。
- **真正的取值选择**来自客户端 `observations(..., latest_vintage=True)`（`:47` docstring），
  即**服务侧**，不经 assembly 的这段逻辑。
- ⇒ 残留风险是**"冲突/歧义 vintage 上显示标记可能与 pairing/indexing 的胜者不一致"**，
  **而非**"静默选出不同的数据值"。A 的"无任何测试钉住两条路径一致性"**完全成立且未解决**。
- **Main 与 A 一致判 partial / P3 / 不阻断当前范围**，但风险描述以本条为准。

### M6 · 新增 SCC —— Main 用自有实现独立复现（确认 A 的 N6）

Main 自写 AST 构图 + Tarjan（私有 `r10_arch_metrics.py`，只读两个已验证 checkout）：

| | 模块数 | 边数 | SCC |
|---|---|---|---|
| BASE | 96 | 274 | **1**：`views ⇄ views.labels ⇄ views.regression` |
| R09 | 114 | 385 | **2**：上述 + **新增 `macropulse.analysis ⇄ macropulse.analysis.research`** |

- 环的两条边：`src/macropulse/analysis/__init__.py:30`
  `from macropulse.analysis.research import (ALGORITHM_VERSION, …)`；
  `src/macropulse/analysis/research.py:74`
  `from macropulse.analysis import aggregation as aggregation_kernel`。
- `QUALITY_GATES.md:7` 原文："Track import edges and SCCs. **No new cycle** …"。
  该文件对 `views` 环的豁免是**views 专属**的（"static package edge, not a proven crash"），
  **不覆盖新增的 analysis 环**。
- A 的 13/13 冷导入证明它**不是运行时崩溃**；Main 同意这一定性。
- **但"不崩溃" ≠ "符合门禁"。** ⇒ **门禁字面偏离成立**，
  **在把 R09 称为"门禁全绿"之前必须处置**：消环，或在发布说明中记录**显式豁免及理由**。
- **优先级 P1（门禁偏离）**；**不构成功能缺陷**，故不单独阻断当前功能范围。
- **本次未修复**（R10 禁止改代码）。

---

## 7. A / B 独立报告交叉核对（分歧显式保留）

**独立性核实**：A 在报告 §0 与 §10.4 明确声明**未读取、未参考、未等待** B 的报告；
B 在 §9 声明未采纳实现方声明/既有数字/评分/PASS。两份报告由各自**独占写入**，
Main **未重写任何一份**。Main 的 `git status` 全程只有这两个未跟踪文件，佐证无交叉污染。

### 7.1 三方收敛（强证据）

| 事项 | Main（实测） | Agent A（静态） | Agent B（反例） |
|---|---|---|---|
| 哨兵 journey 不可达 | **完整 harness 实跑 FAILED @ `:7286`** | **N3** 独立指出 harness 从不点击 `provenance.py:758` | 未跑浏览器（被禁止），但 P2-1 同属 T3 族 |
| R03 mock-ledger 缺失 | **M3** 三重核实 | **分歧 3** 判 MISSING | 收敛 |
| fixture-proof 27 例无支撑 | **P3-1** 独立检索 | **分歧 1** 判无支撑且与 +20 矛盾 | **§6.2** 不采纳，PM2/PM5 自证 |
| 新增 analysis SCC | **M6** 自有 Tarjan 复现 | **N6** 判门禁偏离 | 未涉及（非 B 范围） |
| A6 生产多资产未就绪 | **P2-2** 反例（ZZTEST 同 symbol 双 venue） | **open / P1** | **OPEN / 延期** |
| R09 内存证明 ≠ 生产能力 | 同意 | 同意 | **§6.5** 明确区分 |

**哨兵事项是本次最强的三方收敛**：一条**实证失败**、一条**独立静态发现**、
一条**同族风险判定**，指向同一根因，且**产品侧被证明正确**。

### 7.2 必须显式保留的分歧 / 口径差异

| # | 项 | Agent A | Agent B | Main 裁决（不合并为单一"通过"） |
|---|---|---|---|---|
| D1 | **E1** | **partial** —— 纯策略已实现并被测试，**生产盘中 open** | **VERIFIED（引擎层，合成）**；活体计数 NOT VERIFIED | **不矛盾，是范围差**。合并判定：**引擎层 VERIFIED / 生产盘中 OPEN ⇒ partial**。**任何盘中/实盘表述即阻断。** |
| D2 | **E4** | **partial** —— `assembly.py` 另一套较弱 latest 契约，全仓库唯一性不成立 | **VERIFIED** —— pairing/indexing 已统一 | **实质分歧**：B 的范围未含 assembly。Main 独立复核 **确认 A 的事实**，并按 **M5 收窄**为显示标记不一致。**采纳 partial。** |
| D3 | **T2** | **partial** —— 59→48 子串行，6 helper→8 中央 AST 测试，**48 行仍存于约 19 文件** | 称 import_boundaries **"T2 RESOLVED"**，并指出 `test_u16_7:2074-2078` 残留子串由 fresh subprocess 兜底 | **措辞分歧**。Main 裁决：**中央 AST 检查器 RESOLVED；全量迁移 partial**。**采纳 A 的 partial**，B 的"兜底稳健"作为补充事实保留。 |
| D4 | **S1** | **partial / P1** —— 总时限 watchdog 与 `pending_reconcile` 对账 worker **两项 defer R08 从未落地**（R08 对 src/ 零改动）；并发只在 5 线程/5 backend 上行使 | **未评估**（B 范围为 E1–E4 + A1/A3/A6） | **A 的 partial 未被任何证据反驳**。Main 的 G12 只验证了超时上界与脱敏，**未**验证 watchdog/对账 worker。**采纳 partial / P1**，付费一旦启用即阻断。 |
| D5 | **A2** | **partial / P2** —— 复杂度门禁（new >15 / depth>5 需逐项理由 + 直接测试）在六个 renderer 上**未见对应文档** | 未评估（非 B 范围） | Main 独立测得 renderer 复杂度确实上升（§9 表）。**采纳 partial。** |
| D6 | **活体计数** | 未运行 DB，不判定 | **NOT VERIFIED**（无 staging 快照） | **Main 侧已交叉验证通过（M4）**，但口径是"API↔DOM 独立期望"，**非 SQL 直算**。**B 的 NOT VERIFIED 标注在其自身范围内仍然正确，不被追改为 passed。** |
| D7 | **全套 3370** | 不运行 pytest；指出 **N4**：numpy/pandas 为**未声明**测试依赖 | **明确不采纳** `checks.md` 的 3370 作为自身证据 | **Main 实跑得到 3370 passed / 0 skipped**，与既有声明数字一致；但 **A 的 N4 成立** ⇒ 该结果**依赖契约外环境包**，"可从声明依赖复现"不成立。**记为 limitation。** |
| D8 | **union_reconcile 10 项** | 未运行 | **全部 SKIPPED**（守卫式，DDL 前 fail-closed） | **Main 全套 0 skipped**，因本次**配置了受守卫一次性集群**；B 未配置故 fail-closed 跳过。**两者均正确，差异是环境配置，不是隐藏 skip。** |
| D9 | **评分** | **82.25 / 77.50 / 78.75**，**85+ 目标未达成**，拒绝抬分 | 不评分 | Main **不重新评分**，采纳 A 的独立评分与其"±5 分无统计意义"的声明。 |

### 7.3 对 A/B 报告本身的核实

- A：1164 行，§10.4 独立签名齐全；15 项 × 12 必填字段齐全；
  主动披露自身两次误写仓库内草稿路径并**立即删除、`git status` 复核干净**
  —— 与 Main 全程 `git status` 只见两个未跟踪文件**一致**。
- B：457/457 检查、15 个探针；**主动披露 6 处自身 oracle/探针设计错误**
  （PM3 / PE3 ȳ=6.02 / PE4 / PE5 / PE6 / PR1），全部修正，**引擎在每一例中均正确**。
  这种自曝错误的披露**提高**而非降低其可信度。
- B 的**破坏版判别**（§5.1）证明其 oracle **能判别原始缺陷**（非恒真断言）：
  lag 移位、E4 first-wins、A1 break-on-empty、delta 浮点伪影
  （朴素 `a-b` = **−19.020000000000437** vs Decimal **−19.020**）。
- **Main 未采信任何一方的 PASS 声明作为门禁通过依据**；门禁结论只来自 §3 的实跑与 §2 的失败。

---

## 8. 原始 15 项审计问题关闭矩阵

> 口径：**verified** = 在受审范围内契约成立且有直接测试/反例支撑；
> **partial** = 主体成立但有已确认残留；**open** = 未解决。
> "阻断"列指**当前发布范围**（宏观-only、非部署、付费关闭）。

| ID | 原始问题 | A 判定 | B 判定 | Main 合并判定 | 优先级 | 阻断当前范围 |
|---|---|---|---|---|---|---|
| A1 | 分页静默截断 | verified | VERIFIED | **verified** | P3 | 否 |
| A2 | 入口上帝模块 / 编排 | **partial** | 未评估 | **partial** | P2 | 否 |
| A3 | 重复计算 / 弱特征契约 | verified | VERIFIED | **verified** | P3 | 否 |
| A4 | 缓存粒度 / 快照 / 诊断绕过 | verified | 未评估 | **verified**（但哨兵回归面已失效，见 §2） | P2 | 否 |
| A5 | provider 双重分派 | verified | 未评估 | **verified**（G12 40 检查佐证） | P3 | 否 |
| A6 | 观测身份仅宏观 | **open** | **OPEN** | **open** | **P1**（多资产） | 否 —— **作多资产表述即阻断** |
| E1 | 发布时间 vs 可交易时间 | **partial** | VERIFIED（引擎） | **partial**（引擎 verified / 生产盘中 open） | **P1**（盘中） | 否 —— **作盘中/实盘表述即阻断** |
| E2 | 年度均值策略 / 元数据 | verified | VERIFIED | **verified** | P3 | 否 |
| E3 | 导出 linkage / manifest | verified | VERIFIED | **verified** | P3 | 否 |
| E4 | 同 vintage 序依赖 | **partial** | VERIFIED | **partial**（M5 收窄） | P3 | 否 |
| T1 | 测试库 targeting / churn | verified | 未评估 | **verified**（G1/G5 实测佐证） | P3 | 否 |
| T2 | 源串式断言 | **partial** | "RESOLVED"（中央检查器） | **partial**（D3 裁决） | P3 | 否 |
| T3 | 浏览器 sleep / 路径重叠 | **open** | P2-1 同族弱点 | **open**（111 sleeps 原样；**且 §2 门禁失败**） | **P2** | 否 —— **但强制门禁已失败** |
| S1 | 付费边界 / 超时预算 | **partial** | 未评估 | **partial**（watchdog + 对账 worker 未落地） | **P1** | 否 —— **启用付费即阻断** |
| S2 | 上游细节泄漏 | verified | 未评估 | **verified**（G12 四类错误实测） | P3 | 否 |

**合计：verified 8（A1 A3 A4 A5 E2 E3 T1 S2）· partial 5（A2 E1 E4 T2 S1）· open 2（A6 T3）。**

**T3 特别说明**：R08 曾尝试 sleep→readiness 优化，实测 **≈293 s → ≈672 s（+130%）** 后**回退**，
harness 逐字恢复 R07。**尝试过 ≠ 已解决。** 本次 §2 的强制门禁失败进一步证明 T3 仍为 open。

---

## 9. BASE vs R09 架构与质量度量（Main 独立实测）

详见 `evidence/R10/architecture.md`。此处仅列与就绪度直接相关者：

| 度量 | BASE | R09 | 变化 |
|---|---|---|---|
| production 行数 / 文件 | 33154 / 96 | 37549 / 114 | **+4395（+13.3%）/ +18 文件，0 删除** |
| tests 行数 / 文件 | 47745 / 87 | 61001 / 99 | **+13256（+27.8%）** |
| scripts（py + js） | 6419 + 8187 | 6419 + 8187 | **0 变化（逐字一致）** |
| `app/dashboard.py` 行数 | 4072 | **425** | **−89.6%** |
| dashboard 函数 metric 之和（Main 口径） | 121 | **4** | **−96.7%** |
| production 函数数 | **664** | **761** | +97（**与 A 精确一致**） |
| production metric>15 函数（Main 口径） | 41（6.2%） | 53（7.0%） | **上升** |
| 最大函数 metric（Main 口径） | 77 `features/releases_timeline.py:454` | **109 `ui/renderers/overview.py:137`** | **上升** |
| 模块 / 边 / SCC | 96 / 274 / **1** | 114 / 385 / **2** | **新增 1 个环（M6）** |
| alembic 行数 / 文件 | 352 / 5 | 541 / 7 | +189 / +2 迁移 |

**结论**：入口治理**成效巨大且真实**；但**复杂度负担被迁移而非消除**，
且**新增一个环**违反字面门禁。A 的独立评分 **82.25 / 77.50 / 78.75**，**85+ 目标未达成**。

---

## 10. 六项最终判定

### A. R01–R09 重构验收结论 —— **有条件不通过（HOLD）**

- **实质成效真实且可独立复现**：入口 4072→425 行、metric 之和 121→4；
  测试 +27.8%；全套 **3370 passed / 0 failed / 0 skipped**；
  15 项中 **8 verified / 5 partial / 2 open**；A/B 两条关键反向边确证消失；
  T1 数据库隔离经 184 项保护优先测试 + 零泄漏实测确认。
- **但不能签发完整验收 PASS**，理由有二，均为契约硬约束：
  1. **Tier 3 完整浏览器 harness 这一强制门禁失败**（§2），契约禁止豁免；
  2. **`QUALITY_GATES.md:7` "No new cycle" 字面偏离**（M6），未处置。
- 另有 **85+ 架构目标未达成**（82.25）—— 这是**目标**未达成，**不是门禁**，
  Main 明确区分，不将其单独作为 HOLD 理由。

### B. 当前 MacroPulse 功能发布就绪度 —— **HOLD（可修复后放行）**

- **当前范围界定**：宏观-only、非部署、付费关闭、不合并主分支。
- **无 P0**；**未发现当前范围内的功能性高风险行为**。
  哨兵面板经独立诊断证明**功能完整、脱敏正确**（§2.5）。
- **但发布不能被判为就绪**：一条**已注册的强制回归 journey 无法通过**，
  意味着该回归面**当前无有效覆盖**；且新环未处置。
- **放行条件（全部满足方可重判）**：
  1. 在**另行授权**的修复单元中修正 harness 的 `db-sentinel` 契约（补上显式点击），
     **不得降低任何断言**；重跑**完整** harness 并取得 `passed=True`；
  2. 处置 M6 新环（消环或显式豁免 + 理由）；
  3. 补齐 §4 的 NOT EXECUTED 门禁（env2、重建演练、兼容性排练、冷导入、双环境链路、缓存竞态、三次计时试验）；
  4. 发布说明中保留 §10.2 的五条强制限制。
- **五条强制发布限制（采纳 A §10.2，Main 独立复核后同意）**：
  ① 不得作任何**多资产/股票/市场身份**能力表述（A6 open）；
  ② 不得作任何**盘中/实盘交易决策**表述（E1 生产 open；R09 合成证明**不构成授权**）；
  ③ **不得在生产启用付费生成**（S1 的 watchdog 与对账 worker 未落地）；
  ④ **不得云端部署**，除非先 bump 版本并做 wheel-proof（N1：版本仍 `0.1.6`，
     而 15 个新安装模块在 `app/dashboard.py:64-76` **无保护导入**）；
  ⑤ 必须保留 **U10 时序风险 / u07 flake** 的显式披露（T3 open），
     **不得表述为"浏览器门禁稳定"**。

### C. 未来多资产生产化就绪度 —— **NOT READY（明确）**

1. **身份层不可存储**：`uq_observation_identity` 无 venue/listing；
   `country_iso3` NOT NULL + FK；`FREQUENCIES` 无 daily/intraday（P2-2 反例已证）。
2. **时间层不支持盘中**：replay 仍是 UTC 日粒度；无真实交易所日历 / 时段对齐（E1 生产 open）。
3. **R09 证明是内存态合成**，**不等于生产多资产能力**（三方一致）。
4. **扩展接缝本身未被验证**：M1 —— 唯一的 feature loader 实现 `load_rows` **零测试覆盖**，
   且对 ISO 字符串输入**静默失败 / 未捕获异常**。
5. ⇒ 需要**专门的多资产生产化单元**：schema 身份维度、频率扩展、交易所日历、
   接缝测试、以及真实（非合成）端到端证明。**本次未做任何 schema 变更。**

### D. 原始审计问题关闭状态

见 §8：**8 verified / 5 partial / 2 open**，无一项被标为"已关闭且无残留"以外的状态。
**没有任何一项被本次验收宣称为完全关闭并附带生产级保证。**

### E. 未解决技术债与优先级

| 优先级 | 项 | 说明 |
|---|---|---|
| **P1** | **A6** 资产身份 | 多资产范围阻断项 |
| **P1** | **E1** 生产盘中时间语义 | 盘中/实盘范围阻断项 |
| **P1** | **S1** 总时限 watchdog + `pending_reconcile` 对账 worker | defer R08 从未落地；启用付费即阻断 |
| **P1** | **N1** 版本未 bump（云端 stale-wheel） | 云端部署阻断项 |
| **P1** | **N6 / M6** 新增 analysis SCC | 门禁字面偏离，须消环或显式豁免 |
| **P2** | **§2 哨兵 harness 契约漂移** | **本次强制门禁失败的直接原因**；T3 族 |
| **P2** | **T3** 111 静态等待 | 尝试过并回退，仍 open |
| **P2** | **A2** renderer 复杂度门禁文档缺失 | 维护性风险 |
| **P2** | **A4** 哨兵回归面失效 | 与 §2 同源 |
| **P2** | **N2** 模型/迁移列类型分歧（Integer vs BigInteger） | 无 parity 测试，`create_all` 掩盖 |
| **P2** | **N4** numpy/pandas 未声明测试依赖 | 影响"可从声明依赖复现全套" |
| **P2** | **P2-2** 身份约束缺 venue | 与 A6 同源 |
| **P3** | **E4** assembly 显示标记无 parity 测试（M5） | |
| **P3** | **T2** 48 行子串断言未迁移 | |
| **P3** | **M1** `load_rows` 零覆盖 | 削弱扩展性证明 |
| **P3** | **M2** harness 报告层缺陷 | |
| **P3** | **M3 / P3-1** R03 mock-ledger 缺失、R09 探针无 artifact | 证据完整性 |
| **P3** | **P3-2** fixture 输入硬化 | 测试助手，非产品 |
| **P3** | **N5** `dashboard.py:120 PROFILE_REGISTRY` 死赋值 | |
| **P3** | **N7** 遗留测试 URL 夹具（ inert） | |
| **P3** | **N8 / §0.2** 授权溯源未落盘 | 记录完整性 |

**系统性模式（A 提出，Main 独立复核后同意）**：**"已披露但无人承接"** ——
E4 assembly、N2 列类型、N3 哨兵点击、S1 watchdog/对账 worker 均曾被明确披露并移交，
但后续单元未承接。**披露被当成了处置。** 这是本次验收最值得修复的**流程**缺陷。

### F. GO / HOLD 最终建议 —— **HOLD**

**理由（按权重）**：
1. **强制门禁失败**（Tier 3 完整浏览器 harness，exit 1）—— 契约明文禁止豁免，**单独即足以 HOLD**。
2. **质量门禁字面偏离**（新增 SCC，"No new cycle"）未处置。
3. **8 项 Tier 3 门禁 NOT EXECUTED**，验收覆盖不完整，**不得以"未跑"冒充"通过"**。
4. 五项 P1 债务虽**不阻断当前界定范围**，但必须作为**强制发布限制**随附。

**明确声明**：
- **不为了完成 checkpoint 而强行给出 GO。**
- **不将 R09 合成证明解释为实盘或日内交易授权。**
- **当前发布范围**与**未来扩展范围**已分别判定（B vs C），不混同。
- **产品侧无 P0、无当前范围功能性阻断**这一事实**已被如实记录**，
  但它**不能**抵消强制门禁失败 —— 两者是不同维度的结论。

---

## 11. 证据清单与 Git 跟踪状态

### 11.1 本次新增的仓库内证据（4 个文件，全部未跟踪）

| 绝对路径 | 拥有者 | 状态 |
|---|---|---|
| `/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10/readiness.md` | Main | **未跟踪（untracked）** |
| `/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10/architecture.md` | Main | **未跟踪** |
| `/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10/independent-audit.md` | Agent A（独占写入，1164 行） | **未跟踪** |
| `/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10/reproduction.md` | Agent B（独占写入，457/457） | **未跟踪** |

**因 HOLD，四个文件均未提交。** 它们**保留在工作树中**供人工验收，
**未被删除、未被移动、未被覆盖**。收尾时 `git status --porcelain` 恰为：
5 个 Main 自有状态文档 `M`（`SESSION_STATE.md`、`STATUS.md`、`TASKS.md`、
`docs/CoBuildLog.md`、`docs/decisions.md`）+ `?? evidence/R10/`。
**可执行路径 diff 为 0 行**
（`git diff --name-only HEAD -- src app tests scripts alembic pyproject.toml requirements.txt package.json .streamlit`），
**受审代码树与 R09 完全一致**（HEAD tree `cd342f1085e3cb802d3e833d1d78759efd34f70e`，HEAD 未移动）。

### 11.2 私有运行产物（**仓库外**，不进入任何 commit）

根目录 `/Users/henryliu/.macropulse/refactor/refactor-20261217/`：

- `R10/main/GATE-FAILURE-browser.md` —— 正式失败记录
- `R10/main/gate-ledger.md` —— 门禁台账草稿（已折入本文件 §3）
- `R10/main/findings-carryforward.md` —— 四项结转 + provider/S1/S2 记录
- `R10/main/sentinel_diagnostic.js` / `sentinel-diagnostic.json` —— **ALL_TRUE** 诊断
- `R10/main/p3-counterexamples.json` —— P3-2 反例原始输出
- `R10/main/arch-metrics.json` —— Main 独立架构度量（含完整边表）
- `R10/main/u167-r09-test-ids.txt` —— 134 个焦点测试 ID
- `R10/browser-env1/smoke-report.json` + `run-2026-12-18T04-50-11-199Z.log`
- `r10_full_browser.log` —— harness 原始 stdout+stderr
- `R10/checkout-base/`（249 文件）、`R10/checkout-prev/`（281 文件）—— 已验证逐字一致
- `R10/pins-env1.json`、`db.env`
- 未运行脚本：`r10_env2_up.py`、`r10_rebuild_drill.py`、`r10_compat_rehearsal.py`、
  `r10_cold_imports.py`、`r10_chain_trace.py`、`r10_snapshot_timeline.py`、`r10_cleanup.py`

### 11.3 历史证据完整性（R01–R09 + R05.1 + R08.1）

| 单元 | 已提交 evidence | 缺口 |
|---|---|---|
| R01 | `guard-matrix.md` 等，含 DDL 清单与守卫语义 | 无实质缺口 |
| R02 | 已提交 | 无实质缺口 |
| R03 | 7 个 artifact | **`mock-ledger.md` 缺失（M3，指名强制 artifact）** |
| R04 | `snapshot-races.md` 等 | 无实质缺口 |
| R05 / R05.1 | 已提交 | 无实质缺口 |
| R06 / R07 / R08 | **各仅 1 个 markdown** | **全套与浏览器数字无 artifact 支撑**（A 分歧 5） |
| R08.1 | `checks.md` | 无实质缺口 |
| R09 | `checks.md`、`fixture-proof.md` 等 | **27 例探针无 artifact；冷导入无 artifact；`checks.md:7` 描述的含 FAILURE 冒烟实跑无冒烟 artifact** |
| 全体 | — | **R06 起未提交任何 `smoke-report.json`** ⇒ **R05 之后的浏览器验收证明不具备仓库内可复现性** |

**Main 判定**：这些是**证据完整性缺口**，**不是**"数字为假"。
A 精确复现了 R07 的 22 例、R06 的 10 个模块行数、R09 的 +20 增量，
说明作者叙述总体可靠；但**无支撑（unsubstantiated in record）**必须如实标注。
**R10 不回填其他单元的证据。**

---

## 12. 限制与未验证事项（诚实清单）

1. **8 项 Tier 3 门禁 NOT EXECUTED**（§4）—— 验收覆盖**不完整**，这是 HOLD 的独立理由之一。
2. **performance skill 的三次匹配焦点计时试验未执行**（仅 1 次焦点计时 + 1 次整合计时）。
   ⇒ **不提供 n / 中位数 / 极差**，不声称性能结论。
3. **活体 653 / 8 / 66 未用 SQL 直算**（M4 是 API↔DOM 交叉验证）。
4. **3370 passed 依赖契约外环境包 numpy / pandas**（A 的 N4）⇒
   "可从声明依赖复现全套"**不成立**。
5. **第二环境复现、重建/恢复演练、BASE↔R09 兼容性排练均未执行** ⇒
   **不提供**任何跨环境一致性或可恢复性结论。
6. **P2-1 竞态未被证实触发**；机制合理但本次未复现，**不判定为 flaky**。
7. **A 未运行 pytest / DB / 网络 / 服务 / 浏览器**；**B 未运行浏览器**（均被契约禁止）。
   其结论的适用范围已在各自 §1 / §0 声明，Main 未扩大解释。
8. **评分 ±5 分无统计意义**（A 声明，Main 采纳）；**85+ 是目标不是门禁**。
9. **R09/R10 授权文本未落盘**（§0.2）。
10. **原始项目目录**：本会话禁止 `git -C <原始>`，其未修改状态经 `git worktree list` 核实
    （`809d8ba [innovationlab-upgrade]`），**未做逐文件比对**。
11. **数据来自 staging 的一次性克隆**（generation 49809），**非生产库**；
    全程**零生产 / Neon 写入、零真实 provider 网络请求、零付费调用**。

---

## 13. Git checkpoint 决定与资源处置

### 13.1 Checkpoint —— **未执行（契约禁止）**

用户 §11 授权的前提是"**所有规定门禁满足**"。该前提**不成立**（§2）。
用户 §11 同时明文："**若强制门禁失败，保留证据及状态，按契约 HOLD，不得伪造成功 checkpoint。**"

| 动作 | 状态 |
|---|---|
| R10 commit | **未创建** |
| R10 annotated tag `macropulse/refactor-20261217/R10` | **未创建**（本地 + 远端均不存在） |
| push | **未执行** |
| `git add .` | **从未使用** |
| force push / 改写历史 / 移动旧标签 | **从未执行** |
| 合并 / 部署 / 发布 / 修改主分支 | **从未执行** |
| 受审代码树 | **与 R09 完全一致**（可执行路径 0 行 diff，HEAD tree `cd342f10…`，HEAD 未移动） |
| 工作树修改 | 仅 5 个 Main 自有状态文档（允许的记录写入）+ 4 个未跟踪 evidence 文件 |
| 受保护引用 | `main` `0d2fbbe9…`、`innovationlab-upgrade` `809d8ba…` **未移动** |
| R01–R09 + R05.1 + R08.1 共 11 个 tag | **全部未移动** |
| 原始项目工作树 | **未修改、未切分支** |

**post-push receipt：不适用（无 push）。**

### 13.2 资源处置（仅自有资源）—— 已执行，**ALL_TRUE（11 检查）**

私有 `r10_cleanup.py`，先**正向识别**（cmdline 含 uvicorn/streamlit **且** cwd == 本工作树）再发信号：

| 检查 | 结果 |
|---|---|
| `pid_23588_positively_identified` / `pid_23588_stopped` | PASS（cwd == 工作树） |
| `pid_23589_positively_identified` / `pid_23589_stopped` | PASS（cwd == 工作树） |
| `cluster_identity` | PASS |
| `drop_mp_refactor_20261217_r10smoke` | PASS（已删除） |
| `drop_mp_refactor_20261217_r10env2` / `…_r10drill` | PASS（**absent —— 从未创建**） |
| `no_r10_databases_remain` | PASS（`[]`） |
| `anchor_and_foreign_databases_untouched` | PASS（`lost=[]`） |
| `no_harness_processes` | PASS |

- 处置前自有清单：`[mp_refactor_20261217_r10smoke, mp_refactor_20261217_suite]`；
  处置后：`[mp_refactor_20261217_suite]`。
- **`mp_refactor_20261217_suite` 保留**：它是 **RUN 级**、已在守卫注册表中登记的一次性全套库，
  **不是 R10 泄漏**（G5 已确认零 `worker_*` / `suite_*` 临时泄漏）。
  清理脚本只删除 R10 专有名，**刻意不触碰**它。
- **未触碰**任何锚点库 / 外部库 / staging 数据；**未停止/重启/替换**任何用户原有服务
  （原有 :8000/:8001 监听全程未动）。
- env2 / drill 相关库**从未创建**（脚本未运行）。

---

## 14. 签署

> Main（最终独立验收负责人）声明：
> 本文件全部门禁结论均来自**本次实际执行**的 Git 核实、pytest 实跑、CLI/浏览器实跑、
> SQL 独立推导与独立构造的反例；**未直接采信**任何先前 Codex / Claude Code 会话的
> 实施结论、测试数字、评分或 PASS 声明。
> **未修改**任何应用代码、测试、配置、迁移或既有 evidence；
> **未削弱**任何断言；**未重跑**全套测试以刷绿；**未修改** harness。
> **未创建** commit / tag / push。所有 NOT EXECUTED 项均如实标注，**未记为通过**。
> 所有输出**不含**凭据、连接串或敏感配置。
> A 与 B 的独立报告由其各自独占写入并签署，Main **未重写**，分歧在 §7 显式保留。
>
> **最终判定：HOLD。**
>
> 验证 HEAD：`d6442a8469857ad7512720be4a4b0ceb2b410ac8`（R09，HEAD 未移动，可执行路径 0 行 diff）
> 记录时间：2026-12-18 UTC
> 会话起点 04:37:51Z；harness 04:50:11Z→05:11:26Z；A 04:37:17Z→05:16:15Z；
> B 04:37:51Z→05:11:48Z（+报告撰写）。

*本文件为 R10 Main 产物。Agent A 拥有 independent-audit.md；Agent B 拥有 reproduction.md。*
