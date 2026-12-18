# R10 · Agent A 独立架构审计报告

## 0. 身份、独立性与审计基线

**角色**：R10 Final Independent Validation — Agent A（Independent Architecture Auditor）。

**独立性声明**：本人**未参与本次验收范围内任何代码、测试、迁移、配置或证据的实现**。本报告的全部结论均由本人直接从 Git 对象（`git ls-tree` / `git cat-file --batch` / `git show` / `git diff` / `git grep`）与仓库中已提交的源码、测试、文档、证据重新测量与阅读后独立形成。本人**未继承**任何先前 Codex / Claude 会话的结论、测试数字、评分或 PASS 判定；凡引用既有证据中的数字，均另行独立复核，复核结果在正文中逐项标注。本人**未读取、未参考、未等待** Agent B 的 `evidence/R10/reproduction.md`。

**报告生成时间（UTC）**：`2026-12-18T05:08:13Z`（取自 `date -u`）。

### 0.1 受审 SHA（全部经 `git rev-parse` / `git ls-tree` 核实）

| 锚点 | 完整 SHA | 用途 |
|---|---|---|
| U12 | `4ddeab4b1c255620d06f8490f8f58fdca1cc965a` | 清单校准 |
| U16 | `9f9482a3ecc3758478b49225e9d66be560d1833e` | 清单校准 |
| AUDIT（U16.6 原始审计点） | `a15316cbdecbfdf3a305ef935ab80180ccd804df` | **仅用于溯源与校准**，不作为验收基线 |
| BASE（U16.7 执行基线） | `809d8ba369dbc51396affc506c9e72c962c2954a` | 重构前对照 |
| PREV = R09 = HEAD | `d6442a8469857ad7512720be4a4b0ceb2b410ac8` | 重构后受审点 |

分支 `codex/macropulse-refactor-20261217`，工作树在审计开始与结束时均为 clean（`git status --porcelain` 空输出）。BASE→R09 共 11 个提交：`b5917c9 R01`、`f010bfb R02`、`aaf50a9 R03`、`fb5c2b6 R04`、`14901f6 R05`、`aef6294 R05.1`、`4b728b6 R06`、`4bc2386 R07`、`5106647 R08`、`a806178 R08.1`、`d6442a8 R09`；`git diff --stat` 合计 121 文件、+36062 / −5345。

### 0.2 环境指纹

- 工作树：`/Users/henryliu/Developer/macro-pulse-refactor-20261217`（全程未 cd 离开）
- 平台：darwin / Darwin 24.6.0 / macOS 15.7.4
- 解释器：`~/venvs/mp-dev/bin/python` = **CPython 3.13.14**（原始审计标注为 Python 3.12 AST；见 §2.3 偏差说明）
- 已安装关键库（仅版本，不含任何凭据）：streamlit 1.68.0、plotly 7.2.0、sqlalchemy 2.1.10、httpx 0.29.0、fastapi 0.168.1、pydantic 2.14.4
- 只读参考仓库：`/Users/henryliu/Developer/macro-pulse`（未修改、未切换分支）
- 私有草稿目录（仓库之外）：`/Users/henryliu/.macropulse/refactor/refactor-20261217/R10/A/`

### 0.3 环境指纹中发现的实质性问题（影响一切"导入"类结论）

`~/venvs/mp-dev` 中的 editable 安装（`__editable__.macropulse-0.1.5.pth`）把 `macropulse` 解析到 **原始仓库** `/Users/henryliu/Developer/macro-pulse/src/macropulse/__init__.py`，即 **BASE 之前的旧树，其中不存在 `analysis/` 与 `ui/`**。其 dist-info 标注 0.1.5，而两个仓库源码中的 `__version__` 均为 0.1.6 —— **版本号无法区分二者，只有路径可以**。

使 pytest 解析到工作树的是 `pyproject.toml:17-18` 的 `pythonpath = ["src"]`。`app/dashboard.py:17-19` 的 docstring 已把此事记录为已知问题 "E01"（"until the editable install is repaired in E01"）。

因此本人所有导入探针均强制 `sys.path.insert(0, <worktree>/src)` 并断言 `macropulse.__file__` 以工作树 `src` 开头，否则判定探针无效。任何未做此断言的"导入通过"结论都不可信。

---

## 1. 验证范围与限制（本人**未**执行的事项及原因）

本节为强制披露。以下事项**本人一律未执行**，原因是任务红线明确禁止，且其所有权属于 Main：

| 未执行事项 | 原因 |
|---|---|
| 完整 pytest 运行（任何规模） | 红线禁止；Main 独占。本报告中所有测试数量均为**静态 AST 计数**或**引用已提交证据**，并明确标注来源 |
| 数据库创建 / 修改 / 删除 / 连接 | 红线禁止。T1 守卫仅以**离线**方式探针（`load_provisioning` / `parse_target_url` 文档化为离线校验器，不建连接） |
| 任何网络请求、付费 API / 模型调用 | 红线禁止。S1/S2 的付费边界仅做静态代码与已提交测试审读 |
| 启动服务（uvicorn / streamlit）、运行浏览器 | 红线禁止。T3 与冒烟结论仅基于 `scripts/` 源码与已提交证据 |
| 任何 git 状态变更（commit/push/tag/branch/checkout/stash/reset/add/clean） | 红线禁止。仅使用只读查询 |
| 修改任何应用代码、测试、配置、迁移、既有证据 | 红线禁止。本报告是本人唯一的仓库写入 |
| 读取 Agent B 的报告或其部分输出 | 红线禁止，以保证判断独立 |
| 嵌套委派子代理 | 红线禁止。全部工作由本人直接完成 |

**允许的例外执行**：纯 `python -c` / 私有草稿脚本的** fresh-interpreter 冷导入**探针（不触网、不触库），共 13 例；以及 T1 守卫的**离线**拒绝矩阵探针（21 个 URL 用例 + 7 个畸形记录用例，全部使用虚构非机密值）。

**方法学限制（必须与"差异"区分）**：

1. **近似圈复杂度不是 McCabe**。按任务规定实现为 `1 + (if + 条件表达式 + for/async for + while + except + 布尔运算符连接数 + 每个推导式生成器 + 每个推导式过滤条件)`，统计**整个子树含内层 def**；`match` 分支**不计**；文件级 metric 只加一次基数。它衡量的是**分支负担代理量**，不能与逐函数 McCabe 直接比较。
2. **静态 parametrize 计数器只展开字面量 `ast.List` / `ast.Tuple`**。凡参数为 `Name`（如 `_BOUNDARIES`、`sorted(FOUR_SYSTEMS)`）一律按 1 计，因而**系统性低估**。本人对关键文件另行读源码手工核定（见 §2.4），凡低估处标注为 **non-comparable（方法限制）**，绝不作为与证据的"差异"上报。
3. **AST 克隆检测**仅比较函数体 `ast.dump(ast.Module(body=fn.body, type_ignores=[]), include_attributes=False)`，排除位置、签名、装饰器；span ≥ 6 才计入。它检测**语法级重复**，与**语义级重复**分开统计（§3.4）。
4. **未使用候选**只是候选。动态分派、字符串 `getattr`、Pydantic / SQLAlchemy 钩子、Streamlit 回调、JS 与条件路径均不在静态证明范围内（§3.5）。
5. **无法观测 Streamlit Community Cloud 的 wheel 缓存**（禁止网络）。§5 的 N1 因此表述为**条件性风险 + 可客观验证的纪律违规**，而非已观测到的线上故障。
6. `STATUS.md` 单行段落极长（前 27 行约 57k tokens），Read 返回 PARTIAL 视图。本人**未**逐页通读，改用定向抽取；对该文件的引用仅限已核实行号。

**过程披露（诚实记录）**：审计过程中本人曾两次误将草稿脚本写入仓库内的错误路径 `R10/A/`。发现后**立即删除**并复核 `git status --porcelain` 为空、`R10/` 目录已不存在。**没有任何被跟踪文件被触碰，没有任何既有证据被修改**，工作树已恢复原状。此后所有草稿均写入 §0.2 的私有目录。

---

## 2. 静态清单：独立复现与校准

### 2.1 度量口径（本人自行实现，未复用任何既有脚本）

- 物理行数：`len(src.splitlines())`
- production = `app/` + `src/` 下 Python；tests = `tests/` 下 Python；scripts = `scripts/` 下 Python **与** JS，**分开计数**；`alembic/` 与 `neon.ts` 单列；其余 Python（`other_py`）排除
- 函数计数含 async / 方法 / 内层 def；span = `end_lineno - lineno + 1`
- 嵌套深度按 AST 层级统计 `if / for / async for / while / try / with / async with / match`（含 `elif`、`TryStar`）
- 全部数据取自 Git blob，按 blob oid 去重缓存，不依赖工作树文件

### 2.2 五固定点实测总表

| 点 | production | tests | scripts 合计 (py + js) | dashboard 行/metric | 峰值深度@行 | 函数数 / >15 | 最大函数 metric | alembic | neon.ts | >15 占比 |
|---|---|---|---|---|---|---|---|---|---|---|
| U12 `4ddeab4` | 22455 | 31198 | 5195 (307 + 4888) | 2502 / 239 | 9 @1382 | 455 / 23 | 45 | 264 | 3 | 5.1% |
| U16 `9f9482a` | 27075 | 38690 | 10503 (4304 + 6199) | 2999 / 291 | 9 @1593 | 534 / 32 | 45 | 352 | 3 | 6.0% |
| AUDIT `a15316c` | **31416** | **45271** | **14147 (6419 + 7728)** | **3766 / 405** | **9** @2326 | **634 / 43** | **58** | 352 | 3 | 6.8% |
| BASE `809d8ba` | 33154 | 47745 | 14606 (6419 + 8187) | 4072 / 450 | 9 @2375 | 664 / 47 | 81 | 352 | 3 | 7.1% |
| R09 `d6442a8` | 37549 | 61001 | 14606 (6419 + 8187) | **425 / 22** | **2 @170** | 761 / 59 | **99** | 541 | 3 | 7.8% |

文件数（production / tests / scripts_py / scripts_js / alembic / other_py）：

| 点 | prod | tests | scripts_py | scripts_js | alembic | other_py |
|---|---|---|---|---|---|---|
| U12 | 77 | 59 | 4 | 2 | 3 | 10 |
| U16 | 85 | 73 | 15 | 3 | 5 | 10 |
| AUDIT | 95 | 85 | 23 | 3 | 5 | 11 |
| BASE | 96 | 87 | 23 | 3 | 5 | 11 |
| R09 | 114 | 99 | 23 | 3 | 7 | 11 |

`other_py` 行数 2141（U12/U16）、3193（AUDIT/BASE/R09），全程排除，未计入任何口径。

### 2.3 校准结果：**完全成功**，仅一处定位符不可比

任务给定的 a15316c 期望值 —— production 31416、tests 45271、scripts 14147、dashboard 3766/405、634 函数 / 43 个 >15、最大 58、峰值嵌套 9 —— **本人逐项独立复现，全部精确相等**。

原始审计"最长函数表"7 行亦**逐行精确复现**（span / metric 双值）：

| path:line | 函数 | 审计 span/metric | 本人实测 | 判定 |
|---|---|---|---|---|
| `src/macropulse/views/chrome_css.py:65` | `dashboard_css` | 325 / 1 | 325 / 1 | OK |
| `app/dashboard.py:810` | `_render_research_case` | 295 / 58 | 295 / 58 | OK |
| `src/macropulse/views/charts.py:112` | `line_chart` | 287 / 33 | 287 / 33 | OK |
| `src/macropulse/ops/alfred_history.py:187` | `import_vintage_chain` | 279 / 35 | 279 / 35 | OK |
| `src/macropulse/views/pairing.py:373` | `build_pair_sample` | 254 / 45 | 254 / 45 | OK |
| `src/macropulse/features/research_cases.py:693` | `build_vintage_result` | 192 / 57 | 192 / 57 | OK |
| `src/macropulse/ops/snapshot_import.py:61` | `import_snapshot` | 167 / 14 | 167 / 14 | OK |

**唯一偏差（定位符，非度量）**：审计把 dashboard 嵌套峰值定位在 `app/dashboard.py:2425`；本人的深度遍历报告深度 9 出现在 **:2326**。**深度值一致（9）**，差异源于"首个最深节点 vs 末个最深节点"的并列取舍。标记为 **non-comparable（定位符口径差异）**，**未做任何静默调整**。

**次要注意**：审计标注 Python 3.12 AST，本人使用 3.13.14。在本仓库全部受审文件上**未观察到任何度量差异**（所有校准值精确相等即为证据）。

**额外校准成功**（本人主动追加，非任务要求）：

- R06 `page-contracts.md` §2 声称的 10 个 UI 模块行数**逐个精确复现**：`ui/__init__.py` 4、`ui/state.py` 92、`ui/navigation.py` 17、`ui/renderers/__init__.py` 350、`provenance.py` 763、`briefing.py` 365（R06 时点；R09 为 382）、`country.py` 552、`comparison.py` 844、`research.py` 613、`overview.py` 893。
- dashboard 4289（R05.1）→ 425（R06 / R09）经 `splitlines` 确认。
- 审计的唯一未使用候选、9 项声明依赖 / 7 项实际导入的图景，均精确复现（§3.5）。
- **R07 `provider-contracts.md` 声称"13 函数 / 22 collected"——本人在其自身提交 `4bc2386` 上精确复现**：13 个 test 函数，其中 3 个 `@parametrize("system", sorted(FOUR_SYSTEMS))` 各 4 例 → 10 + 12 = **22**。到 R09 该文件增至 14 函数 / 28 例（新增 `test_refresh_rejects_untrusted_result_before_archive`，6 例，R08.1 时已存在）。**证据数字正确，本人先前的静态计数 19 纯属方法限制。**
- **R09 全套增量 +20 与本人对 `tests/test_r09_point_in_time.py` 的静态用例计数精确吻合**：12 个 test 函数，2 个 parametrize（3 例 + 7 例）→ 12 − 2 + 3 + 7 = **20**。

### 2.4 方法限制导致的 non-comparable（**不是**与证据的差异）

| 项 | 本人静态计数 | 真实值（读源码核定） | 原因 |
|---|---|---|---|
| `tests/test_import_boundaries.py` | 5 | **8**（4 个 `_BOUNDARIES` 参数化 + 3 个自检 + 1 个正对照） | `_BOUNDARIES` 是模块级 `Name`（:63-68），计数器不展开 |
| `tests/test_r07_provider_contract.py` @R07 | 19 | **22**（见 §2.3） | `sorted(FOUR_SYSTEMS)` 是 `Call`，不展开 |

### 2.5 BASE → R09 增量与本人判断

- production **+4395 行（+13.3%）**，文件 96 → 114（**新增 18，删除 0**）
- tests **+13256 行（+27.8%）**，文件 87 → 99
- scripts **0 行变化**（`git diff BASE R09 -- scripts/` 为空；py 6419 / js 8187 完全不变）
- dashboard **−3647 行（−89.6%）**，metric **−428（−95.1%）**，峰值深度 **9 → 2**
- alembic **+189 行**，新增 2 个迁移：`a1b2c3d4e5f6_r03_paid_ledger.py`（78 行）、`c3d4e5f6a7b8_r04_dataset_generation.py`（111 行）
- 函数总数 664 → 761；>15 者 47 → **59**；占比 7.1% → **7.8%**；最大函数 metric **81 → 99**

**核心独立判断：入口的分支负担被"迁移"，而非被"消除"。** 详见 §3.6。

新增 18 个 production 文件（行 / 文件 metric）：

```
analysis/__init__.py            70 /   1     ui/__init__.py                4 /  1
analysis/aggregation.py        352 /  55     ui/navigation.py             17 /  1
analysis/publication.py         29 /   8     ui/state.py                  92 /  6
analysis/research.py          1685 / 189     ui/renderers/__init__.py    350 /  6
analysis/vintage.py            333 /  54     ui/renderers/briefing.py    382 / 33
api/snapshot.py                139 /   8     ui/renderers/comparison.py  844 / 91
briefing/guard.py              647 /  39     ui/renderers/country.py     552 / 67
connectors/adapters.py         128 /   2     ui/renderers/overview.py    893 / 99
                                             ui/renderers/provenance.py  763 / 80
                                             ui/renderers/research.py    613 / 65
```

其中 **15 个是"新安装模块"**（`ui/` 10 个 + `analysis/` 5 个），BASE 时不存在 —— 这是 §5 N1 的关键事实。

---

## 3. 真实依赖图、环、重复、死代码与复杂度

### 3.1 构图口径

静态 AST 导入图：按目标去重；含函数级导入；解析相对导入；`from package import submodule` 同时产生"包节点"与"子模块节点"两条边；节点集与 production 模块集求交；fan-out 去重。外部依赖单列。环检测用 **Tarjan SCC**。

| 点 | 模块数 | 边数 | SCC 数 |
|---|---|---|---|
| AUDIT `a15316c` | 95 | 261 | **1** |
| BASE `809d8ba` | 96 | 274 | **1** |
| R09 `d6442a8` | 114 | 385 | **2** |

AUDIT 的 fan-out 顶值与原始审计**逐项精确相等**：dashboard 29、ops.refresh 15、features.research_cases 14、features.country_profile 11、ops.alfred_history 8、api.main 8。

### 3.2 真实依赖图（BASE vs R09，文本）

下图由实测边集聚合而成，箭头上的数字是**该层→该层的去重边数**。

**BASE `809d8ba`（96 模块 / 274 边 / 1 SCC）**

```
                    ┌──────────────────────────────┐
                    │  app/dashboard.py  (4072 行) │  fan-out 29
                    │  metric 450 · 峰值深度 9      │
                    └──────────────────────────────┘
                       │        │        │   │   │
              22 条    │   1 条 │   1 条 │   │   │  1 条
        ┌──────────────┘        │        │   │   └──────────────┐
        ▼                       ▼        ▼   ▼                  ▼
  ┌───────────┐          ┌──────────┐ ┌────────────┐   ┌──────────────────┐
  │  views    │          │ db.base  │ │ ops.       │   │ briefing.prose   │
  │ (25 模块) │          │ ★UI 直接 │ │ db_sentinel│   │ case_study.      │
  │           │          │  建引擎  │ │ ★UI 直连哨 │   │ macro_episodes   │
  └───────────┘          └──────────┘ └────────────┘   └──────────────────┘
        │  ▲
   45 条│  │  ← SCC: views ⇄ views.labels ⇄ views.regression
        ▼  │     views/__init__.py:25 → labels.py:38 → regression.py:34
  ┌────────────────────────────────────────────┐
  │ features (7)  ──28 条──▶ views             │  ★反向依赖
  │  research_cases 直接 import views.pairing  │
  │  与 views.regression（同一行 :38）          │
  └────────────────────────────────────────────┘
        │
        ▼
  metrics (5) ──▶ db / catalog / quality.missingness
  connectors (7) ──▶ db
  ops.refresh ──11 条──▶ connectors（含 bis/fred/ilostat/worldbank 四个直连）
  api (7) ──▶ db / briefing / metrics / scope
  briefing (7) ──▶ db / metrics / scope
  catalog · lenses · case_study · quality · report · pipeline · scope · smoke · cloud_runtime

  ✗ 无 analysis 层    ✗ 无 ui 层    ✗ 无 connectors.adapters
  ✗ 无 briefing.guard ✗ 无 api.snapshot
```

**R09 `d6442a8`（114 模块 / 385 边 / 2 SCC）**

```
                    ┌──────────────────────────────┐
                    │  app/dashboard.py  (425 行)  │  fan-out 18
                    │  metric 22 · 峰值深度 2       │  纯组合根
                    └──────────────────────────────┘
                       │ 9 条              │ 6 条        │ 1 条
        ┌──────────────┘                   │            └──▶ catalog
        ▼                                  ▼
  ┌──────────────────────────┐      ┌─────────────┐
  │ ui (9 模块)              │      │ views (25)  │  ← 由 22 条降至 6 条
  │  navigation · state      │      └─────────────┘
  │  renderers/{__init__,    │
  │   overview, comparison,  │      ✗ entry → db      : 1 → 0  （A4 已消除）
  │   country, research,     │      ✗ entry → ops     : 1 → 0  （哨兵移交服务端）
  │   briefing, provenance}  │      ✗ entry → briefing: 1 → 0
  └──────────────────────────┘      ✗ entry → case_study: 1 → 0
     │ 74 条 ──▶ views
     │  5 条 ──▶ features        ┌──────────────────────────────────┐
     │  2 条 ──▶ analysis        │ api.snapshot (新)                │
     │  2 条 ──▶ briefing        │   :31 → api.deps                 │
     │  8 条 ──▶ ui 内部         │   :32 → ops.db_sentinel ★服务端  │
     ▼                           └──────────────────────────────────┘
  ┌──────────────────────────┐
  │ features (7)             │──26 条──▶ views （BASE 28 → 26）
  │  research_cases 不再     │── 2 条──▶ analysis.research (:46,:69)
  │  import views.pairing /  │
  │  views.regression        │   ★ 仍 import 10 个 views 模块（:56 等）
  └──────────────────────────┘
                                   ┌────────────────────────────────────┐
  ┌──────────────────────────┐     │ analysis (5, 全新)                 │
  │ views ──6 条──▶ analysis │────▶│  __init__ :21 aggregation          │
  │  annual_comparison:50    │     │           :30 research  ◀─┐        │
  │  indexing:44 → vintage   │     │           :45 vintage     │        │
  │  pairing:32 → research   │     │  aggregation:48→publication│       │
  │  regression:33→ research │     │  research :74 → analysis ──┘ ★SCC2 │
  │  replay:61 → publication │     │           :74,:75 → aggregation    │
  └──────────────────────────┘     │           :80 → vintage            │
                                   │           :81 catalog :82,:83 metrics│
   ★SCC1（既有，未消除）            │  内部 7 条边；对外仅 metrics/catalog │
   views/__init__.py:25            │  ✗ 零 streamlit/plotly/sqlalchemy/httpx│
     → labels.py:38                │  ✗ 零 views/features/app 导入        │
     → regression.py:60 → views    └────────────────────────────────────┘
                                     7 个 stdlib 外部根（__future__, collections,
                                     dataclasses, datetime, hashlib, json, math）

  connectors (8, +adapters)  内部边 10 → 15
  ops.refresh ──9 条──▶ connectors（BASE 11；四个 provider 直连已删除，
                          改为 :47 → connectors + connectors.adapters）
  briefing (8, +guard)  guard:42 → db.models；llm:57 → guard；api:47 → guard
  api (8, +snapshot)    内部边 12 → 17
```

**层间边增量（BASE → R09，仅列变化项）**

| 源层 → 目标层 | BASE | R09 |
|---|---|---|
| entry → ui | 0 | **9** |
| entry → views | 22 | **6** |
| entry → db | 1 | **0** |
| entry → ops | 1 | **0** |
| entry → briefing | 1 | **0** |
| entry → case_study.macro_episodes | 1 | **0** |
| ui → views | 0 | **74** |
| ui → features | 0 | 5 |
| ui → analysis | 0 | 2 |
| ui → briefing | 0 | 2 |
| ui → ui | 0 | 8 |
| features → views | 28 | **26** |
| features → analysis | 0 | 2 |
| views → analysis | 0 | **6** |
| views → metrics | 3 | 1 |
| analysis → analysis | 0 | 7 |
| analysis → metrics | 0 | 2 |
| connectors → connectors | 10 | 15 |
| api → api | 12 | 17 |
| api → ops | 0 | 1 |
| ops → connectors | 11 | **9** |

节点级：**新增 140 条边，删除 29 条**。删除的 29 条中，架构上关键的有：

- `app/dashboard.py:49 → db.base`（BASE）—— **UI 直接建引擎，已删除**
- `app/dashboard.py:54 → ops.db_sentinel`（BASE）—— **UI 直连哨兵，已删除**；R09 改由 `api/snapshot.py:32` 持有
- `features/research_cases.py:38 → views.pairing` 与 `→ views.regression`（BASE，同一行）—— **A3 反向边已删除**
- `ops/refresh.py:48 → connectors.fred`（及 bis / ilostat / worldbank）—— **A5 四处直连已删除**
- `views/pairing.py → catalog / metrics / metrics.transforms` —— 计算内核已下沉至 `analysis.research`

### 3.3 环（SCC）与冷导入验证

**R09 存在 2 个 SCC：**

| SCC | 成员 | 边与行号 | 性质 |
|---|---|---|---|
| SCC1（既有） | `views` ⇄ `views.labels` ⇄ `views.regression` | `views/__init__.py:25` → `labels.py:38` → `regression.py:60` → `views` | 打包边（`from package import submodule`）。BASE 时回边在 `regression.py:34`，R09 移到 `:60`，**环仍存在** |
| **SCC2（新增）** | `analysis` ⇄ `analysis.research` | 前向 `analysis/__init__.py:30`；回边 `analysis/research.py:74`（`from macropulse.analysis import aggregation as aggregation_kernel`） | **与 SCC1 同一类打包边** |

**冷导入验证（本人独立执行，13 例 fresh interpreter，全部 exit 0）**：

- 两个环的**两种冷导入顺序**均通过（先包后子模块 / 先子模块后包）
- 仅 analysis 的用例加载 **100 个模块，零 streamlit / plotly / sqlalchemy / httpx**
- views 用例加载 484 个模块（httpx + sqlalchemy 属预期）
- `ui.renderers` 用例加载 1046 个模块（四者皆有，属预期）
- 身份/parity 用例断言 `views.regression.COVARIANCE_ESTIMATOR is analysis.research.COVARIANCE_ESTIMATOR` 成立
- 每例均断言 `macropulse.__file__` 位于工作树 `src`（规避 §0.3 的 stale editable 陷阱）

**结论**：SCC2 是**打包边，不是已证明的运行时循环**，不会导致导入崩溃。但 `QUALITY_GATES.md` 明文要求 "**No new cycle** or UI/DB import in pure code"。**新增 SCC 是对该门禁的字面偏离**，必须上报（见 §5 N6），不能因"冷导入通过"而视为合规。

**纯分析层边界：静态验证通过。** 全部 5 个 `analysis/*.py` 的禁用导入集为空，且对 `views` / `features` / `app` 的导入集为空；外部根仅 stdlib + `catalog` + `metrics` + analysis 内部。**无任何反向 views 导入。**

### 3.4 重复：语法克隆与语义重复分开统计

**AST 语法克隆（span ≥ 6，函数体 AST 完全相等）：3 组 / 7 处，在 AUDIT、BASE、R09 三点完全相同 —— 无新增克隆。**

| 组 | 位置 | span |
|---|---|---|
| 1 | `connectors/bis.py:292 __init__` · `connectors/ilostat.py:110 __init__` · `connectors/worldbank.py:101 __init__` | 7 |
| 2 | `lenses/digital.py:109 __post_init__` · `lenses/payment.py:68 __post_init__` | 7 |
| 3 | `metrics/standardize.py:71 __post_init__` · `metrics/transforms.py:66 __post_init__` | 9 |

这 7 处全部是 dataclass 的 `__init__` / `__post_init__` 样板。**本人不建议为降低克隆计数而删除 Pydantic 校验器或合并无关的业务校验。**

**语义重复（与克隆分开）——R09 已消除的：**

| 契约 | BASE | R09 |
|---|---|---|
| 研究计算 | 3 条路径各自 fit | **1 个** `analysis/research.py:1457 compute_pair_research`；`ui/renderers/research.py:347` 唯一 fit 点；`overview.py:313` 只消费 `result.computation` |
| 年度聚合策略 | views 与 kernel 各一份 | **1 个** `analysis/aggregation.py:182 annual_means`（命名策略 `partial_observed` / `complete_12`） |
| vintage 选择 | pairing + indexing 各一份 | **1 个** `analysis/vintage.py:229 resolve_latest` |
| provider 分派 | `ops/refresh` 两处 if 链 | **1 张** `connectors/adapters.py:96-101 PROVIDER_BINDINGS` |
| 发布时间确认 | replay 本地 `_parse_utc` | **1 个** `analysis/publication.py confirmed_publication`（`views/replay.py:61` 导入，:192 使用） |

**语义重复——R09 仍保留的（已披露残留）：**

- `views/assembly.py:82-92` 的 `newest_by_period` 仍用 ISO 字符串 `>` 取最大 vintage，**无 eligibility / 冲突策略**。这是**较弱的另一套契约**，不是同一契约的重复解析器；R04 已把它列为受保护遗留残留。
- `features/research_cases.py:56` 等仍导入 **10 个 views 模块**（BASE 为 12 个）。反向显示依赖**减少但未消除**。
- `views/pairing.py` 的 `_PAIR_CSV_HEADER` 21 字段**不含 indicator_id**（与 BASE 逐字相同，属刻意保留的遗留契约）。

### 3.5 死代码与依赖声明

**未使用候选**（单下划线函数、全语料零 `Name`/`Attribute` 引用、且零字符串字面量引用；扫描 `ast.walk` 全部 def 含类方法）：

三点（AUDIT / BASE / R09）**均只有 1 个候选**，与原始审计精确一致：

- `src/macropulse/briefing/facts.py:53 _period_is_iso`，span 6，带 `@field_validator("period")` + `@classmethod`。

**判定：不是死代码。** 它是 Pydantic 通过装饰器按名调用的校验器，静态引用计数天然为零。**本人不建议删除。** 这正是"未使用候选 ≠ 死代码"的教科书例证。

**已证明的死赋值（新发现，见 §5 N5）**：`app/dashboard.py:120 PROFILE_REGISTRY = build_default_profile_registry()` —— `git grep -n PROFILE_REGISTRY d6442a8 -- app src tests scripts` 全仓库**仅 1 次出现，即其自身赋值**。它在导入期真实执行了注册表构建，但结果无人消费。R06 §9 已披露为既有/超范围残留。

**声明依赖 vs 实际导入**：`pyproject.toml:9` 声明 9 项（fastapi、pydantic、httpx、uvicorn、sqlalchemy、alembic、psycopg[binary]、streamlit、plotly），`:12` dev = pytest、ruff。三点图景一致，与审计相符。

**真实的未声明第三方导入只有 2 处**（本人已纠正早期草稿中"4 个测试文件"的错误说法 —— 另 2 处 grep 命中是子串边界断言，不是导入）：

- `tests/test_regression.py:34 import numpy as np`
- `tests/test_briefing_lab.py:43 import pandas as pd`

二者在 `pyproject.toml` 的 dependencies **与** dev extras 中**均未声明**；`requirements.txt:45` 只有一个 `.`；而 `docs/Architecture.md:41` 把 "pandas/numpy/httpx" 列为基线技术。详见 §5 N4。

**未被证明的事项（明确声明）**：本分析**不证明**任何函数在运行时不可达；不证明 JS 侧无死代码；不证明动态注册表、字符串分派、Streamlit 回调、条件导入路径下的可达性；不证明 `ops/scheduler.py` 之外的部署环境没有对账作业。

### 3.6 高复杂度职责与"负担迁移"判断

**R09 metric 最高的函数（path:line · span · metric · depth）**

| path:line | 函数 | span | metric | depth |
|---|---|---|---|---|
| `src/macropulse/ui/renderers/overview.py:137` | `render_overview` | 753 | **99** | 6 |
| `src/macropulse/ui/renderers/comparison.py:139` | `render_comparison` | 706 | **90** | **8** |
| `src/macropulse/features/releases_timeline.py:454` | `build_timeline` | 241 | 81 | 3 |
| `src/macropulse/ui/renderers/provenance.py:115` | `render_provenance` | 649 | 80 | 5 |
| `src/macropulse/ui/renderers/country.py:79` | `render_country` | 474 | 67 | 5 |
| `src/macropulse/ui/renderers/research.py:99` | `render_research` | 515 | 65 | 5 |
| `src/macropulse/features/research_cases.py:705` | `build_vintage_result` | 192 | 57 | 4 |
| `src/macropulse/analysis/research.py:466` | `_build_pair_sample_core` | 257 | 51 | 4 |
| `src/macropulse/ui/renderers/overview.py:149` | `_render_research_case` | 314 | 51 | 5 |
| `src/macropulse/views/client.py:205` | `_get_all` | 191 | **44** | **6** |
| `src/macropulse/ui/renderers/briefing.py:69` | `render_briefing` | 314 | 33 | **7** |

**BASE 对照**：最大为 `features/releases_timeline.py:454 build_timeline` metric 81；其次 `app/dashboard.py:814 _render_research_case` 58、`features/research_cases.py:693 build_vintage_result` 57、`views/pairing.py:373 build_pair_sample` 45。

**depth > 5 的函数**：

- BASE：**仅 1 个** —— `metrics/transforms.py:152 pct_change_series`（depth 6，metric 9）
- R09：**5 个** —— `render_comparison` 8、`render_briefing` 7、`pct_change_series` 6、`render_overview` 6、`views/client.py:205 _get_all` 6

**真实的 metric 上升（同名同路径，非新文件）**：

| path:line | 函数 | BASE | R09 | 理由与直接测试 |
|---|---|---|---|---|
| `src/macropulse/views/client.py:205` | `_get_all` | 7 | **44** | A1 修复：分页协议全部拒绝分支集中于此。**有明确理由 + 直接测试** `tests/test_r02_pagination.py`（30 个 test 函数，含 :218 truncation、:240 drift、:282 cross-page duplicate、:313 overrun、:320 oversized、:330 early-empty、:385/:392/:399 revision 变化/消失/后现） |
| `src/macropulse/api/briefing.py:308` | `generate_briefing_endpoint` | 4 | **21** | S1/S2 修复：付费授权、配额、幂等、闭合错误面。**有理由 + 直接测试** `tests/test_r03_paid_boundary.py:948/:973/:998/:1022/:1074/:1090/:1124` |

其余 15 个 >15 的新增项全部是 **NEWFILE/NEWNAME**（新文件中的新函数），其中 6 个 renderer 函数是**从 dashboard 迁移出来的既有职责**：`_render_research_case` 由 `app/dashboard.py:814`（58）变为 `ui/renderers/overview.py:149`（51，**下降**）；`_render_country_profile` 由 `app/dashboard.py:1652`（30）变为 `ui/renderers/country.py:206`（30，**持平**）。

**本人独立判断**：

1. 入口收敛是**真实且巨大**的改善（4072→425 行、metric 450→22、depth 9→2），不是空壳转发 —— 六个 renderer 承载了真实职责，`ui/renderers/__init__.py` 350 行是有内容的共享层。
2. 但**系统总分支负担上升**：>15 函数 47→59、占比 7.1%→7.8%、最大函数 metric 81→99、depth>5 函数 1→5。`render_comparison` 的 depth 8 已**超过 BASE 全仓库任何函数的嵌套深度**（BASE 峰值 9 在 dashboard，R09 dashboard 降到 2，而 comparison 升到 8）。
3. 因此 A2 应判 **partial** 而非 verified：入口治理达标，复杂度治理未达标。`QUALITY_GATES.md` 要求"Review any new >15, depth >5 or increase with rationale and direct tests"——`_get_all` 与 `generate_briefing_endpoint` 满足；**六个 renderer 的新 >15 / depth>5 在 R06 证据中未见逐项的理由 + 直接测试对应表**（R06 只有 1 个证据文件 `page-contracts.md`，其 §2 给的是行数而非复杂度理由）。这是门禁文档要求的缺口。
4. **本人不建议**为压低 metric 而把 renderer 拆成空壳转发（`QUALITY_GATES.md` 明文禁止 "metric gaming by hollow forwarding"）。建议的是**真实职责拆分**（例如把 `render_comparison` 的 8 层嵌套按子面板抽出为有独立测试的函数）。

---

## 4. 15 项发现独立复审

每项均含全部 12 个必需字段。状态取值：**verified / partial / open / not applicable**。

---

### A1 · 分页截断与静默不完整

- **原始问题**：`views/client.py` 的 `_get_all` 在缺总数、总数漂移、重复身份、超量、超大页、提前空页等情形下静默返回不完整数据。
- **BASE 状态**：缺陷存在。`evidence/R02/pagination-matrix.md` 记录旧实现位于 `client.py:146-184`；本人实测 BASE `_get_all` metric 仅 **7**，与"几乎无拒绝分支"一致。
- **R09 当前状态**：`src/macropulse/views/client.py:205-395`（span 191，metric **44**，depth 6）。逐页校验：`:255-258` revision 有效性 + **每一页**都带 pin 头；`:277` 非 list 拒绝；`:281` 超大页拒绝；`:286-290` revision 不匹配 → `DatasetRevisionConflict`；`:310` 首页钉住 `X-Total-Count`；`:322` 漂移拒绝；`:328-344` 响应 revision 出现/消失/变化三态拒绝；`:346-353` 提前空页拒绝；`:363-378` 身份值校验；`:380` 重复身份拒绝；`:388` 超量拒绝。四条真实路由均传非空 identity_keys：`:480` iso3、`:488` indicator_id、`:527` observations 七元组、`:560` metrics 三元组。
- **独立验证方法**：读 BASE 与 R09 的 `_get_all` 全文并逐分支比对；实测 metric 7→44；核对四条路由的 identity_keys 非空；审读 `tests/test_r02_pagination.py` 全部 30 个 test 函数名与参数化；核对 `evidence/R05.1/corrections.md:8` 的披露。
- **预期与实际结果**：预期"所有不完整路径都显式拒绝、整批丢弃、不缓存异常"。实际**符合**。唯一例外是 `:294-301` 的 `offline_legacy`（`isinstance(self._transport, httpx.MockTransport) and revision is None and page_revision is None`），其注释明写 "No real service (even a legacy one) gets this exemption"；`:305` 与 `:360` 受其影响。
- **可复现证据及 path:line**：`src/macropulse/views/client.py:205,255-258,277,281,286-290,310,322,328-344,346-353,360,363-378,380,388,480,488,527,560`；测试节点 `tests/test_r02_pagination.py::test_r02_a1_truncation_100_announced_101_raises`(:218)、`::test_r02_changed_total_count_across_pages_drift_raises`(:240)、`::test_r02_duplicate_identity_across_pages_discards_accumulator`(:282)、`::test_r02_overrun_more_rows_than_announced_raises`(:313)、`::test_r02_oversized_page_larger_than_page_size_raises`(:320)、`::test_r02_early_empty_before_total_nonprogress_raises`(:330)、`::test_r02_revision_change_on_later_page_raises`(:385)、`::test_r051_strict_pin_on_empty_first_page`(:584)、`::test_r051_incomplete_identity`(:601)、`::test_r051_empty_dataset_requires_count`(:607)；已提交证据 `evidence/R02/pagination-matrix.md`（negatives-first、身份元组表、44 个 B 类测试、§8 全套 2886 passed / 319.09s）、`evidence/R05.1/corrections.md:8`。
- **状态**：**verified**。理由：全部真实路由的不完整路径均显式拒绝并有直接测试；`offline_legacy` 豁免**已被 R05.1 明确披露**，且**真实服务不可达**（需注入 `httpx.MockTransport`；环境变量 opt-in `legacy_allowed`（`client.py:117-121`）**不参与**该判定）。
- **剩余风险**：`offline_legacy` 是设计气味 —— 把"测试传输类型"当作业务豁免条件，使生产代码内含测试专用分支。若将来有人给真实 client 注入 MockTransport 做集成测试，会静默放宽契约。
- **优先级**：**P3**
- **建议责任方**：views/client 维护者（后续单元把豁免改为显式构造参数而非传输类型嗅探）
- **是否阻断当前发布范围**：**否**。当前范围为宏观-only、非部署、付费关闭；真实服务路径契约完整。

---

### A2 · 入口上帝模块与编排职责

- **原始问题**：`app/dashboard.py` 同时承担六个页面的全部编排、渲染与状态逻辑。
- **BASE 状态**：4072 行、文件 metric **450**、峰值嵌套 **9**（@2375）、fan-out **29**；直接 import `db.base`(:49) 与 `ops.db_sentinel`(:54)。
- **R09 当前状态**：`app/dashboard.py` **425 行**、metric **22**、峰值深度 **2**（@170）、fan-out **18**。`:49` catalog、`:59` features、`:64-76` 导入 `ui.navigation` / `ui.renderers` / 六个 `render_*` / `ui.state`、`:77-100` views、`:108` FEATURE_REGISTRY、`:114` CASE_REGISTRY、`:120` PROFILE_REGISTRY（死赋值）、`:139` API_URL、`:142-162` `_code_sha()` 惰性 git 读取（失败返回 None）、`:216` DATASET_REVISION、`:409-421` 开发者诊断 expander（仅 API_URL / DATA_VERSION / CACHE_TTL / DATASET_REVISION / health）。`:51-54` 注释明写 "the dashboard NEVER builds a UI database engine… the former direct make_engine()/build_sentinel() imports are removed"。唯一 guarded import 是 `:43` 的 `cloud_runtime`。
- **独立验证方法**：`splitlines` 实测三点行数；AST 实测文件 metric 与峰值深度；构图实测 entry→db / entry→ops 边由 1→0；逐个核对 R06 声称的 10 个 UI 模块行数；实测 R09 全部 >15 与 depth>5 函数并与 BASE 对照。
- **预期与实际结果**：预期"入口成为薄组合根、页面职责外移、UI 不再建引擎"。实际**入口部分完全符合**（−89.6% 行、−95.1% metric、depth 9→2、db/ops 边归零）。但**复杂度未消除而是迁移**：最大函数 metric 81→**99**，>15 函数 47→**59**，depth>5 函数 1→**5**，`render_comparison` depth **8**。
- **可复现证据及 path:line**：`app/dashboard.py:43,49,51-54,59,64-76,108,114,120,139,142-162,170,216,409-421`；`src/macropulse/ui/renderers/overview.py:137`(753/99/6)、`comparison.py:139`(706/90/8)、`provenance.py:115`(649/80/5)、`country.py:79`(474/67/5)、`research.py:99`(515/65/5)、`briefing.py:69`(314/33/7)；`src/macropulse/ui/state.py`(92 行)、`ui/navigation.py`(17 行)；已提交证据 `evidence/R06/page-contracts.md` §2（4289→425 与 10 个模块行数，本人逐项精确复现）、§5（late-binding 修复）、§9（PROFILE_REGISTRY 残留）、全套 3304 passed / 235.32s、浏览器 9/9 / 391.45s；测试 `tests/test_r06_page_contracts.py::test_r06_overview_revision_conflict_is_scoped_other_tabs_render`(:165)、`::test_r06_case_reset_restores_defaults_without_touching_lab_settings`(:229)。
- **状态**：**partial**。理由：入口治理与 UI/DB 隔离**已达标且有回归保护**；但 `QUALITY_GATES.md` 的复杂度门禁（new >15 / depth>5 需逐项理由 + 直接测试）在六个 renderer 上**未见对应文档**，且系统总复杂度上升。
- **剩余风险**：`render_comparison`（844 行 / depth 8）与 `render_overview`（893 行 / metric 99）成为新的维护热点；后续任何页面改动都在高嵌套函数内进行，回归风险集中。
- **优先级**：**P2**
- **建议责任方**：ui/renderers 维护者 + Main（补齐复杂度理由与直接测试对应表；对 comparison 做真实职责拆分）
- **是否阻断当前发布范围**：**否**。功能契约有测试覆盖，复杂度是维护性风险而非正确性风险。

---

### A3 · 研究计算重复与反向依赖

- **原始问题**：同一研究计算在 lab、case builder、case chart 三处各自 fit；`features.research_cases` 反向 import `views.pairing` / `views.regression`。
- **BASE 状态**：`features/research_cases.py:38` **同一行**同时 import `views.pairing` 与 `views.regression`；`views/pairing.py` 810 行（含 `build_pair_sample` :373，metric 45）；`views/regression.py` 承载内核。features→views 共 **28** 条边。
- **R09 当前状态**：**唯一** fit 入口 `src/macropulse/analysis/research.py:1457 compute_pair_research`；`ui/renderers/research.py:347` 是唯一调用点；`ui/renderers/overview.py:313 comp = result.computation` **只消费不重算**。`views/pairing.py` **810→200 行**（`pair_export_csv`:125、`pair_matrix_rows`:166、`exclusion_rows`:188，`_PAIR_CSV_HEADER` 21 字段逐字不变）；`views/regression.py` → **215 行**（`regression_export_csv`:136、`research_export_manifest`:171-215）。`features/result.py:70 computation: PairResearch | None = field(default=None, compare=False, repr=False)`，`:72-84 __post_init__` 对七个可变容器 deepcopy。features→views 降至 **26** 条，`→ views.pairing` / `→ views.regression` **两条边已删除**。
- **独立验证方法**：构图实测 BASE/R09 的 `features.research_cases` 目标集差异；grep 全仓库 `compute_pair_research` 调用点；读 `features/result.py` 全文确认 `compare=False, repr=False` 与 deepcopy；核对 `views/pairing.py` / `regression.py` 行数与 re-export 身份；审读 R05 parity 测试节点。
- **预期与实际结果**：预期"一次 fit、typed 契约、反向边消除、遗留 CSV 字节不变"。实际**符合**：fit 次数由 monkeypatch 钉为 1；`test_unified_reexport_object_identity`(:2454) 钉住对象身份；21 列 / 15 列 CSV 头精确断言。**但反向依赖未完全消除**：`features/research_cases.py:56` 等仍 import **10 个 views 模块**（BASE 12 个）。
- **可复现证据及 path:line**：`src/macropulse/analysis/research.py:1457`；`src/macropulse/ui/renderers/research.py:347`；`src/macropulse/ui/renderers/overview.py:313`；`src/macropulse/features/result.py:53,70,72-84`；`src/macropulse/views/pairing.py:125,166,188`；`src/macropulse/views/regression.py:60,136,171-215`；`src/macropulse/features/research_cases.py:56`；测试 `tests/test_r05_research_parity.py::test_unified_one_fit_per_phillips_case`(:2161)、`::test_unified_one_fit_per_rates_case`(:2177)、`::test_unified_gdp_and_vintage_cases_do_not_fit`(:2190)、`::test_unified_reexport_object_identity`(:2454)、`::test_unified_feature_result_defensive_copy`(:2525)、`::test_unified_feature_result_computation_semantics`(:2572)、`::test_legacy_pair_csv_header_exact_21_columns`(:845)、`::test_legacy_regression_csv_header_exact_15_columns`(:914)、`::test_boundary_views_no_function_level_analysis_imports`(:3646)、`::test_boundary_result_no_runtime_analysis_import`(:3618)；已提交证据 `evidence/R05/parity.md`（验收表含精确节点 ID 与行号、全套 3263 passed / 280.41s）。
- **状态**：**verified**（就 A3 本体：重复计算与 pairing/regression 反向边）。理由：唯一 fit 有 monkeypatch 计数钉住，typed 契约与防御性拷贝有直接测试，两条关键反向边在图中确证消失。
- **剩余风险**：`features → views` 的 10 条显示层反向边仍在（`research_cases` 仍需 views 的格式化/命名/标签）。这使 features 层无法脱离显示层独立复用；`features/result.py` docstring 自认容器类型债（list/dict 而非类型级不可变）留待 R05 handoff。
- **优先级**：**P3**
- **建议责任方**：features 层维护者（后续把格式化职责下推到 ui 或抽独立 formatting 模块）
- **是否阻断当前发布范围**：**否**。

---

### A4 · 缓存 / 快照一致性

- **原始问题**：跨页快照撕裂、缓存键缺 revision、全局 clear 误伤、UI 直接建引擎与直连哨兵。
- **BASE 状态**：`app/dashboard.py:49 → db.base`、`:54 → ops.db_sentinel`（本人构图实测）；缓存无 revision 维度；无服务端 `/diagnostics`。
- **R09 当前状态**：
  - `src/macropulse/views/fetch.py`（149 行）：`:73 CACHE_TTL = 60`、`:78 DATA_VERSION = "s03-v1"`、`:80 VINTAGE_MODES`；三个函数均 `@st.cache_data(ttl=CACHE_TTL, show_spinner=False)`（`fetch_countries`:83-92、`fetch_indicators`:95-104、`fetch_observations`:107-148）。revision 是**主批次键**，source/as_of 为 **KEY-ONLY**（:107-148），`:134-137` 未知 vintage_mode 抛 ValueError。`:36-38` 明写 "Scoped invalidation: each cached function exposes its OWN `.clear()` … there is NO global clear here"；`:49-59` 记录 R04 关闭 R02 的两项限制，`:57-59` "Real list responses must include totals and complete row identities, including in explicitly enabled unpinned legacy mode."
  - `src/macropulse/api/snapshot.py`（139 行）：`/diagnostics` :119-138，`build_sentinel(engine)` 白名单；`:31 → api.deps`、`:32 → ops.db_sentinel`。
  - `src/macropulse/ui/renderers/provenance.py:742` U16.2 哨兵段、`:747 with st.expander("Database sentinel")`、`:756` "No connection is opened on render - only on an explicit button press"、**`:758 if st.button("Load service diagnostic", key="load-service-diagnostic"):`**、`:760 diagnostic = _views_client.QueryServiceClient(API_URL).diagnostics()`。
  - `app/` 与 `src/macropulse/ui/` 中**无** `make_engine` / `create_engine`。
  - 服务端：`dataset_generation` 侧表 + 十张数据集表上的语句级触发器；namespace = `dbname.oid`；REPEATABLE READ 作为请求首条语句。
- **独立验证方法**：构图确认 entry→db / entry→ops 边归零、`api.snapshot→ops.db_sentinel` 新边在 :32；grep `app/` 与 `ui/` 的引擎构造；读 `fetch.py` 全文核对缓存键与 scoped clear；读 `provenance.py:740-763` 确认点击门控；审读 R04 测试节点（含真实 PG 用例）。
- **预期与实际结果**：预期"每页 pin、revision 入缓存键、无全局 clear、诊断服务端化且点击触发、UI 零引擎"。实际**全部符合**。
- **可复现证据及 path:line**：`src/macropulse/views/fetch.py:36-38,49-59,73,78,80,83-92,95-104,107-148,134-137`；`src/macropulse/api/snapshot.py:31,32,119-138`；`src/macropulse/ui/renderers/provenance.py:16-17,742,747,756,758,760`；`app/dashboard.py:51-54`；测试 `tests/test_r04_snapshot.py::test_r04_pin_header_on_every_page_including_first`(:351)、`::test_r04_same_count_swap_between_pages_pinned_409`(:375)、`::test_r04_409_mid_read_never_retried`(:446)、`::test_r04_revision_is_cache_key_dimension`(:958)、`::test_r04_as_of_is_key_only_dimension`(:991)、`::test_r04_no_cross_key_clear_observations`(:1022)、`::test_r04_failures_never_cached_with_revision`(:1050)、`::test_r04_rr_snapshot_count_rows_cannot_tear`(:1912)、`::test_r04_real_pg_mid_read_swap_pinned_409`(:2032)、`::test_r04_shipped_table_set_and_trigger_coverage`(:1352)、`::test_r04_statement_level_multi_row_insert_bumps_once`(:1452)、`::test_r04_rolled_back_write_does_not_bump`(:1474)、`::test_r04_restored_namespace_differs_at_equal_generation`(:1692)、`::test_r04_diagnostics_endpoint_matches_service_sentinel`(:1823)、`::test_r051_revision_mismatch_does_not_poison_cache`(:2136)；已提交证据 `evidence/R04/snapshot-races.md`（57/57 服务端探针、114/114 迁移矩阵、150 个 B 类测试、全套 3078 passed / 285.77s、浏览器 7/7；残留 C#8 物理恢复、C#9 SQLite、C#7/C#10 死锁重试归属 R08、assembly 遗留解析、**哨兵 harness 需要点击（R08 handoff）**）。
- **状态**：**verified**。
- **剩余风险**：(a) `views/assembly.py:82-92` 保留较弱的 max-vintage 标志（归 E4）；(b) **冒烟 harness 的哨兵会话在 R09 已不可达**（见 §5 N3）；(c) C#8 物理恢复仅由 namespace 变更覆盖，未做真实物理恢复演练；(d) C#9 SQLite 下 generation 恒为 0；(e) 死锁重试归属 R08，**R08 对 src/ 零改动，从未落地**。
- **优先级**：**P2**（因 (b) 与 (e)）
- **建议责任方**：api/snapshot + ops 维护者（死锁重试）；Main（harness 点击修复）
- **是否阻断当前发布范围**：**否**。哨兵会话默认 OFF，7/7 门禁不受影响；但必须记录该回归面已失效。

---

### A5 · provider 分派分散

- **原始问题**：新增 provider 需改 `ops/refresh` 两处 if 链。
- **BASE 状态**：`ops/refresh.py:48` 直连 `connectors.fred`（及 bis / ilostat / worldbank），ops→connectors **11** 条边；无 adapters 模块。
- **R09 当前状态**：`src/macropulse/connectors/adapters.py`（128 行）：`FetchTarget` Protocol :38、`ProviderBinding` NamedTuple :46、四个 adapter :53-70、四个 factory :73-90（BIS 惰性）、**`PROVIDER_BINDINGS` :96-101**、`binding_for` :104-109（未知 system 拒绝）、`register_binding` :112-118、`connector_for` :121、`fetch_via_binding` :126。`ops/refresh.py:168 return adapters.connector_for(system)`、`:176 return adapters.fetch_via_binding(connector, target)`；`:47` 改为 import `connectors` + `connectors.adapters`。ops→connectors 降至 **9** 条，四个 provider 直连边**已删除**。
- **独立验证方法**：构图实测四条直连边消失、adapters 新边出现；读 `adapters.py` 全文确认单一表与拒绝路径；读 `ops/refresh.py:160-180` 确认薄委托；审读 R07 全部 13 个 test 函数并在其自身提交上精确复现 22 例。
- **预期与实际结果**：预期"单一绑定表、未知拒绝、第五个 provider 只经 register 即可贯通两个既有 refresh 表面、四个原 provider 不变"。实际**符合**。
- **可复现证据及 path:line**：`src/macropulse/connectors/adapters.py:38,46,53-70,73-90,96-101,104-109,112-118,121,126`；`src/macropulse/ops/refresh.py:47,168,176`；测试 `tests/test_r07_provider_contract.py::test_binding_table_covers_exactly_four_systems`(:145)、`::test_fetch_via_binding_makes_exact_provider_call`(:158, ×4)、`::test_direct_adapter_matches_binding_dispatch`(:169, ×4)、`::test_adapter_preserves_payload_unchanged`(:183)、`::test_unknown_system_is_refused_everywhere`(:221)、`::test_fifth_fake_binding_flows_through_same_table`(:240)、`::test_register_binding_adds_and_overrides_one_entry`(:273)、`::test_connector_for_builds_the_real_connector`(:298, ×4)、`::test_refresh_delegates_thinly_to_adapters`(:315)、`::test_retryable_through_binding_retries_then_succeeds`(:341)、`::test_permanent_through_binding_fails_on_first_attempt`(:357)、`::test_refresh_retry_writes_no_duplicates_and_rerun_is_idempotent`(:378)、`::test_pinned_observation_provenance_traces_end_to_end`(:413)；已提交证据 `evidence/R07/provider-contracts.md`（精确 provider 调用表、**13 函数 / 22 collected —— 本人在 `4bc2386` 上精确复现**、全套 3326 passed / 258.31s、浏览器 5/5 / 251.52s、§8 风险：register_binding 是测试接缝而非审批路径、位置参数分派）。
- **状态**：**verified**。
- **剩余风险**：分派为**位置参数 only**，kwargs 型 provider 需显式扩展 adapter；`register_binding` 原地修改模块级 dict，生产从不调用但**无不可变性护栏**；新增**需持久化**的 source 仍需 catalog/schema 治理（这是正确的，但意味着接缝非端到端）。
- **优先级**：**P3**
- **建议责任方**：connectors 维护者
- **是否阻断当前发布范围**：**否**。

---

### A6 · 资产身份缺失（多资产不可存储）

- **原始问题**：观测唯一约束只覆盖宏观维度，无法区分同一 symbol 的两个上市实体。
- **BASE 状态**：`src/macropulse/db/models.py` 的 `uq_observation_identity` = ("indicator_id", "country_iso3", "period", "vintage", "source_id")，**无 venue / listing / instrument 维度**。
- **R09 当前状态**：**约束完全未变**。`src/macropulse/db/models.py:199-212` 仍是同样 5 列；全文件 grep `venue` / `listing` / `instrument` **零命中**。BASE→R09 的 models.py diff **纯增量**：新增 `BriefingPaidLedger` :385-446（UNIQUE(principal, idempotency_key) + 3 索引；`:423-425 briefing_run_id: Mapped[int|None] = mapped_column(BigInteger, ForeignKey(...), nullable=True)` **显式类型**）与 `DatasetGeneration` :449-480。R09 交付的是**测试专用**合成身份模型 `tests/r09_market_fixture.py`：`:1` "R09 synthetic session model. No real tickers, observations or exchange rules."；frozen `Listing(issuer, instrument, listing, venue, symbol, country="USA")` :22-29、`Fixing(venue, numerator, denominator)` :32-36、`Series` :39+；`def register():` :286 驱动**真实生产注册表**（`build_default_registry()` :287、`build_default_timeline_registry()` :288、`features.register(FeatureDescriptor(...))` :289-290、`timeline.register(...)` :306）。
- **独立验证方法**：读 R09 `models.py:190-215` 并 grep venue/listing/instrument；`git diff BASE R09 -- src/macropulse/db/models.py` 确认纯增量；读 `tests/r09_market_fixture.py` 确认身份链与注册路径；读 `docs/Architecture.md:71-84` 与 `evidence/R09/fixture-proof.md:19` 的自我声明。
- **预期与实际结果**：预期若 A6 关闭，则生产 schema 应能持久化第二上市实体。实际**不能**。R09 证明的是**接缝可容纳**第二资产类（注册表无需改生产代码），**不是**身份已落地。`docs/Architecture.md:84` 自认 "Production paths are unchanged… Only tests import the synthetic model… **A6 persistent market identity and E1 production intraday research remain open.**"；`evidence/R09/fixture-proof.md:19` "A6 and E1 remain open for production."
- **可复现证据及 path:line**：`src/macropulse/db/models.py:199-212,385-446,423-425,449-480`；`tests/r09_market_fixture.py:1,22-29,32-36,286-306`；`tests/test_r09_point_in_time.py::test_same_country_same_symbol_distinct_identities_and_real_registries`(:93)、`::test_fixing_direction_and_time`(:143)、`::test_no_mixed_sources_or_ambiguous_winner`(:178)、`::test_split_is_separate_and_both_gates_matter`(:193)；`docs/Architecture.md:73,75-78,80,82,84`；`evidence/R09/fixture-proof.md:19`；`docs/decisions.md:167`（"Keep listing and quote identity outside the macro key… No schema or production change."）；`TASKS.md:95`。
- **状态**：**open**（就生产而言）。理由：唯一约束未变，src/ 中无任何 instrument/issuer/listing/venue 概念；R09 交付物明确自认 open。
- **剩余风险**：任何"支持多资产 / 股票 / 市场数据"的对外表述都缺乏持久层支撑。生产采纳还需（`Architecture.md:84` 列举）：持牌来源溯源、权威交易所日历、point-in-time symbology 与行动历史、显式 cache/export 身份、独立存储评审。
- **优先级**：**P1**（对任何多资产/市场范围）；对当前宏观-only 范围为 P3 记录项
- **建议责任方**：Main（schema 所有权）+ db/models 维护者；需新的授权单元
- **是否阻断当前发布范围**：**否 —— 但有条件**。当前范围为宏观-only、非部署，A6 不阻断。**若发布说明中出现任何多资产/股票/市场身份能力表述，则立即成为阻断项。**

---

### E1 · 发布时间 / 交易时段对齐（盘中研究）

- **原始问题**：以检索时间代替发布时间；无交易时段对齐；回放按 UTC 日截断。
- **BASE 状态**：`views/replay.py` 本地 `_parse_utc`；按 UTC `.date()` 截断；无 `align_publication_to_session`；`features/releases_timeline.py` 已在 U16.7 引入四种日期与 `confirmed_publication` 纪律，但无时段对齐。
- **R09 当前状态**：
  - **新增** `src/macropulse/features/releases_timeline.py:1058-1201 align_publication_to_session`：`:1082` 拒绝 `unknown_precision`；`:1126-1142` 命名 `non_trading`；**`:1149-1156` 显式 `close_time` 优先**；`:1173-1188` `after_close` → 下一时段。
  - `TimelineEventKind` :1208、`TimelineEventKindRegistry` :1229、`register` :1241、`MACRO_RELEASE_KIND` :1309-1316、`MARKET_SESSION_KIND` :1318-1325（label **"Market session (test-only)"**，capabilities chronological_list / as_of_alignment / evidence_link，resolver `resolve_market_session`）。
  - **`build_default_timeline_registry()` :1328-1337 只注册 `MACRO_RELEASE_KIND`**；docstring 明写第二事件类经 `registry.register(...)` 注册，"no edit to this function, the catalog, the scope, the navigation core or the schema"。
  - `views/replay.py:61` 改为导入共享 `confirmed_publication`，`:192 release, _ = confirmed_publication(o)`；BASE→R09 的 replay diff **仅删除本地 `_parse_utc`**。
  - **`:220` 仍是 `(o, dt) for o, dt in confirmed if cutoff is None or _utc(dt).date() <= cutoff` —— UTC 日截断未变**；`:267`、`:541` 同样 `.date()`。
- **独立验证方法**：读 `releases_timeline.py:1058-1201` 全段确认四道门与 close_time 优先级；读 `:1305-1345` 确认默认注册表只含 macro_release；`git diff BASE R09 -- src/macropulse/views/replay.py` 确认仅删 `_parse_utc`；读 `:220,267,541` 确认日截断；审读 R09 全部 12 个 test 函数 / 20 例。
- **预期与实际结果**：预期"显式 close 优先、三独立门、检索不能确立发布、盘后打印不入同一收盘"。实际**在纯函数与测试层面符合**：`test_local_publication_boundary`(:52) 以 15:59 / 16:00 / 16:01（-04:00）→ 19:59 / 20:00 / 20:01 UTC 钉住闭区间；`test_fail_closed`(:84) 7 例覆盖 retrieval-proxy / published_at None / known_at None / naive / known_at LATE / effective_at LATE / published_at LATE；`test_knowledge_is_not_retrieval`(:88) 区分 retrieved_at 与 known_at；`test_post_close_print_never_joins_same_close`(:187)；`test_calendar_dst_early_close_holiday_and_next_session`(:59) 覆盖 DST / 提前收盘 / 假日 / 下一时段。**但生产盘中研究未实现**：默认注册表只有 macro_release，replay 仍按 UTC 日截断。
- **可复现证据及 path:line**：`src/macropulse/features/releases_timeline.py:1058-1201,1082,1126-1142,1149-1156,1173-1188,1208,1229,1241,1309-1316,1318-1325,1328-1337`；`src/macropulse/views/replay.py:61,167,192,220,267,541`；`tests/test_r09_point_in_time.py:29-30,49-56,59,72-85,88,143,157,178,187,193,211,221`；`tests/r09_market_fixture.py:286-306`；`docs/Architecture.md:82,84`；`evidence/R09/fixture-proof.md`（7 行契约表）、`:19`；`evidence/R09/checks.md:4`（3370 / 293.03s）。
- **状态**：**partial**（纯策略已实现并被测试；**生产盘中 open**）。
- **剩余风险**：`views/replay.py:220` 的 UTC 日截断意味着任何盘中 cutoff 语义在生产路径上仍不成立。真实数据上全部 8126 行 `release_time == retrieval_time`（检索代理）且 `release_calendar` 为空 —— **生产数据中不存在任何"已确认发布"**，三独立门只在合成 fixture 上被行使。该事实的已提交出处：`evidence/U12/design-notes.md:85-86`（"Dev DB: 12 indicators / 10 economies / 8126 rows, all evidence real; release_time==retrieval_time on ALL rows"；"0 confirmed releases, release_calendar 0 rows"）、`evidence/U12/evidence-index.md:135-136`（"U10 no-confirmed-release … release_calendar has 0 rows"）、`evidence/U09/real-vintage-coverage.txt:1-2`（8126 行 / 8126 组 / 零多 vintage 组）。
- **优先级**：**P1**（对任何盘中/交易决策范围）；对当前宏观-only 范围 P2
- **建议责任方**：features/releases_timeline + views/replay 维护者；需权威日历与持牌来源
- **是否阻断当前发布范围**：**否 —— 但有条件**。R10 契约明文 "R09-only proof cannot authorize live trading or intraday trading decisions."。**任何盘中/实盘表述即为阻断项。**

---

### E2 · 年度聚合策略不透明

- **原始问题**：年度均值策略隐式、贡献者数与缺失月份不可见、可用性用检索时间替代。
- **BASE 状态**：策略在 views 内隐式；无命名 policy；无 contributor 计数披露。
- **R09 当前状态**：`src/macropulse/analysis/aggregation.py`（352 行）：POLICY 常量 :52-53、`ANNUAL_POLICIES` :54、`EXPECTED_MONTHS = 12` :55、frozen `AnnualMean` :58-86、`_verified_availability` :92-109、`resolve_monthly` :115、`annual_means` :182（metric 28）、`aggregate_annual_rows` :296。命名策略 **`partial_observed` / `complete_12`**；max/all-known 走 **`latest_verified_availability`**（全部确认才取 MAX，否则 None + 原因，**绝不以检索替代**，首月从不代表全年）。`views/annual_comparison.py:50` 委托 kernel。
- **独立验证方法**：读 `aggregation.py` 全文确认命名策略与可用性语义；构图确认 `views.annual_comparison:50 → analysis + analysis.aggregation`；审读 R05 的 legacy 精确字典断言与 kernel↔views parity 节点。
- **预期与实际结果**：预期"命名策略、贡献者计数、缺失月份、unknown 原因、kernel 与 views 结果一致"。实际**符合**，且有**逐字精确字典**断言（不是近似比较）。
- **可复现证据及 path:line**：`src/macropulse/analysis/aggregation.py:52-55,58-86,92-109,115,182,296`；`src/macropulse/views/annual_comparison.py:50`；测试 `tests/test_r05_research_parity.py::test_legacy_aggregate_partial_observed_exact_dict`(:493)、`::test_legacy_aggregate_zero_observed_exact_dict`(:539)、`::test_legacy_aggregate_evidence_real_iff_all_observed_real`(:610)、`::test_legacy_aggregate_does_not_mutate_input`(:632)、`::test_legacy_aggregate_precision_no_rounding`(:639)、`::test_legacy_complete_year_null_month_excludes`(:680)、`::test_legacy_complete_year_newer_null_supersedes_observed`(:691)、`::test_legacy_complete_year_only_complete_years_emitted`(:765)、`::test_legacy_aggregation_n_partial_disclosed`(:1353)、`::test_unified_aggregate_annual_mean_delegates_kernel`(:2680)、`::test_unified_kernel_views_complete_year_parity`(:2704)、`::test_unified_rates_case_complete_12_reconciliation`(:2238)、`::test_unified_rates_lab_partial_vs_case_differ`(:2315)、`::test_unified_purity_analysis_aggregation`(:2676)；已提交证据 `evidence/R05/parity.md`。
- **状态**：**verified**。
- **剩余风险**：rates 的 coverage 警告路径仍调用 `views.annual_comparison`（显示层），属刻意保留的显示职责，非策略重复。
- **优先级**：**P3**
- **建议责任方**：analysis/aggregation 维护者
- **是否阻断当前发布范围**：**否**。

---

### E3 · 样本身份与可复现 manifest

- **原始问题**：研究结果无法确定性复现；导出 CSV 与代码/快照版本无绑定。
- **BASE 状态**：无 `sample_identity`、无 manifest、无 `research_run_id`；CSV 与 code/snapshot 无哈希绑定。
- **R09 当前状态**：`src/macropulse/analysis/research.py`：`ALGORITHM_VERSION = "r05-research-v1"` :93、`canonical_json` :1536、`_sample_parameters` :1553、`_ordered_rows` :1574、`sample_identity` :1582（sha256）、`research_manifest` :1594-1680、`manifest_json` :1683。`views/regression.py:171-215 research_export_manifest` 输出**分离的** `code_sha` / `snapshot` / 两个 CSV 哈希。`ui/renderers/research.py:595-612` manifest download_button。`views/pairing.py` 的 `_PAIR_CSV_HEADER` **21 字段逐字不变，仍无 indicator_id**（关联经 manifest 而非 CSV 列）。
- **独立验证方法**：读 `research.py:1536-1685` 确认 canonical JSON / 身份配方 / 哈希分离；读 `regression.py:171-215`；核对 21 列 / 15 列头精确断言与 golden bytes；审读 manifest 重建与篡改节点。
- **预期与实际结果**：预期"shuffle 不变、篡改可检、CSV 可由 manifest 重建、code/snapshot/CSV 哈希分离、遗留 CSV 字节不变"。实际**符合**。
- **可复现证据及 path:line**：`src/macropulse/analysis/research.py:93,1536,1553,1574,1582,1594-1680,1683`；`src/macropulse/views/regression.py:171-215`；`src/macropulse/views/pairing.py`（`_PAIR_CSV_HEADER`）；`src/macropulse/ui/renderers/research.py:595-612`；测试 `tests/test_r05_research_parity.py::test_manifest_sample_identity_deterministic_tamper_evident`(:3325)、`::test_manifest_canonical_json_sorted_compact_utf8`(:3281)、`::test_manifest_canonical_json_rejects_non_finite`(:3291)、`::test_manifest_reconstruct_pairs_csv`(:3458)、`::test_manifest_reconstruct_regression_csv`(:3469)、`::test_manifest_recomputed_identity_equals_sample_id`(:3484)、`::test_manifest_tampered_row_changes_identity`(:3493)、`::test_manifest_csv_sha_separate_from_code_sha`(:3562)、`::test_manifest_shuffled_input_same_identity`(:3577)、`::test_manifest_identity_recipe_parameters_minus_policy`(:3425)、`::test_legacy_pair_export_csv_golden_bytes`(:850)、`::test_unified_shuffled_rows_identical_sample_and_identity`(:2512)；已提交证据 `evidence/R05/parity.md`。
- **状态**：**verified**。
- **剩余风险**：完整重建仍需**上游数据留存**（manifest 记录身份与哈希，不复制原始上游响应）；pairs CSV 仍无 indicator_id，跨表关联只能经 manifest；容器类型债（list/dict）未做类型级不可变。
- **优先级**：**P3**
- **建议责任方**：analysis/research 维护者
- **是否阻断当前发布范围**：**否**。

---

### E4 · vintage 选择器重复且不确定

- **原始问题**：pairing 与 indexing 各自实现 latest 选择；顺序敏感；冲突词表开放。
- **BASE 状态**：`views/pairing.py:373 build_pair_sample`（metric 45）内含选择逻辑；indexing 另有一份；`views/assembly.py` 第三份。
- **R09 当前状态**：**唯一** `src/macropulse/analysis/vintage.py:229 resolve_latest`（metric 23）；`_sort_key` :127（全序，保证 shuffle 不变）、`_resolve_partition` :164（metric 20）、闭合词表 :66-69（`ambiguous_source` / `conflicting_values` / `mixed_units` / `malformed_row`）、`VintageConflictError` :75、`rows = sorted(observations, key=_sort_key)` :279；按 `indicator_id` 分区同序列。`views/pairing.py:32` 与 `views/indexing.py:44` 委托。`views/replay.py:61` 委托 `analysis.publication`。
  **残留**：`src/macropulse/views/assembly.py:82-92 newest_by_period` 仍用 ISO 字符串 `>` 取 max-vintage，**无 eligibility / 冲突策略**；`assembly.py` 中**无** `_resolve_latest`。
- **独立验证方法**：读 `vintage.py` 全文确认全序键与闭合词表；构图确认 pairing:32 / indexing:44 → analysis 的新边；grep `assembly.py` 确认无共享选择器；审读 R04 的 selector 参数化矩阵（含 shuffle 不变、 eligibility 先于 max-vintage、as_of 边界）。
- **预期与实际结果**：预期"单一选择器、shuffle 不变、闭合词表、eligibility 先于 max-vintage、as_of 日末闭区间、pairing/indexing 委托"。实际**符合**。**assembly 保留较弱策略**，属已披露残留（`evidence/R04/snapshot-races.md` 列为受保护遗留；`docs/decisions.md:124`）。
- **可复现证据及 path:line**：`src/macropulse/analysis/vintage.py:66-69,75,127,164,229,279`；`src/macropulse/views/pairing.py:32`；`src/macropulse/views/indexing.py:44`；`src/macropulse/views/assembly.py:82-92`；测试 `tests/test_r04_snapshot.py::test_r04_exact_duplicates_collapse`(:686)、`::test_r04_conflicting_equal_vintage_values_raise`(:694)、`::test_r04_ambiguous_source_raises`(:702)、`::test_r04_multi_source_value_conflict_closed_vocabulary`(:714)、`::test_r04_mixed_units_raise_before_max_vintage`(:726)、`::test_r04_malformed_rows_named`(:737)、`::test_r04_availability_filter_precedes_max_vintage`(:766)、`::test_r04_as_of_end_of_day_utc_boundary`(:792)、`::test_r04_unknown_release_never_retrieval_substituted`(:803)、`::test_r04_explicit_source_filter_precedes_max_vintage`(:828)、`::test_r04_shuffle_invariant_malformed`(:887)、`::test_r04_pairing_indexing_delegate_to_shared_selector`(:894)、`::test_r04_groups_resolve_independently`(:869)；`tests/test_r05_research_parity.py::test_legacy_resolve_latest_delegates_shared_selector`(:1982)、`::test_unified_resolve_latest_delegation_message`(:2482)、`::test_legacy_vintage_conflicting_tie_rejected_both_orders`(:1265)；已提交证据 `evidence/R04/snapshot-races.md`、`docs/decisions.md:124`。
- **状态**：**partial**。理由：crosswalk 范围内的 pairing/indexing 已统一到唯一选择器并有强测试；但 `assembly.py` 仍运行**另一套较弱的 latest 契约**，使"全仓库唯一 vintage 语义"不成立。
- **剩余风险**：assembly 路径可能在冲突/歧义 vintage 上静默选出与 pairing/indexing 不同的胜者，且不会抛 `VintageConflictError`。该差异已被披露为受保护遗留，但**没有任何测试钉住两条路径的结果一致性**。
- **优先级**：**P3**
- **建议责任方**：views/assembly 维护者（后续单元统一或显式钉住差异）
- **是否阻断当前发布范围**：**否**。

---

### T1 · 测试数据库隔离与破坏性夹具

- **原始问题**：测试可能连到受保护数据库；env 派生的破坏性夹具；每测试 create/drop 造成 churn 与泄漏。
- **BASE 状态**：无 fail-closed 守卫；无 run-scoped 所有权登记；无 live 身份校验。
- **R09 当前状态**：
  - `tests/refactor_db_guard.py`（582 行）：`PROTECTED_DB_NAMES` :53-63、`load_provisioning` :138-209、`parse_target_url` :212-250、`_run_name_re` :253-254、**`create_database` :431-457**（顺序：`_check_name` 最先 → 自动 verify → 已存在则拒绝 → 身份再校验 → `CREATE OWNER test_role` → `_register`，失败时补偿性 `_guarded_drop(require_ownership=False)`）、**`_guarded_drop` :459-497**（先查其他 backend；`drain_timeout > 0` 时在 deadline 内循环 **`conn.rollback()`** 刷新 `pg_stat_activity` 快照 + `sleep(0.1)` 重查；仍有他人则 `raise OwnershipError("other backends are connected; refusing teardown")`；随后 AUTOCOMMIT 连接 → `_require_identity` 再校验 → `DROP DATABASE`（**无 IF EXISTS / FORCE / terminate**）→ `require_ownership` 时 `reconcile_absent`）、`isolated_session` :564-582（`join_transaction_mode="create_savepoint"`，总是 `outer.rollback()`）。
  - `tests/conftest.py:1-205`：`DEDICATED_DB_MODULES` :60-62、`_guard_env_absent` :65、`_guarded_engine` :86-95（create_database → cleanup.callback(drop) → target_engine → `Base.metadata.create_all`）、`_worker_db` :111-129（`worker_{pid}`）、`session` :145-164、`session.__wrapped__ = _direct_call_session` :174、`real_session` :177-186、`seeded` :189。
  - 无 `IF EXISTS` / `WITH FORCE` / `pg_terminate_backend`。
- **独立验证方法**：**本人独立编写离线探针**（私有草稿 `t1_guard_probe.py`，全部虚构非机密值，不建连接）：21 个 URL 用例 + 7 个畸形记录用例，并检查拒绝文本**不泄漏** host/role/password/port。另读 `refactor_db_guard.py:431-497` 与 `conftest.py:60-189` 全文核对顺序与语义；审读 R01 全部 66 个 test 函数名与 R08 全部 12 个。
- **预期与实际结果**：预期"离线 fail-closed、受保护名拒绝、跨 run 名拒绝、host/port/role/driver/query 全校验、拒绝文本安全、create 前 verify、drop 前再校验身份、有他人连接则拒绝拆除"。实际**符合**。探针 **27 pass / 1 "FAIL"**，而该 "FAIL" 是**本人预期写错**，不是缺陷：本人期望 `maintenance_db = "macropulse"` 被 `load_provisioning` 拒绝，但 `load_provisioning` 只校验 `maintenance_db` 是安全标识符；`PROTECTED_DB_NAMES` 由 `_check_name` 在 **create/drop 目标**上强制，而 admin 连接合法地指向 `postgres` 维护库。**此项记录为"探针预期已纠正"，不作为发现。**
- **可复现证据及 path:line**：`tests/refactor_db_guard.py:53-63,138-209,212-250,253-254,431-457,459-497,564-582`；`tests/conftest.py:60-62,65,86-95,111-129,145-164,174,177-186,189`；测试 `tests/test_r01_database_safety.py::test_a_parse_target_url_rejects_offline`(:839)、`::test_a_load_provisioning_malformed`(:917)、`::test_a_from_env_partial_env_raises`(:1151)、`::test_a_from_env_no_cloud_fallback`(:1132)、`::test_a_guard_import_purity`(:1304)、`::test_b_admin_identity_mismatch`(:1332)、`::test_b_create_requires_passed_verify`(:1422)、`::test_b_mutation_refused_after_failed_verify`(:1463)、`::test_c_drop_unregistered_name`(:1501)、`::test_c_drop_name_owned_by_other_run`(:1510)、`::test_c_drop_protected_name`(:1528)、`::test_c_drop_with_other_backend`(:1585)、`::test_c_drop_revalidates_admin_identity`(:1606)、`::test_c_registration_failure_removes_db_and_propagates`(:1665)、`::test_d_verify_all_true_and_secret_free`(:1795)、`::test_d_loss_rebuild_rehearsal`(:1814)、`::test_f_conftest_env_absent_skips_without_connecting`(:2171)、`::test_f_conftest_invalid_target_raises_never_skips`(:2185)、`::test_f_conftest_partial_env_raises_never_skips`(:2422)、`::test_failed_drop_keeps_ownership`(:2556)、`::test_reconcile_post_drop_interruption`(:2575)、**`::test_drop_refreshes_activity_snapshot_during_drain`(:2592)**；`tests/test_r08_isolation.py::test_c_savepoint_commit_rollback_recovery`(:124)、`::test_f_dedicated_module_classification`(:178)、`::test_h_worker_connections_bounded`(:208)、`::test_i_inner_failure_leaks_nothing`(:217)、`::test_guarded_cleanup_on_engine_failure`(:263)；已提交证据 `evidence/R01/guard-matrix.md`（DDL 清单、守卫语义、B 类 83+17+17+9+5+6、全套 2842 passed / 267.16s、§5a teardown race、§6 Agent C 判定 + 6 项（3 FIXED / 3 RESIDUAL）、§7 alfred 残留）、`evidence/R08.1/checks.md:10`（**披露 2 个 R04 teardown 错误留下自有临时库；已关闭连接在原事务计 1 / rollback 后计 0；改为在新的读事务中重查**）、`:14`（3350 passed / 2 warnings / 215.74s）、`evidence/R08/timings.md:146`（creates/drops **255→139，−45.5%**）、`:153-156`。
- **状态**：**verified**。
- **剩余风险**：(a) `tests/test_u14_alfred_history.py:763` 仍在 CLI argv 夹具中硬编码遗留 `macropulse_test` URL（**惰性**：import 被 monkeypatch，不建连接），R01 §7 已披露，从未 remediate；(b) Agent C 的 #3/#5/#6 残留（其一此后已修）；(c) `conftest.py:86-95` 用 `Base.metadata.create_all` 而非迁移建表 —— 这直接导致 §5 N2 的类型分歧在测试库中不可见。
- **优先级**：**P3**
- **建议责任方**：tests 基础设施维护者
- **是否阻断当前发布范围**：**否**。

---

### T2 · 子串式导入边界检查

- **原始问题**：以 `"import streamlit" not in source` 之类子串断言检查边界，脆弱且可被绕过。
- **BASE 状态**：本人实测 **59 行**含导入字面量的子串断言，分布于多个测试文件。
- **R09 当前状态**：本人实测 **48 行**（**−11**），残留于约 **19 个文件**。被替换的是 `test_pairing_views` / `test_regression_views` / `test_revision_views` 中**恰好 6 个 helper 函数**。新的中央检查器 `tests/test_import_boundaries.py`（117 行）：`_roots_from_source` :29-50（AST 解析导入根）、`_COMPONENT_ROOTS` :58、**`_BOUNDARIES` :63-68（4 条：charts 禁 streamlit；summary / labels / regression 禁 streamlit + plotly）**、`@pytest.mark.parametrize(("module_name","forbidden"), _BOUNDARIES, ids=["charts","summary","labels","regression"])` :71-75、`test_view_module_import_boundaries` :76、自检 :86 / :99 / :108、正对照 :113。**真实中央用例数 = 4 + 3 + 1 = 8**（本人读源码核定；静态计数器给 5 属方法限制）。
- **独立验证方法**：本人编写子串断言扫描器（私有草稿 `t2nodes.py`）在 BASE 与 R09 两点逐行统计；读 `test_import_boundaries.py` 全文核定真实用例数与自检/正对照；核对 `docs/decisions.md:159` 的"6 个重复子串函数已移除"与 `evidence/R08/timings.md` §3 的 7 行等价矩阵。
- **预期与实际结果**：预期"子串断言被 AST 检查取代"。实际**部分达成**：6 个 helper / 11 行被 8 个**严格更强**的中央 AST 用例取代（AST 能捕获子串漏掉的 `importlib`、别名、函数级导入等形式，且有自检与正对照防止检查器自身失效）；但**48 行子串断言仍留在约 19 个文件中**。
- **可复现证据及 path:line**：`tests/test_import_boundaries.py:29-50,58,63-68,71-75,76,86,99,108,113`；残留示例 `tests/test_revisions.py:977`、`tests/test_replay.py:1430-1431`（本人确认这两处是**子串边界断言**，不是 pandas/numpy 导入）；`docs/decisions.md:159`（"6 duplicated substring functions removed … equivalence matrix timings.md §3, 7 rows"）；`evidence/R08/timings.md` §3。
- **状态**：**partial**。理由：中央 AST 检查器已建立并自测，但迁移只覆盖 6 个 helper，未覆盖全部 59 行。
- **剩余风险**：残留 48 行子串断言可被等价改写绕过（例如 `importlib.import_module("streamlit")`、`from streamlit import x` 的变体、字符串拼接），给出虚假的边界安全感。
- **优先级**：**P3**
- **建议责任方**：tests 维护者（把剩余 19 个文件迁到中央 AST 检查器）
- **是否阻断当前发布范围**：**否**。

---

### T3 · 浏览器冒烟静态等待

- **原始问题**：冒烟脚本大量 `waitForTimeout` 静态睡眠，脆弱且拖慢门禁。
- **BASE 状态**：本人实测 `scripts/smoke_browser.js` **111 个 `waitForTimeout` 站点**。（原始审计在 a15316c 报 104，本人亦精确复现该点为 104。）
- **R09 当前状态**：**仍是 111 个站点**。`git diff BASE R09 -- scripts/` **为空** —— scripts 逐字节不变。`MACROPULSE_SMOKE_SENTINEL` 文档 :183-188、`const SENTINEL = ... === "1"` :414、`MACROPULSE_SMOKE_ONLY` 过滤 :417-420、`runSentinelSession` :7256+。
- **独立验证方法**：在 BASE 与 R09 两个 blob 上分别 grep 计数 `waitForTimeout`；`git diff BASE R09 -- scripts/` 确认空；读 `evidence/R08/timings.md` §4 / §4c / §4d 的尝试—测量—拒绝记录；读 `evidence/R09/checks.md:7` 的实跑失败记录。
- **预期与实际结果**：预期"静态等待被条件等待取代"。实际**未发生**。R08 曾**尝试**替换，**实测总墙钟 ≈293s → ≈672s（+129%）**，根因为 `stStatusWidget` 约 30s  linger（§4c :511-540），遂**拒绝该方案并逐字恢复 harness**（§4 :226-240），做了九处修复，最终门禁 7/7、墙钟 303.30s（§4d :542-573）。**这是一个正确的工程决策**（以测量否决劣化方案），但**发现本身未关闭**。
- **可复现证据及 path:line**：`scripts/smoke_browser.js`（111 个 `waitForTimeout`；:183-188、:414、:417-420、:7256+）；`evidence/R08/timings.md` §4 :226-240、§4c :511-540、§4d :542-573；`docs/decisions.md:160`（"T3 attempted→rejected, 111 sleeps restored, stStatusWidget ≈30s linger, nine repairs"）；**`evidence/R09/checks.md:7`（U10 在 line 4384 "cutoff date_input persists in latest mode" 实跑 FAILURE，改 1.5s 等待后修复，随后在新克隆上 3 个会话转绿，"Retain U10 timing risk."）**；`evidence/R05/parity.md` §7（u07 浏览器 flake，`smoke_browser.js:3319/:3530/:7469`）。
- **状态**：**open**。理由：111 个静态等待原样保留，scripts 零改动；且 R09 自身证据记录了一次真实的时序 FAILURE 并明示保留该风险。
- **剩余风险**：门禁存在**已记录的、可复现的时序脆弱性**（U10 line 4384；u07 三处）。冷启动配置重叠与 U12/U04.1 重叠从未处理。任何 CI 机器负载变化都可能把 7/7 变成 flake。**这是当前发布置信度的主要不确定性来源之一。**
- **优先级**：**P2**
- **建议责任方**：Main + scripts 维护者（需要能处理 `stStatusWidget` linger 的条件等待策略，而非简单替换）
- **是否阻断当前发布范围**：**否**，但**必须在发布说明中保留 "U10 timing risk" 与 u07 flake 的显式风险条目**，不得表述为"浏览器门禁稳定"。

---

### S1 · 付费边界（授权 / 配额 / 幂等 / 超时）

- **原始问题**：付费生成缺授权、配额、幂等与超时上界；可能重复扣费或无限等待。
- **BASE 状态**：无 `briefing/guard.py`；无 ledger；`LLM_TIMEOUT_MAX = 600`（> client `BRIEFING_TIMEOUT = 300`）；无 principal / idempotency。
- **R09 当前状态**：
  - `src/macropulse/briefing/guard.py`（647 行）：`STALE_RESERVATION_SECONDS = 900` :66、`PaidPolicy` **deny-by-default** :167-223、`Ledger.reserve` :332、**advisory locks :368-370**（全局 UTC-day 锁 → principal 锁，固定顺序）、TTL sweep :378、**`session.commit()` 在网络出口之前 :462**、`finalize` :528、`release` :582、**`hold_for_reconcile` :610**。
  - `src/macropulse/db/models.py:385-446 BriefingPaidLedger`：UNIQUE(principal, idempotency_key) + 3 索引。
  - `src/macropulse/briefing/llm.py`：`LLM_TIMEOUT_SECONDS = 240.0` :72、**`LLM_TIMEOUT_MAX = 250.0` :81（BASE 为 600）**、`_bound_paid_payload` :366（metric 19）、`httpx.Timeout(connect=10, read=self._timeout, write=10, pool=5)` :426-428。
  - `src/macropulse/views/client.py:38 BRIEFING_TIMEOUT = 300.0`；`generate_briefing` :564-588 带 `X-Idempotency-Key`、**retries=0**。
  - 名义预算 275s < client 300s。
- **独立验证方法**：读 `guard.py` 的 reserve/finalize/release/hold 全路径与锁顺序；读 `llm.py:60-90,360-460`；核对 `models.py:385-446` 约束；审读 R03 全部 38 个 test 函数；grep `ops/` 与 `scripts/` 的 `pending_reconcile` 引用；读 `ops/scheduler.py` 全部函数；grep tests/ 的 multiprocessing。
- **预期与实际结果**：预期"deny-by-default、跨进程原子预留、配额、幂等键 + digest、超时上界低于 client、未知超时不自动重发"。实际**机制层面符合**：`pg_advisory_xact_lock` + UNIQUE 是**服务端跨进程**保证；预留在出口前 commit；`finalize` 在 FOR UPDATE 下一次性；未知读超时 → `pending_reconcile`（`test_read_timeout_holds_for_reconcile_no_release_no_resend` :821）；闭合状态词表。**三项未达成**：
  1. **无总时限 watchdog**。`llm.py:423-425` 注释明写 "httpx resets the read timeout per chunk, so a slow-drip server can stretch total wall time — **a total-deadline watchdog is deferred R08 debt**"。R08 对 src/ 零改动，**从未落地**。
  2. **无对账 worker**。只有 `hold_for_reconcile`（:610）与 reserve 时的 TTL sweep（:378）。`ops/scheduler.py` 只有 `next_run_at` :36 与 `run_forever` :46，**无 ledger 对账作业**；`ops/` 与 `scripts/` 中 `pending_reconcile` **零引用**。`docs/decisions.md:117` 记 "full reconciliation worker DEFERRED R08"，**从未落地**。
  3. **并发测试是线程而非进程**。`tests/test_r03_paid_boundary.py:47 from concurrent.futures import ThreadPoolExecutor`、`_race` :440-489（`:449 threading.Barrier(5, timeout=30)`、`:489 ThreadPoolExecutor(max_workers=5)`）。tests/ 中**零 multiprocessing**。
- **可复现证据及 path:line**：`src/macropulse/briefing/guard.py:66,167-223,332,368-370,378,462,528,582,610`；`src/macropulse/briefing/llm.py:72,81,366,423-425,426-428,438-458`；`src/macropulse/db/models.py:385-446`；`src/macropulse/views/client.py:38,564-588`；`src/macropulse/ops/scheduler.py:36,46`；测试 `tests/test_r03_paid_boundary.py::test_paid_policy_from_env_deny_by_default`(:497)、`::test_unknown_model_policy_rejected_zero_egress`(:608)、`::test_disabled_policy_rejected_no_reservation`(:622)、`::test_distinct_keys_at_global_daily_cap_no_overspend`(:631)、`::test_per_principal_cap_bites_before_global_cap`(:650)、`::test_global_cap_bites_across_principals`(:663)、`::test_concurrent_slots_full_raises_concurrency_error`(:680)、`::test_digest_mismatch_same_key_raises_conflict`(:703)、`::test_same_key_same_digest_reserved_raises_pending`(:714)、`::test_idempotent_replay_completed_returns_stored_no_second_egress`(:724)、`::test_finalize_once_second_call_is_noop`(:770)、`::test_release_marks_released_zero_cost`(:811)、`::test_read_timeout_holds_for_reconcile_no_release_no_resend`(:821)、`::test_reserved_and_pending_rows_survive_restart`(:849)、`::test_concurrent_same_key_at_quota_exactly_one_reservation_and_egress`(:883)、`::test_concurrent_same_key_generous_caps_one_row_pending`(:910)、`::test_llm_timeout_budget_bounded_below_client`(:1276)、`::test_client_idempotency_key_header_and_no_retry`(:1356)、`::test_paid_counts_final_payload_and_caps_completion`(:1401)、`::test_unbounded_request_stops_before_transport`(:1427)、`::test_changed_evidence_conflicts_without_second_send`(:1455)、`::test_one_simulated_authorized_send_zero_real_sends`(:1227)；已提交证据 `evidence/R03/`（7 个文件）、`docs/decisions.md:113`（**公开记载 "exercised with ThreadPoolExecutor+Barrier races"**）、`:116`（超时残留 DEFERRED R08）、`:117`（C#1 crash-orphaned reserved slots → TTL sweep **PARTIAL**，full reconciliation worker DEFERRED R08；C#3 对账归 R08；C#6 存在 `llm_source_factory` 时**总是**离线绕过，TEST-ONLY 接缝）。
- **状态**：**partial**。理由：核心机制（deny-by-default、原子预留、配额、幂等、超时上界、闭合状态）已实现并有直接测试；但**两项被明确 defer 到 R08 的债务从未被任何单元承接**（R08 对 src/ 零改动），且并发保证只在 5 线程 / 5 backend 上被行使，无多 Python 进程测试。
- **剩余风险**：
  - **slow-drip 服务端可把总墙钟拖过名义预算**（httpx 按 chunk 重置 read timeout），client 300s 先超时 → 服务端可能仍在付费生成 → 落入 `pending_reconcile`。
  - **`pending_reconcile` 无自动出路**：只有 reserve 时的 900s TTL sweep，没有独立对账作业。崩溃遗留的 reserved/pending 槽位可能长期占用配额，需人工介入。
  - 5 线程竞态**确实**行使了服务端跨进程机制（真实 PG advisory lock + UNIQUE，5 个独立 backend），因此**不是虚假声明**（`decisions.md:113` 公开记载了机制）；但**缺少多 Python 进程测试**是覆盖限制。
  - `llm_source_factory` 存在即离线绕过（C#6）是 TEST-ONLY 接缝，但若在生产配置中误设该工厂，付费边界会被静默绕过。
- **优先级**：**P1**（资金相邻，且 defer 债务无人承接）
- **建议责任方**：briefing/guard + ops 维护者；Main 需显式指派承接单元
- **是否阻断当前发布范围**：**否 —— 但有强条件**。当前范围**付费关闭**（deny-by-default + `test_paid_policy_from_env_deny_by_default`）。**一旦在生产启用付费生成，本项立即成为阻断项**，必须先补齐总时限 watchdog 与对账 worker。

---

### S2 · 错误面与日志机密泄漏

- **原始问题**：错误响应回显 URL / 响应体；日志泄漏密钥；provider 回显的标记未清洗。
- **BASE 状态**：无闭合错误面；无递归日志清洗；无虚构标记注入测试。
- **R09 当前状态**：
  - `src/macropulse/briefing/llm.py:438-458`：闭合短语 + `_correlation_token()`；错误面为 `{error_code, correlation_id}`，**不回显 URL / body**。
  - `src/macropulse/ops/logging_setup.py`：`_SECRET_PATTERNS` :46、`_PAID_SECRET_MARKERS` :54、`_configured_secrets` :57、`_sanitize_value` :77（递归、按值）、`_json_record` :94-102。
  - `src/macropulse/views/client.py:126-201 _request`：错误文本含 `base_url` + `response.text[:200]`（**有界**），`trust_env=not _is_loopback(...)`。
  - API 侧 `api/briefing.py:308 generate_briefing_endpoint`（metric 4→21）输出 allowlisted 409/402/429。
- **独立验证方法**：读 `llm.py:430-460` 与 `logging_setup.py:40-105` 全文；审读 R03 的标记注入 / 回显 / 日志节点；核对 `client.py` 错误文本的有界性；确认本人探针的拒绝文本不泄漏目标细节（§T1）。
- **预期与实际结果**：预期"闭合错误面 + correlation ID、无 URL/body 回显、递归日志清洗、虚构标记在 API/UI/日志/持久化四处零出现"。实际**符合**：`test_api_marker_echo_sanitized_response_and_ui_fields`(:1124)、`test_marker_echo_ledger_result_warning_clean`(:1149)、`test_provider_echo_markers_sanitized_at_source`(:1204)、`test_secretstr_preserved_key_never_in_exception_log_response`(:1250)、`test_ops_log_redacts_secret_values`(:1303)、`test_ops_log_truncates_overlong_values`(:1343) 覆盖全部四个面。
- **可复现证据及 path:line**：`src/macropulse/briefing/llm.py:438-458`；`src/macropulse/ops/logging_setup.py:46,54,57,77,94-102`；`src/macropulse/views/client.py:126-201`；`src/macropulse/api/briefing.py:308`；测试节点见上（`tests/test_r03_paid_boundary.py:1124,1149,1204,1250,1303,1343`）；另 `tests/test_r03_paid_boundary.py:99-102` 标记定义、`:121-124 _assert_clean`；已提交证据 `evidence/R03/`（checks / contract / summary / test-results / browser-summary / smoke-report.json / run log）。
- **状态**：**verified**。
- **剩余风险**：`client.py` 的错误文本仍包含 `base_url` 与响应体前 200 字符。base_url 在 loopback 判定下受 `trust_env` 保护，但**若 base_url 本身含 userinfo，则会被带入错误文本**。本人未在 R09 配置中观测到此类 URL（且红线禁止本人输出任何连接串），故此项表述为**条件性风险**，非已观测缺陷。
- **优先级**：**P3**
- **建议责任方**：views/client + ops/logging_setup 维护者
- **是否阻断当前发布范围**：**否**。

---

## 5. 次要观察与本人独立新发现

以下 8 项**不在**原始 15 项发现之内，由本人独立测量发现。每项标注是否已被既有文档披露。

### N1 · 打包版本未 bump —— 云端 stale-wheel 纪律违规 【本人新发现】

- **事实（全部可由 Git 对象客观验证）**：
  - `pyproject.toml`、`requirements.txt`、`package.json` 在 BASE→R09 **逐字节相同**（`git diff` 空）。
  - `pyproject.toml:7 version = "0.1.6"`；`src/macropulse/__init__.py:1 __version__ = "0.1.6"` —— **两点相同**。
  - R09 新增 **15 个新安装模块**（`ui/` 10 个 + `analysis/` 5 个），BASE 时不存在（§2.5 清单）。
  - `app/dashboard.py:64-76` **无保护地**在顶层导入这些新模块（`ui.navigation`、`ui.renderers`、六个 `render_*`、`ui.state`）。全文件**唯一**的 guarded import 是 `:43` 的 `cloud_runtime`（`try/except ImportError: pass`）。
  - `requirements.txt:1-44` 是**六段版本 bump / cache-bust 注释**（0.1.0→…→0.1.6），每段都明写：新增安装模块而不 bump "**would not reach the cached wheel**" / "**would crash the Overview at import**"。`:45` 只有一个 `.`。
  - `evidence/U16.4-fix01/diagnosis.md:16-23` 记录了根因：**云端按版本号缓存已构建的 wheel**，包内容变更而不 bump 版本号**不会**进入缓存的 wheel；`:25-31` 记录了 bump + wheel-proof 的纠正。
  - `pyproject.toml:14-15 [tool.setuptools.packages.find] where = ["src"]` —— **全新构建 wheel 没有问题**，新模块会被打包。
  - `evidence/R01`–`R09` 中**没有任何**打包 / wheel / 版本 bump 的声明或证明。
- **本人判断**：这是**对本仓库自己确立的发布纪律的客观违规**，且该纪律已被**两次线上事故**证明（requirements.txt 六段注释 + U16.4-fix01 诊断）。风险路径是：云端复用 0.1.6 的缓存 wheel → 其中不含 `ui/` 与 `analysis/` → `app/dashboard.py:64` 抛 `ModuleNotFoundError` → Overview 在导入期崩溃。
- **限制**：本人**被禁止网络访问**，无法观测云端缓存实际状态。因此这是一个**条件性风险**（"若云端复用缓存 wheel 则崩溃"），**不是已观测到的线上故障**。但"版本未 bump 而新增 15 个被无保护导入的安装模块"这一**纪律违规本身是已证明的**。
- **优先级**：**P1**（对云端发布路径）
- **建议责任方**：Main（发布/打包所有权）
- **是否阻断当前发布范围**：**对当前"非部署"检查点：否**（`docs/decisions.md:103` 记录非部署证明，云端应用绑定在 `innovationlab-upgrade`）。**对任何云端部署：是 —— 必须先 bump 版本并做 wheel-proof。**

### N2 · 模型 / 迁移列类型分歧 【本人新发现，既有文档已披露为债】

- `src/macropulse/db/models.py:294-296`：`BriefingClaim.briefing_run_id: Mapped[int] = mapped_column(ForeignKey("briefing_runs.id"), nullable=False)` —— **无显式列类型**，SQLAlchemy 推断为 **Integer**。
- `alembic/versions/bcc78be651f0_initial_schema.py:49`：`sa.Column('briefing_run_id', sa.BigInteger(), nullable=False)`（FK 在 :53）—— 迁移发布的是 **BigInteger**。
- 对照：R03 新增的 `BriefingPaidLedger.briefing_run_id`（`models.py:423-425`）**显式**写了 `BigInteger` —— 说明作者知道该问题，但只在新表上修正，旧表未动。
- **后果**：`tests/conftest.py:86-95` 用 `Base.metadata.create_all` 建测试库，因此**测试库与迁移库对同一张表发布不同列类型**。`tests/test_db_models.py` 中**零** BigInteger / 列类型断言（grep 空）；R03 的 88 项矩阵只校验列**名**一致性。
- **披露状态**：`docs/decisions.md:114` 明写 "Pre-existing debt recorded for the R05 handoff (untouched by R03): briefing_claims.briefing_run_id is inferred Integer in the model while the initial migration published BigInteger." —— **已披露，但从未修复**，R05 也未承接。
- **优先级**：**P2**
- **建议责任方**：db/models 维护者（Main 拥有 `alembic/versions/` 与 `db/models.py`）
- **是否阻断当前发布范围**：**否**（当前数据量下 Integer 未溢出），但**必须补一条列类型 parity 测试**，否则该分歧永远不会被任何门禁发现。

### N3 · 哨兵冒烟会话在 R09 已静默不可达 【本人新发现，R04 已留 handoff】

- `src/macropulse/ui/renderers/provenance.py:758` 把服务诊断改为**点击门控**：`if st.button("Load service diagnostic", key="load-service-diagnostic"):`，`:760` 才调用 `diagnostics()`。
- `scripts/smoke_browser.js` 的 `runSentinelSession`（:7256+）展开 expander 后**立即**取 `exp.locator('[data-testid="stJson"]').first()` + `waitFor({state:"attached"})` + `waitForTimeout(1200)`，并拒绝 `/Database sentinel unavailable/i`。
- **该 harness 从不点击 "Load service diagnostic"**（grep 全文件零命中），且 `scripts/` BASE→R09 **逐字节不变**。
- **后果**：若启用 `MACROPULSE_SMOKE_SENTINEL=1`，该会话在 R09 **必然失败**（stJson 永不出现）。默认 OFF，故 7/7 门禁不受影响 —— 但**哨兵这一整块回归面已静默失效**。
- **披露状态**：`evidence/R04/snapshot-races.md` 残留项与 `docs/decisions.md:128` 均记 "sentinel harness click R08 handoff" —— **已留 handoff，R08 未承接**（R08 对 src/ 与 scripts/ 均零改动）。
- **优先级**：**P2**
- **建议责任方**：Main + scripts 维护者
- **是否阻断当前发布范围**：**否**（默认 OFF），但**不得声称哨兵有浏览器回归覆盖**。

### N4 · 未声明的测试依赖 numpy / pandas 【本人新发现】

- `tests/test_regression.py:34 import numpy as np`、`tests/test_briefing_lab.py:43 import pandas as pd` —— **模块顶层**导入。
- `pyproject.toml:9` 的 9 项 dependencies 与 `:12` 的 dev extras（pytest、ruff）**均不含**二者；`requirements.txt:45` 只有 `.`。
- `docs/Architecture.md:41` 却把 "pandas/numpy/httpx" 列为基线技术。
- **后果**：从 `requirements.txt` 全新安装的环境**无法 collect 这 2 个测试模块**（ImportError）。因此 R09 "3370 passed，无 skip" 的全套声明**依赖一个环境外既有的 numpy/pandas**，而非由声明的依赖闭包保证。
- **纠正本人早期草稿**：本人一度写"4 个测试文件导入 pandas/numpy"，**错误**。另 2 处 grep 命中（`tests/test_revisions.py:977`、`tests/test_replay.py:1430-1431`）是**子串边界断言**，不是导入。真实顶层导入**恰好 2 处**。
- **优先级**：**P2**
- **建议责任方**：Main（pyproject 所有权）+ tests 维护者
- **是否阻断当前发布范围**：**否**（不影响运行时），但**影响"可从声明依赖复现全套"的可信度**，应在 dev extras 中补齐。

### N5 · 入口死赋值 PROFILE_REGISTRY 【本人新发现，R06 已披露】

- `app/dashboard.py:120 PROFILE_REGISTRY = build_default_profile_registry()`。
- `git grep -n PROFILE_REGISTRY d6442a8 -- app src tests scripts` → **全仓库仅 1 次出现，即其自身赋值**。
- 它在导入期真实执行了注册表构建（有副作用与开销），但结果无人消费。
- **披露状态**：`evidence/R06/page-contracts.md` §9 已列为既有 / 超范围残留。
- **优先级**：**P3**
- **建议责任方**：app/dashboard 维护者
- **是否阻断当前发布范围**：**否**。

### N6 · 新增 SCC 违反 "No new cycle" 门禁 【本人新发现】

- 见 §3.3。`analysis` ⇄ `analysis.research`（`analysis/__init__.py:30` / `analysis/research.py:74`）是 R09 **新增**的 SCC，BASE 与 AUDIT 均只有 1 个 SCC。
- `QUALITY_GATES.md` 明文："Track import edges and SCCs. **No new cycle** or UI/DB import in pure code."
- 本人 13/13 冷导入证明它**不是运行时崩溃**，与既有 views 环同属打包边类。但**门禁是字面禁止新增环**，不因"可导入"而豁免。
- **修复路径（本人分析）**：注意 `import macropulse.analysis.aggregation as X` **仍会**执行父包 `__init__`，因此单纯改写 research 的导入形式**不能**消环。可行的两条：(a) 把 `analysis/__init__.py:30` 对 research 的 re-export 改为模块级 `__getattr__` 惰性转发；(b) 从 `__init__` 移除 research 的 re-export，让消费者直接 `import macropulse.analysis.research`。两者都不改变任何公开行为，且本人 13 例冷导入探针可直接用作回归。
- **优先级**：**P1**（门禁字面偏离，必须修复或显式豁免）
- **建议责任方**：analysis 层维护者 + Main（门禁豁免裁量）
- **是否阻断当前发布范围**：**否**（不构成功能缺陷），但**在把 R09 称为"门禁全绿"之前必须处置**：要么消环，要么在发布说明中记录一条显式豁免及其理由。本人**不建议**默认视为合规。

### N7 · 遗留测试 URL 夹具未清理 【既有文档已披露】

- `tests/test_u14_alfred_history.py:763` 仍在 CLI argv 夹具中硬编码遗留的 `macropulse_test` 数据库 URL。**惰性**：该测试的 import 被 monkeypatch，不建连接，不触库。（依红线，本人不在本报告中引用该 URL 文本。）
- **披露状态**：`evidence/R01/guard-matrix.md` §7 已披露；从未 remediate。
- **风险**：它是 T1 守卫的一个"已知例外"。若将来该测试的 monkeypatch 失效，就会指向受保护库名。守卫的 `PROTECTED_DB_NAMES` 会在 create/drop 目标上拒绝它，但**测试夹具本身仍是不该有的字符串**。
- **优先级**：**P3**
- **建议责任方**：tests 维护者
- **是否阻断当前发布范围**：**否**。

### N8 · 授权与流程溯源观察 【事实记录，非裁断】

- `docs/decisions.md:163`：**"R08 is the authorization terminus — STOP … NO R09/R10; await Codex independent re-verification."**
- `TASKS.md:91`：R08 是 "the FINAL authorized unit"；`:93`：R08.1 条目下写 "R09 remains outside this authorization"；`:95`：R09 把 A6/E1 defer。
- `SESSION_STATE.md:71`："R09 … Stop at the R09 checkpoint for independent review. **R10 requires new authorization.**"
- **事实**：R09 提交（`d6442a8`）确实存在并已成为 HEAD；R10 正在执行。
- **本人立场**：这是一条**文档轨迹观察**，不是本人对授权合法性的裁断 —— 授权属于 Main 与用户，不属于审计代理。本人只记录：受审代码库自身的决策文档把 R08 标为授权终点，而 R09/R10 在其后发生。**Main 应在 readiness 文档中显式说明 R09/R10 的授权来源**，以闭合这条轨迹。
- **优先级**：**P3**（流程/溯源）
- **建议责任方**：Main
- **是否阻断当前发布范围**：**否**（不构成功能缺陷），但属于发布记录完整性问题。

### 其他次要观察（不构成独立发现）

- `app/dashboard.py:142-162 _code_sha()` 惰性读取 git，失败返回 `None`。在云端 wheel 部署（无 `.git`）下必然返回 None，manifest 的 `code_sha` 维度会退化为 null。这是**设计上的优雅降级**，但意味着**云端产出的 manifest 不具备代码版本绑定**。建议后续以打包期注入的常量替代。
- `src/macropulse/db/base.py:13` 导入 `create_engine`，`:17-19` 的 `DEFAULT_DATABASE_URL` 内含凭据（**本人依红线不引用**），`:22-30 database_url()` 取 NEON_DATABASE_URL 或 DATABASE_URL 或默认值。默认值内嵌凭据本身是一个安全气味，但属既有设计，不在本次 15 项范围内。
- `tests/test_api_service.py:157` 在 `test_health_degraded_when_database_unreachable` 内构造一个**故意不可达**的 loopback URL 引擎（含内联虚构凭据，**本人不引用**），随后 `engine.dispose()`。这是**测试内**的引擎构造，不违反"页面不得建引擎"（该约束针对 `app/` 与 `ui/`）。`tests/test_u16_2_db_sentinel.py:16,36,178` 只用 `tmp_path` 下的 sqlite。
- `src/macropulse/features/result.py` docstring 自认容器类型债留待 R05 handoff；R05 未承接。与 N2 同属"披露但无人承接"模式。

---

## 6. 独立评分（含算术与逐项依据）

### 6.1 评分标尺与口径

依 `AUDIT_CROSSWALK.md:131` 的标尺：

| 分值 | 含义 |
|---|---|
| **0** | 缺失 |
| **50** | 仅靠调用方自律（caller-discipline only） |
| **75** | 主路径已约束（main path constrained） |
| **100** | 在**所有入口**强制，且有**完整回归保护** |

中间值允许，用于表达介于锚点之间的状态。

**权重（等权，依 crosswalk）**：

- **可维护性** = 4 项等权：模块边界、可读性/复杂度、复用、测试可维护性
- **可扩展性** = 4 项等权：provider 适配、资产身份、研究引擎复用、UI 扩展
- **总体（架构）** = 5 项等权：可维护性、可扩展性、研究诚信、运营保护、验证广度

**原始审计在 a15316c 的给分**：架构 70 / 可维护性 65 / 可扩展性 63。本人反推其子项为：可维护性 (55+50+80+75)/4 = 65；可扩展性 (65+40+80+67)/4 = 63；总体 (65+63+72+75+75)/5 = 70。**算术自洽，口径确认。**

**本人评分原则**：
1. BASE 的子项**沿用审计值**，**除非本人有实测证据表明 U16.7 改变了该子项的事实**。唯一改动是可读性/复杂度（50→45），依据是实测恶化。
2. R09 的每个子项都给出**升/降的具体事实依据**与**未达 100 的具体缺口**。
3. **不 inflate**。85+ 是**目标，不是门禁**（`QUALITY_GATES.md`）。
4. **几个点的差异不具统计意义**。本评分用于**排序与定位缺口**，不用于精确比较。本人明确声明：下表任意两项之间 ≤5 分的差异**不应被解读为实质优劣**。

### 6.2 可维护性子项

| 子项 | BASE | R09 | 依据（升/降的具体事实） | 未达 100 的缺口 |
|---|---|---|---|---|
| **模块边界** | **55** | **80** | 新增纯 `analysis/` 层（5 模块，静态实测零 streamlit/plotly/sqlalchemy/httpx、零 views/features/app 导入）；新增 `ui/` 层（9 模块）；入口 4072→425 行、metric 450→22、depth 9→2；entry→db 与 entry→ops 边 **1→0**（实测）；单一 provider 表、单一 vintage 选择器、单一年度内核、单一研究引擎；诊断服务端化且点击门控（`provenance.py:758`） | (a) **新增 SCC** `analysis ⇄ analysis.research`（N6）；(b) `features/research_cases.py:56` 等仍 import **10 个 views 模块**；(c) 既有 views SCC 未消除；(d) 分支负担迁移进 renderer（comparison depth 8） |
| **可读性/复杂度** | **45** | **55** | **BASE 由 50 下调至 45**：实测最大函数 metric 由审计点 58 升至 **81**、>15 函数 43→**47**、dashboard metric 405→**450**、新增 1390 行 `releases_timeline`（含 metric 81/42/28 三个函数）—— 每个轴都恶化。**R09 升至 55**：入口 metric 450→22、depth 9→2、4072→425 行，是真实且巨大的可读性收益 | 最大函数 metric **81→99**；>15 函数 **47→59**；占比 **7.1%→7.8%**；production **+13.3%**；depth>5 函数 **1→5**（comparison 8 / briefing 7 / overview 6 / pct_change 6 / _get_all 6）。**负担被迁移而非消除**；六个 renderer 的新 >15/depth>5 **未见逐项理由 + 直接测试对应表** |
| **复用** | **80** | **90** | 唯一 `compute_pair_research`（fit 次数由 monkeypatch 钉为 1）；pairing **810→200**、regression→215 且 re-export 对象身份钉住；唯一 `resolve_latest`（pairing:32 / indexing:44 委托）；唯一年度内核（`annual_comparison:50` 委托）；唯一 `PROVIDER_BINDINGS`；共享 `confirmed_publication`（replay:61） | `views/assembly.py:82-92` 保留另一套较弱 latest 策略（E4 残留）；`features/research_cases` 仍依赖 10 个 views 格式化模块；rates coverage 警告路径仍走 views；**3 组 / 7 处 AST 克隆三点不变** |
| **测试可维护性** | **75** | **85** | fail-closed 守卫 + live 身份校验 + run-scoped 所有权登记，无 IF EXISTS/FORCE/terminate；per-worker 库复用 + savepoint（creates/drops **255→139，−45.5%**；子集墙钟 −57.9%）；`DEDICATED_DB_MODULES` 有证据支撑；中央 AST 边界检查器**含自检与正对照**（严格强于子串）；tests **47745→61001 行（+27.8%）**、87→99 文件 | **48 行子串断言残留于约 19 个文件**（T2 partial）；**111 个浏览器静态睡眠原样保留**（T3 open）；`test_u14_alfred_history.py:763` 遗留 URL；**哨兵 harness 会话不可达**（N3）；**numpy/pandas 未声明**（N4）；**零列类型 parity 测试**（N2） |

**可维护性算术**

```
BASE = (55 + 45 + 80 + 75) / 4 = 255 / 4 = 63.75
R09  = (80 + 55 + 90 + 85) / 4 = 310 / 4 = 77.50
Δ    = +13.75
```

### 6.3 可扩展性子项

| 子项 | BASE | R09 | 依据 | 未达 100 的缺口 |
|---|---|---|---|---|
| **provider 适配** | **65** | **90** | 单一 `PROVIDER_BINDINGS`（`adapters.py:96-101`）；`binding_for` 以相同消息拒绝未知；`register_binding` 第五源接缝经测试贯通**两个**既有 refresh 表面且四个原 provider 不变；结构化 `FetchTarget` Protocol 使 adapter 不 import ops；BIS 惰性 factory 保留；payload/retry/provenance 端到端追踪；ops→connectors 四个直连边实测删除 | 分派**位置参数 only**（kwargs provider 需显式扩展）；`register_binding` 原地改模块级 dict，**无不可变护栏**；新增**需持久化**的 source 仍需 catalog/schema 治理（正确，但接缝非端到端） |
| **资产身份** | **40** | **50** | R09 交付**测试专用**合成 issuer→instrument→listing+venue→series 模型（`tests/r09_market_fixture.py:22-36`），经**真实生产注册表**注册（`:286-306`，零生产代码改动），并有独立 publication/knowledge/effectiveness 三门、split/FX 方向、fail-closed 歧义拒绝。这**真实证明接缝可容纳第二资产类** | **`uq_observation_identity`（`models.py:199-212`）完全未变** —— 仍是 5 个宏观列，无 venue/listing/instrument；`src/` 中**零** instrument/issuer/listing/venue 概念。**50 = 仅调用方自律，未强制**。A6 生产仍 open（`Architecture.md:84`、`fixture-proof.md:19` 自认） |
| **研究引擎复用** | **80** | **90** | frozen `ResearchRequest`/`PairResearch`；唯一 `compute_pair_research` 入口；`FeatureResult.computation`（`compare=False, repr=False`）+ 七容器防御性 deepcopy；确定性 `sample_identity`（sha256 canonical JSON、shuffle 不变、篡改可检）+ `research_run_id` + manifest 分离 code/snapshot/双 CSV 哈希；遗留 21 列 / 15 列 CSV **字节不变**；185 个 parity 测试 | 容器仍是 list/dict，**类型级不可变未强制**；完整重建需上游留存；pairs CSV **仍无 indicator_id**（关联只经 manifest）；indexing/replay/revisions/vintage_archive 的引擎下沉被 defer |
| **UI 扩展** | **67** | **85** | 入口成为纯组合根（425 行、六路分派）；`TAB_LABELS` 在 `ui/navigation.py`；六个 renderer 显式 keyword-only 依赖；`ui/state.py` 纯显示模式回调 + **唯一**共享 briefing 有效性判定（§9.4 跨版本混用已复现→修复→钉住）；FeatureDescriptor/FeatureResult/KNOWN_CAPABILITIES/fallback 全保留；**四个**注册表（feature/case/profile/timeline）各由"只经 register 的第二条目"证明；无反向入口 import、无 app/pages 自动发现、无 god-context | renderer 体量偏大（overview 893 行 / `render_overview` span 753 metric 99；comparison 844 行 / span 706 metric 90 **depth 8**）；**`PROFILE_REGISTRY`（`dashboard.py:120`）是死赋值**（全仓库 1 次出现）；新增 TAB **仍需改入口分派**（无 tab 注册表）；冒烟 harness 无法触达新的点击门控诊断（N3） |

**可扩展性算术**

```
BASE = (65 + 40 + 80 + 67) / 4 = 252 / 4 = 63.00
R09  = (90 + 50 + 90 + 85) / 4 = 315 / 4 = 78.75
Δ    = +15.75
```

### 6.4 总体五组件

| 组件 | BASE | R09 | 依据 | 未达 100 的缺口 |
|---|---|---|---|---|
| **可维护性** | 63.75 | **77.50** | 见 §6.2 | 见 §6.2 |
| **可扩展性** | 63.00 | **78.75** | 见 §6.3 | 见 §6.3 |
| **研究诚信** | **72** | **85** | 命名年度策略（`partial_observed`/`complete_12`）+ 贡献者计数 + 缺失月份；`latest_verified_availability` = 全部确认才取 MAX，否则 None + 原因，**绝不以检索替代**，首月从不代表全年；共享 `confirmed_publication` 贯通 publication/aggregation/replay；唯一 shuffle 不变 `resolve_latest` + 闭合冲突词表 + eligibility 先于 max-vintage；as_of 日末闭区间；确定性 manifest 身份；R09 三独立门 + 无 carry / 无 backfill | **`views/replay.py:220` 仍按 UTC 日截断**（无盘中）；真实数据全部 8126 行 `release_time == retrieval_time`（检索代理）且 `release_calendar` 为空 —— **生产中不存在任何"已确认发布"**，三独立门只在合成 fixture 上被行使（出处 `evidence/U12/design-notes.md:85-86`、`evidence/U12/evidence-index.md:135-136`、`evidence/U09/real-vintage-coverage.txt:1-2`）；`assembly.py` 保留较弱 latest 策略；A6 身份未变 |
| **运营保护** | **75** | **85** | deny-by-default `PaidPolicy`；服务端 principal；持久跨进程 ledger（`pg_advisory_xact_lock` 全局 UTC-day → principal，固定顺序）+ UNIQUE(principal, idempotency_key)；**预留在网络出口前 commit**（`guard.py:462`）；FOR UPDATE 下 finalize 一次性；闭合状态词表；未知超时 → `pending_reconcile`（**不自动重发**）；900s TTL sweep；超时上界 **600→250**（名义 275 < client 300）；闭合错误面 `{error_code, correlation_id}` 无 URL/body 回显；递归按值日志清洗含配置密钥；虚构标记注入测试断言 API/UI/ledger warning 四处零出现；revision pinning + 409 整批丢弃；scoped 缓存失效；点击门控服务端诊断；fail-closed 测试库守卫 | **无总时限 watchdog**（`llm.py:423-425` 明确 defer R08，**从未落地**）；**无 `pending_reconcile` 对账 worker**（`ops/scheduler.py` 只有 `next_run_at`/`run_forever`；defer R08，**从未落地**）；竞态测试是 **5 线程**而非多进程；`BriefingClaim.briefing_run_id` 模型/迁移类型分歧（N2）；物理恢复仅由 namespace 变更覆盖（C#8）；SQLite generation 恒 0（C#9）；死锁重试归属 R08 未落地 |
| **验证广度** | **75** | **85** | tests **61001 行 / 99 文件（+27.8%）**；R09 全套 **3370 passed / 0 skips**（本人以 R08.1 3350 → R09 3370 的 **+20** 与 `test_r09_point_in_time.py` 的静态 20 例**精确吻合**独立佐证）；negatives-first（旧/新 client 在同一 MockTransport 上对照）；**本人 13/13 fresh-interpreter 冷导入、两环两序全通过**；114 项迁移矩阵；88 项 ledger 矩阵；受守卫的一次性集群 + 全套后 anchor-only 泄漏扫描；浏览器冒烟零付费零捕获 | **T3 浏览器脆弱性未变**（111 睡眠），且 `evidence/R09/checks.md:7` 记录了一次真实 U10 FAILURE 并明示 "Retain U10 timing risk"；**`fixture-proof.md:15` 的 27 例微秒/Tokyo 探针无任何已提交artifact**；**`:17` 的冷导入声明无任何已提交 artifact**；**`evidence/R03/mock-ledger.md` 未提交**；R05–R09 证据稀薄（R06/R07/R08 各 1 文件、R09 2 文件）；**无多进程竞态测试**；**无列类型 parity 测试** |

**总体算术**

```
BASE = (63.75 + 63.00 + 72 + 75 + 75) / 5 = 348.75 / 5 = 69.75
R09  = (77.50 + 78.75 + 85 + 85 + 85) / 5 = 411.25 / 5 = 82.25
Δ    = +12.50
```

### 6.5 三评分汇总

| 评分 | 原始审计 @a15316c | 本人 BASE @809d8ba | 本人 R09 @d6442a8 | Δ(BASE→R09) |
|---|---|---|---|---|
| **架构（总体）** | 70 | **69.75** | **82.25** | **+12.50** |
| **可维护性** | 65 | **63.75** | **77.50** | **+13.75** |
| **可扩展性** | 63 | **63.00** | **78.75** | **+15.75** |

### 6.6 关于分数的明确声明

1. **85+ 是目标，不是门禁。** R09 总体 **82.25 < 85**。**本人判定：目标未达成。** 本人**不会**为了凑到 85 而上调任何子项。
2. **几个点的差异不具统计意义。** 本评分是序数工具，用于**排序与定位缺口**。例如"复用 90 vs 研究引擎复用 90"之间、或"总体 82.25 vs 85"之间的差距，**不应被解读为精确的能力度量**。任何 ±5 分以内的比较都无实质意义。
3. **BASE 69.75 与审计 70 的 0.25 分差异完全来自本人对"可读性/复杂度"子项的 50→45 下调**（实测恶化，见 §6.2），除以 4 再除以 5 得 0.25。**这 0.25 分不具意义**，本人列出它只为算术透明。
4. **分数上升不等于可以发布。** 本报告的发布判断由 §4 各项的"是否阻断"与 §5 的 N1/N6 决定，**不由分数决定**。
5. **未达 100 的共同模式**：几乎每个子项的缺口都是**"已披露但无人承接"**（E4 assembly 残留、N2 类型分歧、N3 harness 点击、S1 watchdog 与对账 worker、容器类型债）。这是本次重构最值得指出的**系统性流程缺口**：**披露被当成了处置**。

---

## 7. 未来扩展接缝（实测接口与真实多资产消费者仍需之物）

### 7.1 Feature 接缝

| 接口 | path:line | 说明 |
|---|---|---|
| `FeatureLoader` Protocol | `src/macropulse/features/registry.py:43` | 加载器结构化协议 |
| `FeatureFallback` Protocol | `src/macropulse/features/registry.py:52` | 降级协议 |
| `KNOWN_CAPABILITIES` | `src/macropulse/features/registry.py:61` | 闭合能力词表 |
| `FeatureDescriptor` | `src/macropulse/features/registry.py:75` | 描述符 |
| `FeatureRegistry` / `register` | `src/macropulse/features/registry.py:94` / `:100` | 注册表与注册入口 |
| `FeatureResult` | `src/macropulse/features/result.py:53` | 结果信封；旧 JSON 字段保留 |
| `FeatureResult.computation` | `src/macropulse/features/result.py:70` | `PairResearch \| None`，`compare=False, repr=False` |
| 防御性拷贝 | `src/macropulse/features/result.py:72-84` | `__post_init__` 对七个可变容器 deepcopy |

### 7.2 Case / Profile 接缝

| 接口 | path:line |
|---|---|
| `KNOWN_CASE_CAPABILITIES` | `src/macropulse/features/research_cases.py:73` |
| case `register` | `src/macropulse/features/research_cases.py:119` |
| `build_default_case_registry` | `src/macropulse/features/research_cases.py:1007` |
| `KNOWN_PROFILE_CAPABILITIES` | `src/macropulse/features/country_profile.py:65` |
| `ProfileEntityKindRegistry` / `register` | `src/macropulse/features/country_profile.py:122` / `:134` |
| `build_default_profile_registry` | `src/macropulse/features/country_profile.py:1107` |

### 7.3 Timeline 事件类接缝

| 接口 | path:line | 说明 |
|---|---|---|
| `TimelineEventKind` | `src/macropulse/features/releases_timeline.py:1208` | 事件类描述符 |
| `TimelineEventKindRegistry` | `src/macropulse/features/releases_timeline.py:1229` | 注册表 |
| `register` | `src/macropulse/features/releases_timeline.py:1241` | 注册入口 |
| `MACRO_RELEASE_KIND` | `src/macropulse/features/releases_timeline.py:1309-1316` | 生产唯一默认事件类 |
| `MARKET_SESSION_KIND` | `src/macropulse/features/releases_timeline.py:1318-1325` | label **"Market session (test-only)"**；capabilities chronological_list / as_of_alignment / evidence_link；resolver `resolve_market_session` |
| **`build_default_timeline_registry()`** | `src/macropulse/features/releases_timeline.py:1328-1337` | **只注册 `MACRO_RELEASE_KIND`**。docstring：第二事件类经 `registry.register(...)` 自带 descriptor + resolver 注册，"no edit to this function, the catalog, the scope, the navigation core or the schema" |
| `align_publication_to_session` | `src/macropulse/features/releases_timeline.py:1058-1201` | 时段对齐纯函数；`:1149-1156` **显式 close_time 优先**；`:1173-1188` after_close → 下一时段 |

### 7.4 Provider 绑定接缝

| 接口 | path:line |
|---|---|
| `FetchTarget` Protocol | `src/macropulse/connectors/adapters.py:38` |
| `ProviderBinding` NamedTuple | `src/macropulse/connectors/adapters.py:46` |
| 四个 adapter / 四个 factory | `src/macropulse/connectors/adapters.py:53-70` / `:73-90`（BIS 惰性） |
| **`PROVIDER_BINDINGS`** | `src/macropulse/connectors/adapters.py:96-101` |
| `binding_for`（未知拒绝） | `src/macropulse/connectors/adapters.py:104-109` |
| `register_binding` | `src/macropulse/connectors/adapters.py:112-118` |
| `connector_for` / `fetch_via_binding` | `src/macropulse/connectors/adapters.py:121` / `:126` |
| 消费点 | `src/macropulse/ops/refresh.py:168` / `:176` |

### 7.5 资产身份接缝（**仅存在于 tests/**）

| 接口 | path:line | 说明 |
|---|---|---|
| `Listing(issuer, instrument, listing, venue, symbol, country)` | `tests/r09_market_fixture.py:22-29` | frozen；身份链 |
| `Fixing(venue, numerator, denominator)` | `tests/r09_market_fixture.py:32-36` | FX 有序对 |
| `Series` | `tests/r09_market_fixture.py:39+` | 序列 |
| `register()` | `tests/r09_market_fixture.py:286-306` | 驱动**真实生产注册表**：`build_default_registry()` :287、`build_default_timeline_registry()` :288、`features.register(FeatureDescriptor(...))` :289-290、`timeline.register(...)` :306 |
| `utc()` | `tests/r09_market_fixture.py` | naive 即抛 |

**本人判断**：R09 的扩展性证明是**真实的** —— 它确实只经 `register()` 就把第二资产类接入了生产注册表，零生产代码改动。但**身份模型本身住在 `tests/`，不在 `src/`**。这是"接缝可用"的证明，**不是**"能力已交付"的证明。

### 7.6 一个真实的多资产消费者仍然需要什么

依 `docs/Architecture.md:84`（本人核实原文）并结合本人实测，缺口清单：

1. **持久身份**：`uq_observation_identity`（`models.py:199-212`）必须扩展 venue/listing 维度，或引入独立的 listing/quote 表与外键。**当前 5 列约束使同一 symbol 的两个上市实体无法共存。**（A6，P1）
2. **持牌来源溯源**：真实市场数据的许可与来源链。当前 connector 只覆盖 World Bank / FRED / ILOSTAT / BIS 四个宏观源。
3. **权威交易所日历**：`MARKET_SESSION_KIND` 的 resolver 目前是 test-only；生产需要权威日历（含 DST、提前收盘、假日），且 `build_default_timeline_registry()` 需注册它。
4. **point-in-time symbology 与行动历史**：ticker 变更、拆股、并购的历史映射。R09 的 `Split` 只在 fixture 中。
5. **显式 cache / export 身份**：`views/fetch.py` 的缓存键与 `views/pairing.py` 的 21 列 CSV 头**都不含 listing/venue 维度**；多资产下会发生缓存串味与导出身份碰撞。
6. **独立存储评审**：`Architecture.md:84` 明列。
7. **盘中回放**：`views/replay.py:220,267,541` 的 UTC 日截断必须改为时段感知。（E1，P1）
8. **生产数据中的"已确认发布"**：当前 8126 行全是检索代理、`release_calendar` 为空。三独立门在真实数据上**从未被行使**。需要真实 release calendar 来源。

**明确声明**：以上 8 项**没有一项**在当前 src/ 中已具备。R09 的证明**不能**授权实盘或盘中交易决策（R10 契约原文）。

---

## 8. 历史证据完整性矩阵（R01–R09 + R05.1 + R08.1）

口径：**COMMITTED** = 在 R09 树中 `git ls-tree` 可见；**TEMPORARY** = 证据正文引用但**未提交**的运行期私有 artifact；**MISSING** = 被 crosswalk 或证据指名为验收 artifact 但**不存在**。

R09 树中 `evidence/` 下 R0x 相关共 **51 个文件**。

| 单元 | COMMITTED（文件名） | TEMPORARY（被引用但未提交） | MISSING |
|---|---|---|---|
| **R01** (8) | browser-summary.md、checks.md、contract.md、guard-matrix.md、run-2026-12-17T09-13-43-095Z.log、smoke-report.json、summary.md、test-results.md | `verify_cluster.py`、`diag_leaks.py`、`start_r01_services.py`、候选 SHA-256 清单、推送后远端回执 | — |
| **R02** (8) | browser-summary.md、checks.md、contract.md、pagination-matrix.md、run-…09-59-57-183Z.log、smoke-report.json、summary.md、test-results.md | **`r02_negatives_first.py`**（negatives-first 证明的执行体，正文明写 PRIVATE） | — |
| **R03** (7) | browser-summary.md、checks.md、contract.md、run-…11-04-22-745Z.log、smoke-report.json、summary.md、test-results.md | 付费竞态执行体、候选 SHA-256 清单 | **`mock-ledger.md` —— crosswalk 指名的 S1/S2 验收 artifact，未提交** |
| **R04** (8) | browser-summary.md、checks.md、contract.md、run-…12-24-01-534Z.log、smoke-report.json、snapshot-races.md、summary.md、test-results.md | **`r04_server_probe.py`**（57/57）、**`r04_migration_test.py`**（114/114）、**`r04_clone_staging.py`** | — |
| **R05** (7) | CODEX_REVIEW_HANDOFF.md、contract.md、parity.md、run-…14-01-35-162Z.log、run-…14-13-19-874Z.log、run-…14-14-54-431Z.log、smoke-report.json | `r06_94_repro` / `r06_94_fix` 日志（§9.4 复现） | **checks.md、summary.md、test-results.md、browser-summary.md 全无**（R05 是唯一有 3 个 run log 却无 checks/summary 的单元） |
| **R05.1** (4) | CODEX_REVERIFY_HANDOFF.md、corrections.md、smoke-report.json、verification.md | — | checks/test-results 无（但 verification.md 承载了全套数字 3298 / 341.36s） |
| **R06** (1) | **page-contracts.md（仅此一个）** | `r06_94_repro` / `r06_94_fix` 日志 | **checks / summary / test-results / browser-summary / smoke-report.json / contract 全无**（正文声称全套 3304 passed / 235.32s、浏览器 9/9 / 391.45s，**无 artifact 支撑**） |
| **R07** (1) | **provider-contracts.md（仅此一个）** | **`R07/receipt.md`**、**`r07_committed_smoke.py`** | **checks / summary / test-results / browser-summary / smoke-report.json / contract 全无**（正文声称 3326 passed / 258.31s、浏览器 5/5 / 251.52s，**无 artifact 支撑**） |
| **R08** (1) | **timings.md（仅此一个，673 行）** | **`R08/after_harness.js`**、**`R08/delayed_render.json`** | **checks / summary / test-results / browser-summary / smoke-report.json / contract 全无** |
| **R08.1** (1) | **checks.md（仅此一个，17 行）** | — | 其余全无。但 `:14` 给出 FINAL 3350 passed / 2 warnings / 215.74s 与 diff SHA-256 `4fc41486830c025f58f593094e1aa34366456897a80af1ff1883e059667219d2`；`:16` 自报一个 reporting-wrapper bug |
| **R09** (2) | **checks.md（8 行）+ fixture-proof.md（19 行）** | **27 例微秒/Tokyo 探针执行体（无任何痕迹）**、**冷导入探针执行体与日志（无任何痕迹）**、**冒烟 run log / smoke-report.json（checks.md:7 描述了一次含 U10 FAILURE 的实跑，却无 artifact）** | **checks 之外的 summary / test-results / browser-summary / smoke-report.json / contract 全无** |
| **R10** | **本报告是首个提交物** | — | Main 的 readiness.md / architecture.md 与 Agent B 的 reproduction.md 尚未提交（本人未读取 B） |

### 8.1 全套测试数链（由已提交证据重建，本人未运行 pytest）

```
R01   2842  (guard-matrix.md §8, 267.16s)
R02   2886  (+44)   (pagination-matrix.md §8, 319.09s)
R03   2928  (+42)   (checks.md)
R04   3078  (+150)  (snapshot-races.md, 285.77s)
R05   3263  (+185)  (parity.md, 280.41s)
R05.1 3298  (+35)   (verification.md, 341.36s)
R06   3304  (+6)    (page-contracts.md, 235.32s)
R07   3326  (+22)   (provider-contracts.md, 258.31s)  ← 本人在 4bc2386 上精确复现 22 例
R08   3337  (−6 +8 +9) (timings.md)
R08.1 3350  (+13)   (checks.md:14, 215.74s)
R09   3370  (+20)   (checks.md:4, 293.03s)            ← 本人静态计数 test_r09_point_in_time.py = 20 例，精确吻合
```

**本人独立佐证**：R08.1→R09 的 **+20** 与本人对 `tests/test_r09_point_in_time.py` 的静态用例计数（12 函数，2 个 parametrize = 3 + 7 → **20**）**精确相等**。这同时构成对 §9 第 1 条分歧的**反证**：若真有 27 例探针被加入全套，增量应为 +47 而非 +20。

`evidence/R09/checks.md:4` 另注明：该计数**早于一次最终的 test-only 编辑**，受影响的 20 个测试已重跑通过（0.62s）。`:5` 记仓库基线 18 ruff + 54 formatting（`docs/decisions.md:102` 记 18 ruff + 55 unformatted —— **1 处 formatting 计数差异**，本人未独立运行 ruff，标注为**未复核**）。

### 8.2 证据完整性的本人判断

- **R01–R04 证据充分**：每单元 7–8 个文件，含 run log、smoke-report.json、test-results、browser-summary，可交叉核验。
- **R05 起证据显著变薄**：R06 / R07 / R08 / R08.1 **各只有 1 个 markdown**，R09 只有 2 个。这些单元的全套数字与浏览器结果**只存在于散文叙述中，没有任何机器可读 artifact 支撑**。
- **关键执行体一律私有**：negatives-first、server probe、migration matrix、clone staging、committed smoke、after_harness、delayed_render —— **全部未提交**。这意味着**这些证明无法被第三方从仓库复现**，只能相信叙述。
- **本人立场**：这不足以判定这些数字为假（本人独立复现了其中可静态复核的部分：R07 的 22、R09 的 +20、R06 的 10 个行数、全部清单与图数字，**均精确吻合**）。但**证据完整性本身是一个实质缺口**，应在 readiness 中明示：**R05 之后的验收证明不具备仓库内可复现性。**

---

## 9. 与既有结论的分歧清单（本人无法证实者）

以下各条是本人**独立复核后无法在仓库中找到支撑**的既有声明。本人明确区分"**声明为假**"与"**声明无支撑但本人独立验证为真**"。

### 分歧 1 · `evidence/R09/fixture-proof.md:15` 的 27 例微秒 / Tokyo 探针 —— **无任何支撑，且与全套增量矛盾**

- **原文声明**：`fixture-proof.md:15` "A separate 27-case probe varied each of publication, knowledge and effectiveness at minus one, zero and plus one microsecond around 20:00 UTC, **presented in Tokyo time**. All matched the inclusive hand oracle. Exact Decimal comparisons use no price tolerance."
- **本人复核**：
  - 全仓库 grep `microsecond` / `Asia/Tokyo` / `27-case` / `27 case` 于 `tests/` `scripts/` `evidence/` `src/` `app/`：**唯一命中该声明的就是 `fixture-proof.md:15` 自身**。另两处 `microsecond` 命中是 `evidence/U16.1/sync-plan.md:9` 与 `audit-report.md:166`（讲 `refresh_runs` 时间戳，无关），以及 `src/macropulse/ops/scheduler.py:40`（无关）。
  - `tests/test_r09_point_in_time.py` 与 `tests/r09_market_fixture.py` 中 grep `microsecond` / `Tokyo` / `Asia/` / `itertools` / `product`：**零命中**。
  - 已提交的 R09 测试文件是 **12 函数 / 20 例**，**无任何微秒分辨率用例**，**无 Tokyo 时区**。最接近的 `test_local_publication_boundary`(:49-56) 用的是 **15:59 / 16:00 / 16:01（-04:00，美东）**，即 **分钟**分辨率、**19:59/20:00/20:01 UTC**。
  - **反证**：R08.1 3350 → R09 3370 的增量恰为 **+20**，与已提交文件的 20 例精确吻合。若 27 例探针曾被加入全套，增量应为 +47。
- **本人判定**：**该 27 例探针在仓库中不存在，也未进入全套**。它可能是一次未提交的私有运行，但**作为验收证据它是无支撑的**。**本人不采信该句作为 E1/S1 的验收依据。**
- **影响**：E1 的"微秒级边界 + 跨时区呈现"这一具体保证**降级为未证明**。E1 仍判 partial（基于**已提交**的 20 例，其分钟级边界与 fail-closed 覆盖是真实的）。

### 分歧 2 · `evidence/R09/fixture-proof.md:17` 的冷导入声明 —— **无已提交 artifact，但本人独立验证为真**

- **原文声明**：`:17` "Cold imports in both pairing/regression orders passed."
- **本人复核**：R09 只提交了 `checks.md` + `fixture-proof.md`，**无任何冷导入脚本、日志或 artifact**。
- **本人独立验证**：本人自写 13 例 fresh-interpreter 探针，**两环两序全部 exit 0**，并额外覆盖了 analysis 层纯度与 re-export 对象身份。
- **本人判定**：**声明为真，但在记录中无支撑**。这是**证据完整性缺口**，不是事实错误。本人以自己的 13/13 测量替代该声明作为依据。

### 分歧 3 · `evidence/R03/mock-ledger.md` —— **crosswalk 指名的验收 artifact 未提交**

- `AUDIT_CROSSWALK.md` 把 `evidence/R03/mock-ledger.md` 列为 S1/S2 的验收 artifact。
- **本人复核**：R09 树中 `evidence/R03/` 只有 7 个文件（browser-summary、checks、contract、run log、smoke-report.json、summary、test-results），**`mock-ledger.md` 不存在**。
- **本人判定**：**MISSING**。S1/S2 的验收只能依据 `tests/test_r03_paid_boundary.py`（38 个 test 函数，本人已逐个审读）与 R03 的其余 7 个 artifact。本人据此仍判 S2 verified、S1 partial，但**必须记录该指名 artifact 缺失**。

### 分歧 4 · `evidence/R09/checks.md:7` 描述了含 FAILURE 的冒烟实跑，却无冒烟 artifact

- `:7` 记 U10 在 line 4384 "cutoff date_input persists in latest mode" **FAILURE**，改 1.5s 等待后修复，随后在新克隆上 3 个会话转绿，"Retain U10 timing risk."
- **本人复核**：R09 **未提交任何** smoke-report.json / browser-summary.md / test-results.md / run log。
- **本人判定**：该次实跑**无法从仓库核验**。本人采信其"保留 U10 时序风险"的**风险披露**（这对本人有利，是诚实披露），但**不采信其"3 个会话转绿"作为已验证事实**。T3 判 open 部分基于此。

### 分歧 5 · R06 / R07 / R08 的全套与浏览器数字无 artifact 支撑

- R06 `page-contracts.md` 声称 3304 passed / 235.32s、浏览器 9/9 / 391.45s；R07 `provider-contracts.md` 声称 3326 passed / 258.31s、浏览器 5/5 / 251.52s；R08 `timings.md` 声称门禁 7/7 / 303.30s。
- **本人复核**：这三个单元**各只提交了 1 个 markdown**，无 checks / test-results / browser-summary / smoke-report.json。
- **本人判定**：**数字本身本人无法证伪**（且本人精确复现了 R07 的 22 例与 R06 的 10 个模块行数，说明作者叙述总体可靠），但**这些数字在仓库内不可复现**。标注为**无支撑（unsubstantiated in record）**，非"虚假"。

### 分歧 6 · 本人自身早期草稿的两处错误（主动纠正，供溯源）

1. **"pandas/numpy 被 4 个测试文件导入"—— 错**。真实顶层导入**恰好 2 处**（`test_regression.py:34`、`test_briefing_lab.py:43`）；另 2 处 grep 命中是子串边界断言。已在 §3.5 / N4 纠正。
2. **把 A1 的 `offline_legacy` 豁免当作"隐藏缺陷"—— 错**。`evidence/R05.1/corrections.md:8` **已明确披露**该豁免仅限"unpinned、unversioned MockTransport"，且"真实未 pin 服务仍须提供 totals 与 identities"。本人已降级为 **P3 设计气味**并**给予披露 credit**。
3. **把"多进程竞态测试其实是线程"当作虚假声明 —— 需校准**。`docs/decisions.md:113` **公开记载** "exercised with ThreadPoolExecutor+Barrier races"。机制**确实是服务端跨进程**（真实 PG advisory lock + UNIQUE），5 个独立 backend **确实**行使了它。这是**覆盖限制**（无多 Python 进程测试），**不是误述**。已在 S1 中按此表述。
4. **T1 离线探针的 1 处 "FAIL" 是本人预期写错**，非缺陷（详见 §4 T1）。已记录为"探针预期已纠正"。

### 分歧 7 · 静态计数方法限制（**非分歧**，明确标注 non-comparable）

- 本人 parametrize 计数器对 `test_import_boundaries.py` 给 5（真实 **8**，读源码核定）、对 R07 给 19（真实 **22**，在 `4bc2386` 上核定）。
- **这两处是本人方法的限制，不是与证据的差异。** 证据数字**正确**。

### 分歧 8 · 嵌套峰值定位符（**非度量分歧**）

- 审计 `app/dashboard.py:2425` vs 本人 `:2326`，**深度值同为 9**。并列最深节点的首/末取舍差异。标注 non-comparable。

### 分歧 9 · ruff / formatting 基线计数 1 处差异（**未复核**）

- `evidence/R09/checks.md:5` 记 18 ruff + **54** formatting；`docs/decisions.md:102` 记 18 ruff + **55** unformatted。
- 本人**未运行 ruff**（红线禁止完整运行；且 lint 非本人任务范围）。标注为**未复核的 1 处计数差异**，不作判定。

---

## 10. 发布范围判断与独立签名

### 10.1 当前发布范围的界定

依 `docs/decisions.md:103`（非部署证明）、`TASKS.md:78/91/93/95`、`SESSION_STATE.md:71`、`docs/Architecture.md:84`、`evidence/R09/fixture-proof.md:19`，本人把当前范围理解为：

> **宏观-only、非部署（non-deploying）、付费关闭（deny-by-default）的重构检查点；不含多资产/股票身份，不含盘中/实盘交易决策。**

### 10.2 阻断判断

**P0：无。** 本人未发现任何在当前范围内导致数据错误、资金损失或安全泄漏的已证明缺陷。

**P1 清单（5 项）**：

| ID | 项 | 对当前范围 | 触发阻断的条件 |
|---|---|---|---|
| **A6** | 生产资产身份缺失（约束未变） | 不阻断 | 任何多资产/股票/市场身份能力表述 |
| **E1** | 生产盘中研究未实现（replay 仍 UTC 日截断） | 不阻断 | 任何盘中/实盘交易决策表述 |
| **S1** | 无总时限 watchdog + 无对账 worker（defer R08 从未落地） | 不阻断（付费关闭） | **在生产启用付费生成** |
| **N1** | 版本未 bump 而新增 15 个被无保护导入的安装模块 | 不阻断（非部署） | **任何云端部署** |
| **N6** | 新增 SCC 违反 "No new cycle" 门禁 | 不阻断（非功能缺陷） | **把 R09 称为"门禁全绿"** |

**本人结论**：**对当前界定的发布范围，无阻断项。** 但发布说明**必须**包含以下五条显式限制，否则范围会被误读：

1. 不授权多资产 / 股票 / 市场身份能力（A6 open）。
2. 不授权盘中 / 实盘交易决策（E1 open；R10 契约原文）。
3. 不启用付费生成，除非先补齐总时限 watchdog 与 `pending_reconcile` 对账 worker（S1）。
4. 不做云端部署，除非先 bump 版本并做 wheel-proof（N1）。
5. 保留 "U10 timing risk" 与 u07 浏览器 flake 的显式风险条目；不得声称浏览器门禁稳定（T3 open）；不得声称哨兵有浏览器回归覆盖（N3）。

另需处置（非阻断但必须记录）：N6 的消环或显式豁免；N2 的列类型 parity 测试；N4 的 dev extras 补齐；§8.2 的"R05 之后验收证明不具仓库内可复现性"。

### 10.3 阶段耗时（实际记录）

| 阶段 | UTC | 累计 |
|---|---|---|
| 开始（读契约、crosswalk、目标/门禁/测试策略） | 04:37:17 | 0 |
| 清单脚本完成 + 五固定点校准 | 04:47:29 | ~10 min |
| 依赖图 / SCC / 克隆 / 冷导入 / 死代码 / 守卫探针完成 | 04:55:12 | ~18 min |
| 15 项发现复审 + 接缝 + 证据矩阵调查完成 | 04:57:27 | ~20 min |
| 补充核定（R07 22 例、R09 20 例、微秒探针全仓库反证、依赖图渲染） | 05:08:13 | ~31 min |
| 报告撰写与提交 | 见文件时间戳 | — |

私有草稿与原始日志全部保留在 `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10/A/`（`inventory.py/.json/.log`、`tables.py/.log`、`graph.py/.json/.log`、`coldimport.py/.json/.log`、`t1_guard_probe.py/.log`、`deadcode.py/.json`、`uicheck.py`、`t2nodes.py`、`diagram.py/.log`、`r07_at_commit.py`、`r07_at_r081.py`），**均在仓库之外**。

### 10.4 独立签名

> **本人以独立架构审计代理（Agent A）身份签署本报告。**
>
> 本人声明：本人**未实现**本次验收范围内的任何代码、测试、迁移、配置或证据；本报告的全部度量均由本人从 Git 对象独立重新测量，全部判断均由本人独立形成；本人**未继承**任何先前会话的结论、测试数字、评分或 PASS 判定；本人**未读取、未参考、未等待** Agent B 的 `evidence/R10/reproduction.md`；本人**未运行** pytest、数据库、网络、付费 API、服务或浏览器；本人**未做任何 git 状态变更**；本人**未修改**任何既有仓库文件，本报告是本人唯一的仓库写入；本人**未输出**任何凭据、连接串、含机密的 URL 或原始 env dump。
>
> 凡本人无法证实的既有声明，已在 §9 逐条 explicit 列出，并区分"无支撑"与"为假"。凡本人方法存在限制之处，已标注 non-comparable 而非伪装成差异。凡本人自身草稿出错之处，已主动纠正并留痕（§9 分歧 6）。
>
> **本人给出的三评分为：架构（总体）82.25 / 可维护性 77.50 / 可扩展性 78.75。85+ 目标未达成。分数用于排序，几个点的差异不具统计意义。**
>
> **本人对当前界定范围（宏观-only、非部署、付费关闭）的判定：无 P0，无阻断项，但附 §10.2 的五条强制限制与四项必须记录的处置。**
>
> 签名：**Agent A — Independent Architecture Auditor, R10**
> 签署时间（UTC）：**2026-12-18T05:08:13Z**
> 受审 HEAD：`d6442a8469857ad7512720be4a4b0ceb2b410ac8`
> 对照 BASE：`809d8ba369dbc51396affc506c9e72c962c2954a`
> 校准锚点：`a15316cbdecbfdf3a305ef935ab80180ccd804df`（仅溯源/校准）

---

*本报告为 R10 Agent A 的独立审计产物。Main 拥有 readiness.md / architecture.md；Agent B 拥有 reproduction.md。本报告的结论不应与 B 的报告合并为单一"通过"判定 —— 两者须由 Main 分别呈现，分歧须显式保留。*
