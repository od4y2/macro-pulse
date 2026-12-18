# R10 · 架构独立评估（Main）

> 本文件由 Main 撰写并拥有，是 `evidence/R10/readiness.md` §9 的展开。
> **Agent A 的 `independent-audit.md` 是其独占产物，Main 未重写、未代替。**
> 本文件的度量是 **Main 自有实现**（私有 `r10_arch_metrics.py`，AST 构图 + Tarjan SCC），
> 只读两个已逐字验证的一次性 checkout（`checkout-base` 249 文件 / `checkout-prev` 281 文件，
> G11 **ALL_IDENTICAL，0 失配**），**不依赖工作树文件，不依赖任何既有脚本或既有数字**。
> 与 A 的口径差异在 §9 显式声明，**不做静默调整**。

---

## 0. 基线与口径

| 项 | 值 |
|---|---|
| BASE | `809d8ba369dbc51396affc506c9e72c962c2954a`（U16.7 正式执行基线） |
| R09 / PREV | `d6442a8469857ad7512720be4a4b0ceb2b410ac8` |
| HEAD tree | `cd342f1085e3cb802d3e833d1d78759efd34f70e`（**与 R09 完全一致**；可执行路径 0 行 diff，仅 5 个 Main 自有状态文档被修改） |
| 解释器 | `~/venvs/mp-dev/bin/python` 3.13.14 |
| 原始产物 | `~/.macropulse/refactor/refactor-20261217/R10/main/arch-metrics.json`（含**完整逐模块边表**） |

**Main 度量口径（自行声明）**

- 物理行数 = `len(text.splitlines())`。
- production = `app/` + `src/` 下 Python；tests = `tests/`；scripts 的 `.py` 与 `.js` **分开计数**；
  `alembic/` 单列；`data/`、`evidence/`、`node_modules/`、`.git/` 排除。
- 函数计数含 async / 方法 / 内层 `def`；span = `end_lineno - lineno + 1`。
- **metric（Main 定义）** = `1 + 函数体内控制流决策节点数`，节点集为
  `If / For / AsyncFor / While / Try / TryStar / ExceptHandler / With / AsyncWith / Match /
  match_case / IfExp / comprehension`，另加每个 `BoolOp` 的 `len(values) - 1`。
  **这是一个自定义口径，与 A 的 metric 定义不同**，绝对值不可直接比较（§9）。
- 嵌套深度按 AST 层级统计 `If / For / AsyncFor / While / Try / TryStar / With / AsyncWith / Match`。
- 依赖边：AST `Import` / `ImportFrom`（含相对导入），解析到**最长前缀匹配的项目内模块**，去自环。
- SCC：Tarjan 强连通分量，仅报告 `len > 1` 或含自环者。

---

## 1. 真实依赖图（BASE vs R09）

### 1.1 总量

| | 模块数 | 有向边数 | SCC 数 |
|---|---|---|---|
| **BASE** | **96** | **274** | **1** |
| **R09** | **114** | **385** | **2** |

模块 +18（**18 新增 / 0 删除**），边 +111（+40.5%）。
**模块数与边数与 A 的独立测量精确一致**（A §3.2：96/274/1 → 114/385/2）。

### 1.2 层聚合图（Main 实测，数字为边数）

**BASE**

```
app(entry) ──22──> views ──45──> views(内部)
    │                 ├──5──> briefing ──17──> briefing(内部)
    ├──1──> db.base   ├──3──> metrics
    ├──1──> ops.db_sentinel   ├──4──> catalog ──1──> scope
    ├──1──> briefing  ├──2──> case_study
    ├──1──> case_study├──1──> connectors
    ├──1──> catalog   └──2──> scope
    ├──1──> cloud_runtime
    ├──1──> features ──28──> views   ← 特征层反向依赖视图层
    └──1──> ops        └──11──> features(内部)

ops ──11──> connectors ──10──> connectors(内部)
ops ──7──> db      features ──3──> catalog
quality ──1──> api      report ──2──> lenses
```

**R09**

```
app(entry) ──9──> ui ──74──> views ──45──> views(内部)
    │            ├──5──> features      ├──6──> analysis   ← 新增：视图委托纯计算
    │            ├──2──> analysis      ├──5──> briefing
    │            ├──2──> briefing      ├──3──> catalog
    │            ├──3──> case_study    ├──1──> connectors
    │            └──8──> ui(内部)      └──2──> scope
    ├──6──> views
    ├──1──> catalog          【入口不再 import db / ops / briefing / case_study】
    ├──1──> cloud_runtime
    └──1──> features ──2──> analysis   ← 新增：特征委托纯计算

analysis(新层, 5 模块)
    analysis/__init__ ──> aggregation, research, vintage
    aggregation ──> publication
    research ──> {analysis, aggregation, vintage, catalog, metrics, metrics.transforms}
    publication ──> ∅      vintage ──> ∅        ← 两个纯叶子
    【analysis 对 db / views / ui / api / connectors 的边数 = 0】

ui(新层, 10 模块)  【ui 对 db 的边数 = 0】
ops ──9──> connectors（BASE 为 11）
```

### 1.3 入口扇出 —— 最显著的真实改善

| | 入口直接依赖数 | 是否 import `db` | 是否 import `ops` |
|---|---|---|---|
| **BASE** | **29** | **是**（`macropulse.db.base`） | **是**（`macropulse.ops.db_sentinel`） |
| **R09** | **18** | **否** | **否** |

**BASE 入口的 29 个直接依赖**（Main 实测全量）：
`briefing.prose`、`case_study.macro_episodes`、`catalog`、`cloud_runtime`、**`db.base`**、
`features`、**`ops.db_sentinel`**，以及 **22 个 `views.*`**
（annotations / annual_comparison / assembly / briefing_view / charts / chrome_css / client /
fetch / gdp_levels / header / indexing / international_rates / labels / naming / overview /
pairing / regression / replay / revisions / sparkline / summary / vintage_archive）。

**R09 入口的 18 个直接依赖**：
`catalog`、`cloud_runtime`、`features`、
**`ui.navigation` / `ui.renderers` / `ui.renderers.{briefing,comparison,country,overview,provenance,research}` / `ui.state`**（9 个），
以及 **6 个 `views.*`**（charts / chrome_css / client / fetch / labels / naming）。

**判断**：
1. **入口从"上帝模块"变为组合根**：22 个 views 直连 → 6 个；新增 9 个 ui 直连是**显式六路分派**的代价。
2. **`db.base` 与 `ops.db_sentinel` 两条边在 R09 图中彻底消失** ——
   这是 **A4（UI 不再自建 engine / 诊断改服务侧点击门控）在依赖图层面的独立确证**，
   与 `readiness.md` §2 的浏览器实证**互为佐证**。
3. **入口不再 import `briefing` / `case_study` / `ops`** ⇒ 编排职责已下沉。
4. **但新增 TAB 仍需改入口分派**（无 tab 注册表）—— 与 A §6.3 的判断一致。

### 1.4 新增的 7 条"视图/特征 → 纯计算"委托边（A3 / E1 / E2 / E4 的图证据）

| 源 | 目标 |
|---|---|
| `views.annual_comparison` | `analysis`、`analysis.aggregation` |
| `views.indexing` | `analysis.vintage` |
| `views.pairing` | `analysis.research` |
| `views.regression` | `analysis.research` |
| `views.replay` | `analysis.publication` |
| `features.research_cases` | `analysis.research` |
| `features.result` | `analysis.research` |

**BASE 中这些边全部不存在**（BASE 无 analysis 层）。
⇒ **重复计算被抽取到唯一纯计算层，并由真实 import 边委托**，不是空洞转发：
`analysis` 层自身有 7 条内部边 + 3 条对外（catalog / metrics / metrics.transforms），
`publication` 与 `vintage` 是**零出边叶子**，说明它们是真实实现而非包装。

---

## 2. 环（SCC）与冷导入

### 2.1 BASE：1 个环

`macropulse.views ⇄ macropulse.views.labels ⇄ macropulse.views.regression`

`QUALITY_GATES.md:7` 对此有**明确且专属**的豁免：
"Existing `src/macropulse/views/__init__.py:25` → `labels.py:38` → `regression.py:34` → package
(pairing) is a static package edge, not a proven crash. Test both cold import orders."

### 2.2 R09：**2 个环 —— 新增 1 个**

新增环：**`macropulse.analysis ⇄ macropulse.analysis.research`**，恰由两条边构成：

| 边 | 位置 | 内容 |
|---|---|---|
| `analysis → analysis.research` | `src/macropulse/analysis/__init__.py:30` | `from macropulse.analysis.research import (ALGORITHM_VERSION, …)` |
| `analysis.research → analysis` | `src/macropulse/analysis/research.py:74` | `from macropulse.analysis import aggregation as aggregation_kernel` |

**Main 判定（与 A 的 N6 收敛，但由 Main 自有 Tarjan 独立复现）**：

- `QUALITY_GATES.md:7` 原文 "**No new cycle**" 是**字面门禁**。
  该文件对 views 环的豁免是 **views 专属**的，**不覆盖新增的 analysis 环**。
- A 的 **13/13 新鲜解释器冷导入**证明它**不是运行时崩溃**（两种顺序、两个环均通过）；
  Main 同意这一定性，且 Main 的图分析显示 `research → analysis` 取的是
  `aggregation` 子模块（`analysis/__init__` 在 :30 之前已 import 过 aggregation），
  因此**存在一个可行的导入顺序**使其不崩溃。
- **但"不崩溃" ≠ "符合门禁"。** ⇒ **门禁字面偏离成立（P1）**，
  **在把 R09 称为"门禁全绿"之前必须处置**：
  (a) 消环 —— 移除 `__init__.py:30` 的 re-export，或改为模块级 `__getattr__` 惰性转发；
  (b) 或在发布说明中记录**显式豁免及其理由**。
  **Main 不建议默认视为合规。**
- **本次未修复**（R10 禁止修改代码）。

### 2.3 冷导入验证的归属与限制

- **Main 的 27 模块全量冷导入门禁：NOT EXECUTED**（停在第一个失败门禁，见 `readiness.md` §4）。
- **A 以自有 13/13 探针独立验证**：两条环的两种顺序均不崩溃；
  analysis 层加载 **100 个模块**时**零** streamlit / plotly / sqlalchemy / httpx。
- **B 的 PM5** 独立佐证两序。
- ⇒ **冷导入"不崩溃"有独立支撑；但 Main 的全量门禁未执行，不记为通过。**

---

## 3. 复杂度与"负担迁移"

### 3.1 Main 实测总表

| 度量 | BASE | R09 | 变化 |
|---|---|---|---|
| production 行数 | 33154 | 37549 | **+4395（+13.3%）** |
| production 文件 | 96 | 114 | **+18 / −0** |
| tests 行数 | 47745 | 61001 | **+13256（+27.8%）** |
| tests 文件 | 87 | 99 | +12 |
| scripts `.py` 行数 / 文件 | 6419 / 23 | 6419 / 23 | **0（逐字一致）** |
| scripts `.js` 行数 / 文件 | 8187 / 3 | 8187 / 3 | **0（逐字一致）** |
| alembic 行数 / 文件 | 352 / 5 | 541 / 7 | +189 / +2 迁移 |
| **`app/dashboard.py` 行数** | **4072** | **425** | **−89.6%** |
| **dashboard 函数 metric 之和** | **121** | **4** | **−96.7%** |
| dashboard 最大函数 metric | 55 | 4 | −92.7% |
| dashboard 最大嵌套深度 | 5 | 1 | −4 |
| **production 函数数** | **664** | **761** | **+97** |
| production metric>15 函数 | 41（6.2%） | 53（7.0%） | **+12，占比上升** |
| **最大函数 metric** | **77** | **109** | **+41.6%** |
| 最大函数 span | 325 | **753** | **+131.7%** |
| 峰值嵌套深度（含 tests） | 6 | 8 | +2 |

**production 函数数 664 → 761 与 A 的测量精确一致**，是本次最强的口径校准点。

### 3.2 复杂度 Top 5（Main 口径，span / metric / 位置 / 名称）

**BASE**

| span | metric | 位置 | 函数 |
|---|---|---|---|
| 241 | **77** | `src/macropulse/features/releases_timeline.py:454` | `build_timeline` |
| 295 | 55 | `app/dashboard.py:814` | `_render_research_case` |
| 192 | 55 | `src/macropulse/features/research_cases.py:693` | `build_vintage_result` |
| 254 | 44 | `src/macropulse/views/pairing.py:373` | `build_pair_sample` |
| 187 | 40 | `src/macropulse/features/releases_timeline.py:843` | `build_replay_timeline` |

**R09**

| span | metric | 位置 | 函数 |
|---|---|---|---|
| **753** | **109** | `src/macropulse/ui/renderers/overview.py:137` | `render_overview` |
| 706 | 90 | `src/macropulse/ui/renderers/comparison.py:139` | `render_comparison` |
| 649 | 80 | `src/macropulse/ui/renderers/provenance.py:115` | `render_provenance` |
| 474 | 78 | `src/macropulse/ui/renderers/country.py:79` | `render_country` |
| 241 | 77 | `src/macropulse/features/releases_timeline.py:454` | `build_timeline`（**未变**） |

### 3.3 判断：负担被**迁移**，未被**消除**

1. **入口治理成效巨大且真实**：4072→425 行、metric 之和 121→4、最大深度 5→1。
   这**不是**空洞转发 —— 决策确实下沉到了 `ui/renderers/*` 与 `analysis/*`（§1.4 的 7 条委托边）。
2. **但系统总复杂度上升**：最大函数 metric 77→109，metric>15 函数 41→53，
   Top 4 全部是**新的 renderer**。`render_overview` 单函数 753 行 / metric 109，
   **比 BASE 最复杂函数还复杂 41.6%**。
3. **`features/releases_timeline.py:454 build_timeline` 在两点完全相同（241/77）** ——
   说明 R 系列**未触碰**该既有高复杂度热点。
4. **`QUALITY_GATES.md` 要求 new >15 / depth>5 需逐项理由 + 直接测试**；
   A 指出六个 renderer **未见对应文档**（A2 partial）。Main 的实测**支持该判断**：
   复杂度确实上升且集中在 renderer。
5. **scripts 逐字 0 变化** ⇒ **T3 未被解决**（111 个静态等待原样保留），
   且这正是 `readiness.md` §2 强制门禁失败得以存活的直接原因。

---

## 4. 重复、死代码与依赖声明（Main 复核 A 的结论）

Main **未重做**全量克隆检测与死代码分析（那是 A 的独占范围），但复核了其关键结论：

| 项 | A 的结论 | Main 复核 |
|---|---|---|
| AST 语法克隆 | **3 组 / 7 处，三个时点完全相同 —— 无新增克隆** | 采纳；Main 的图分析未见新增重复层 |
| 唯一"未使用候选" | `briefing/facts.py:53 _period_is_iso` —— **Pydantic 装饰器按名调用，不是死代码** | **同意，不建议删除**。这是"未使用候选 ≠ 死代码"的正确判别 |
| 真正的死赋值 | `app/dashboard.py:120 PROFILE_REGISTRY`（全仓库 1 次出现） | **N5 / P3**，采纳 |
| 依赖声明 | 9 项声明 / 7 项实际导入 | 采纳 |
| **未声明测试依赖** | **numpy**（`tests/test_regression.py:34`）、**pandas**（`tests/test_briefing_lab.py:43`），**恰好 2 个文件** | **N4 / P2 成立**。直接影响"3370 passed 可从声明依赖复现"的可信度 —— Main 的全套实跑**确实依赖契约外环境包** |
| 模型/迁移列类型 | `BriefingClaim.briefing_run_id`（`models.py:294–296`）推断 **Integer**，迁移为 **BigInteger**；`BriefingPaidLedger`（`:423–425`）显式 BigInteger | **N2 / P2 成立**；`create_all` 掩盖分歧，**无 parity 测试** |
| 遗留测试 URL 夹具 | `tests/test_u14_alfred_history.py:763` `macropulse_test`（inert） | **N7 / P3**，采纳 |

---

## 5. 模块边界与纯度（Main 实测）

| 边界要求 | BASE | R09 | 判定 |
|---|---|---|---|
| 入口不得 import DB | **违反**（`db.base`） | **0 条边** | **已修复** |
| `ui` 层不得 import DB | 层不存在 | **0 条边** | **达标** |
| `views` 层不得 import DB | 0 条边 | 0 条边 | 达标 |
| 纯计算层不得 import UI/DB/HTTP | 层不存在 | **analysis 对 db/views/ui/api/connectors 边数 = 0** | **达标** |
| 无反向入口 import | — | 无任何模块 import `app.dashboard` | 达标 |
| 中央 AST 边界检查器 | 子串式 | `tests/test_import_boundaries.py` 8 项 AST 测试（Main G1 实跑通过） | **中央检查器 RESOLVED** |
| 子串断言全量迁移 | 59 行 | **48 行仍存于约 19 文件**（A 测量） | **partial（T2）** |

**A 的 13/13 冷导入 additionally 证明**：analysis 层加载 100 模块时零 streamlit/plotly/sqlalchemy/httpx。
**Main 的图分析独立佐证**：analysis 的对外边只有 `catalog`、`metrics`、`metrics.transforms`。

---

## 6. 未来扩展接缝（Main 实测接口）

### 6.1 Provider 绑定接缝 —— **真实可用，已实测**

`src/macropulse/connectors/adapters.py`（129 行，Main 全文读）：

| 位置 | 接口 |
|---|---|
| `:38` | `FetchTarget` Protocol |
| `:46` | `ProviderBinding(NamedTuple)` |
| `:53/:58/:63/:68` | `fetch_world_bank` / `fetch_fred` / `fetch_ilostat` / `fetch_bis` |
| `:73–:88` | 惰性工厂（`_bis_factory` 在函数体内 import `BisConnector`） |
| `:96` | `PROVIDER_BINDINGS` —— **恰好 4 个** |
| `:104` | `binding_for` —— 未知 system 抛 `ValueError(f"unknown source system {system!r}")` |
| `:112` | **`register_binding`** |
| `:121` | `connector_for` |
| `:126` | `fetch_via_binding` |

**Main 在 G12 中实际注入了第五个伪造 binding `r10probe` 并成功分派**（40 检查 ALL_TRUE 的一部分）。
⇒ **这是本次唯一被"实际注册第二个条目"证明可用的扩展接缝。**

### 6.2 Feature / Case / Profile / Timeline 注册表

A §7 记录四个注册表各由"只经 register 的第二条目"证明。Main 复核其接口存在性：
`FeatureDescriptor` / `FeatureResult` / `KNOWN_CAPABILITIES` / fallback 全保留。

**但 Main 追加一条实质限制（`readiness.md` §6 M1）**：
`tests/r09_market_fixture.py:266 load_rows` 是注册进
`FeatureDescriptor(id="r09-market", loader=load_rows)`（`:286 register()`）的**唯一 loader 实现**，
而 **`grep -c load_rows tests/test_r09_point_in_time.py` = 0** —— **该接缝从未被任何测试调用**。
实测它对 ISO 字符串 `day` **静默**判为 unavailable，对 ISO 字符串事件时间戳抛**未捕获 AttributeError**
（`:127 available()` 只捕获 `ValueError`，`:16 utc()` 对非 datetime 调 `.utcoffset()`）。
⇒ **不能把"存在注册接口"等同于"扩展点已被验证"。**

### 6.3 资产身份接缝 —— **仅存在于 tests/**

`tests/r09_market_fixture.py`：`:23 Listing(issuer, instrument, listing, venue, symbol, country)`、
`:71 Session`、`:95 session(day, venue)`、`:118 Event`、`:159 adjusted`、`:175 quote`、
`:185 eligible`、`:197 select_vintage`、`:214 load`。

**生产侧零对应物**：
- `src/macropulse/db/models.py:199–211` `uq_observation_identity` =
  `(indicator_id, country_iso3, period, vintage, source_id)` —— **无 venue / listing**。
- `:170–172` `country_iso3` **NOT NULL + FK**。
- `src/macropulse/catalog.py:22` `FREQUENCIES = ("monthly","quarterly","annual")` —— **无 daily/intraday**。
- `grep src app scripts alembic` 对 `load_rows` / `Listing` / `venue` 的生产引用：**无**。

### 6.4 一个真实的多资产消费者仍然需要什么（Main 判断）

1. **身份维度**：`uq_observation_identity` 增加 venue/listing（或引入独立 instrument 表）；
   `country_iso3` 的 NOT NULL + FK 需重新设计（发行人 ≠ 上市地 ≠ 国家）。
2. **频率扩展**：`FREQUENCIES` 增加 daily/intraday，并贯通聚合、vintage、replay。
3. **时间语义**：真实交易所日历 + 时段对齐 + 盘中 cutoff（E1 生产 open）。
4. **接缝测试**：`load_rows` 形态的 loader 必须有**真实形态输入**（ISO 字符串、缺失字段、
   零/非法价格）的**失败反例测试**，而非仅活体对象。
5. **真实端到端证明**：R09 的内存态合成证明**不构成**生产能力证据。

---

## 7. 架构演进判断

**真实进步（可独立复现）**

1. 入口从 29 直连 / 4072 行 / metric 和 121 → 18 直连 / 425 行 / metric 和 4。
2. **UI↔DB 隔离在图层面确证**：`db.base`、`ops.db_sentinel` 两条入口边消失。
3. **新增纯计算层 analysis**（5 模块，2 个零出边叶子），7 条真实委托边消除重复计算。
4. **新增 ui 层**（10 模块），六路显式分派，无 god-context、无反向入口 import。
5. 测试 +27.8%，全套 3370 passed / 0 skipped（Main 实跑）。
6. 中央 AST 边界检查器取代子串断言（T2 主体）。
7. Provider 分派统一到唯一绑定表（A5），并被 Main 的第五 binding 注入实测证明可扩展。

**真实退步 / 未解决**

1. **新增 SCC**（`analysis ⇄ analysis.research`）—— **字面门禁偏离**。
2. **复杂度负担迁移而非消除**：最大函数 metric 77→109，Top 4 全是新 renderer，
   `render_overview` 753 行 / metric 109。
3. **scripts 逐字 0 变化** ⇒ T3 open，且**直接导致本次强制门禁失败**。
4. **E4 残留**：`views/assembly.py:82–92` 另一套较弱 max-vintage（Main 复核后收窄为
   **显示标记** `is_latest_vintage` 不一致，非取值分歧；**无 parity 测试**）。
5. **S1 两项 defer 债务从未落地**（总时限 watchdog、`pending_reconcile` 对账 worker）。
6. **N1 版本未 bump**（`pyproject.toml:7` 与 `src/macropulse/__init__.py:1` 均为 `0.1.6`），
   而 15 个新安装模块在 `app/dashboard.py:64-76` **无保护导入** ⇒ 云端 stale-wheel 风险。
7. **N2 列类型分歧**无 parity 测试。
8. **扩展接缝未被测试**（M1）。

**系统性模式**：**"已披露但无人承接"**。
E4 assembly、N2 列类型、N3 哨兵点击（`docs/decisions.md:128` 明文移交 R08）、
S1 watchdog/对账 worker —— 均曾被明确披露并移交，后续单元未承接。
**披露被当成了处置。** 这是比任何单点缺陷更值得修复的**流程**问题。

---

## 8. 独立评分依据

**Main 不重新评分。** 评分是 Agent A 的独占产物（`independent-audit.md` §6，含逐项算术）。
Main 采纳其结果并声明依据：

| 维度 | BASE | R09 | 增量 |
|---|---|---|---|
| **架构总体** | **69.75** | **82.25** | **+12.50** |
| **可维护性** | **63.75** | **77.50** | **+13.75** |
| **可扩展性** | **63.00** | **78.75** | **+15.75** |

（原始审计 @ `a15316c` 为 70 / 65 / 63。）

**Main 对评分的立场**：

1. **85+ 目标未达成**（82.25 < 85）。A 拒绝为凑分抬项，**Main 支持该立场**。
   **85+ 是目标，不是门禁** —— Main 明确区分，**不将其单独作为 HOLD 理由**。
2. **±5 分差异无统计意义**（A 声明，Main 采纳）。因此 **+12.50 / +13.75 / +15.75**
   应读作"显著正向"，而非精确度量。
3. **Main 的独立度量支持该方向**：入口 −89.6% 行 / −96.7% metric 和、
   UI↔DB 边消失、7 条真实委托边、纯计算层零 UI/DB 边 —— 这些是**加分的客观依据**；
   新增 SCC、最大函数 metric +41.6%、renderer 复杂度文档缺失、接缝未测试 ——
   这些是**扣分的客观依据**。
4. **Main 未发现任何"度量游戏"**（空洞转发 / 把决策藏在模块级）：
   `analysis` 有 7 条内部边 + 3 条对外边，`publication`/`vintage` 是零出边叶子，
   `ui → views` 74 条边是真实调用而非包装。

---

## 9. 与 Agent A 的口径差异（显式声明，非分歧）

| 度量 | A | Main | 说明 |
|---|---|---|---|
| production 行数 / 文件 | 33154/96 → 37549/114 | **完全相同** | **精确一致** |
| tests 行数 / 文件 | 47745/87 → 61001/99 | **完全相同** | **精确一致** |
| scripts py/js | 6419 / 8187，0 变化 | **完全相同** | **精确一致** |
| alembic | 352/5 → 541/7 | **完全相同** | **精确一致** |
| dashboard 行数 | 4072 → 425 | **完全相同** | **精确一致** |
| **production 函数数** | **664 → 761** | **完全相同** | **精确一致（最强校准点）** |
| 模块 / 边 / SCC | 96/274/1 → 114/385/2 | **完全相同** | **精确一致** |
| dashboard "metric" | 450 → 22 | **函数 metric 之和 121 → 4** | **口径不同**（A 未公开其 metric 定义；Main 公开为控制流决策节点计数）。**方向与结论一致，绝对值不可比。** |
| 最大函数 metric | 81 → 99 | **77 → 109** | **口径不同**。**方向一致（上升）**，绝对值不可比。 |
| metric>15 函数 | 47 → 59（7.1%→7.8%） | **41 → 53（6.2%→7.0%）** | **口径不同**。**方向一致（上升）**。 |
| 峰值嵌套深度 | 9 @dashboard:2375 → 2 @170 | **6（含 tests）→ 8**；dashboard **5 → 1** | **口径不同**（A 计 `elif` 且遍历范围不同）。**dashboard 深度大幅下降的结论一致。** |
| 最长函数 span | `dashboard_css` 325 | **325** | **精确一致** |

**Main 声明**：以上差异**全部是度量口径差异，不是事实分歧**。
凡口径不同者，Main **只主张方向与结论**，**不主张绝对值可比**，
且**未对任何数字做静默调整以迎合既有声明**。

---

## 10. 签署

> Main 声明：本文件全部度量由 **Main 自有 AST + Tarjan 实现**在**已逐字验证的一次性 checkout**
> 上独立测得，原始产物（含完整逐模块边表）保存在仓库外私有目录；
> **未复用**任何既有脚本、既有数字或既有评分作为测量来源；
> **未重写、未代替** Agent A 的 `independent-audit.md`；
> **未修改**任何应用代码、测试、配置、迁移或既有 evidence；
> 所有 NOT EXECUTED 项均如实标注。
>
> **架构结论**：入口治理与 UI/DB 隔离**成效真实且可独立复现**；
> 但**新增 SCC 违反字面门禁**、**复杂度负担迁移而非消除**、**扩展接缝未被测试**。
> **85+ 目标未达成（82.25）。**
> 详见 `readiness.md` §10 的最终判定：**HOLD**。
>
> 验证 HEAD：`d6442a8469857ad7512720be4a4b0ceb2b410ac8`（HEAD 未移动，可执行路径 0 行 diff）
> 记录时间：2026-12-18 UTC

*本文件为 R10 Main 产物。Agent A 拥有 independent-audit.md；Agent B 拥有 reproduction.md。*
