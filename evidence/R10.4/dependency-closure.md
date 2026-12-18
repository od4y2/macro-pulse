# R10.4 · Dependency closure — "No new cycle" 最终裁定

**Owner: Main（独立实现，未继承 Agent A / Codex 数字）**
**候选 R10.3 `abf0234d99b80f9d78e82e501faad758ba366822`**
**执行 2026-12-18T09:4x–09:5xZ · 状态 NEWLY-EXECUTED**

本文件回答 R10.2 遗留的**唯一直接阻断项**：`QUALITY_GATES.md:7`「No new cycle」在两种静态依赖解析口径下结论不一致。

---

## 1. 方法与口径声明（与 R10.2 一致）

私有脚本：`/Users/henryliu/.macropulse/refactor/refactor-20261217/r104_scc_closure.py`
原始输出：`/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.4/main/scc-closure.json`

`build()` 与 `tarjan()` 的解析逻辑**与 R10.2 的 `r102_scc_crosscheck.py` 行为完全一致**，以保证四版本可比。统一口径：

| 项 | 规则 |
|---|---|
| 数据来源 | **全部 `git ls-tree -r <sha>` + `git cat-file blob`**，四版本均从 Git objects 读取；**未用当前工作树冒充历史版本** |
| 模块发现 | `src/macropulse/**.py`；`__init__.py` 折叠为包名 |
| 排除范围 | `app/`（与 R10.2 同）；**`.pyi` 存根**（后缀非 `.py`，且存根永不执行） |
| AST | `ast.parse` + `ast.walk` |
| 相对导入 | 按 `node.level` 上溯包路径后拼 `node.module` |
| 绝对导入 | `node.module` / `alias.name`，仅保留 `macropulse*` |
| 去重 | 边为 `set[tuple[str,str]]`，自环剔除 |
| SCC | 迭代式 Tarjan，仅保留 **>1 节点**分量，成员排序后分量排序 |
| **口径 (i) deepest-prefix** | 边目标 = **语句中书写的模块**。`from a.b import c` → `a.b`（c 视为符号）；`import a.b.c` → `a.b.c` |
| **口径 (ii) parent-inclusive** | (i) 全部边 **加上目标每一级祖先包**的边（CPython 先初始化父包） |
| TYPE_CHECKING | **同时给出「计入」与「剔除」两套结果**，见 §5 |
| 动态导入 | `importlib.import_module` / `__import__` **单独披露、不计为静态边**，见 §6 |

**R10.4 相对 R10.2 的方法学修正（重要）**：R10.2 的门禁判据写作 `c <= b`，比较的是**分量个数（整数）**。Codex 在 R10.3 报告中正确指出「个数相等不代表成员相同」。本轮改为**成员集合逐一比对**，并额外判定「既有分量是否扩张」。这是本轮能给出确定结论的关键。

---

## 2. 四版本 × 两口径 —— Main 独立重算结果

| 版本 | SHA | 模块 | 直接边 (i) | 父包边 (ii) | SCC(i) | SCC(ii) |
|---|---|---:|---:|---:|---:|---:|
| U16.7 BASE | `809d8ba` | **95** | **227** | **392** | **1** | **7** |
| R09 | `d6442a8` | **113** | **347** | **557** | **2** | **8** |
| R10.1 | `b2420af` | **113** | **346** | **557** | **1** | **8** |
| **R10.3** | **`abf0234`** | **113** | **343** | **553** | **1** | **7** |

**与 Codex 参考表逐格相同 —— 但本轮为独立重算，非硬编码通过。**

---

## 3. 完整 SCC 成员集合（口径 (ii)，计入 TYPE_CHECKING）

**BASE（7 个分量）**
```
6  briefing, briefing.claims, briefing.generate, briefing.llm, briefing.prose, briefing.run
2  case_study, case_study.china_health
5  connectors, connectors.fred, connectors.ilostat, connectors.persist, connectors.worldbank
5  features, features.country_profile, features.overview_feature, features.releases_timeline, features.research_cases
2  ops, ops.scheduler
2  report, report.qa
3  views, views.labels, views.regression
```

**R10.3（7 个分量）**
```
6  briefing, briefing.claims, briefing.generate, briefing.llm, briefing.prose, briefing.run
2  case_study, case_study.china_health
5  connectors, connectors.fred, connectors.ilostat, connectors.persist, connectors.worldbank
6  features, features.country_profile, features.overview_feature, features.registry, features.releases_timeline, features.research_cases
2  ops, ops.scheduler
2  report, report.qa
3  views, views.labels, views.regression
```

**口径 (i)**：BASE 与 R10.3 **均为唯一分量** `[views, views.labels, views.regression]` —— **成员完全相同**，且**正是门禁文本明文豁免的那一条链**。

**关键事实：`analysis` / `analysis.aggregation` / `analysis.research` / `analysis.vintage` / `analysis.publication` 在 R10.3 的两种口径下均不出现在任何 SCC 中。**（脚本直接判定：`analysis in any SCC(i) = False`，`analysis in any SCC(ii) = False`。）

---

## 4. 边集差分

**R10.1 → R10.3：纯删除，零新增**

| 口径 | 删除 | 新增 |
|---|---:|---:|
| (i) | **3** | **0** |
| (ii) | **4** | **0** |

```
(i)  - analysis → analysis.aggregation
     - analysis → analysis.research
     - analysis → analysis.vintage
(ii) 以上三条，另加
     - analysis → macropulse
```

**R09 → R10.1（复核 R10.2 的枢纽结论）**：(i) 删除 1 / 新增 0；**(ii) 删除 0 / 新增 0 —— 边集完全相同**。R10.2 据此判 HOLD 的事实基础**在本轮被独立复现，成立**。

**BASE → R10.3**：新增边全部来自 R01–R09 已验收的模块拆分（`ui.renderers.*`、`views.*` 等），**R10.3 自身未新增任何边**。

---

## 5. 决定性证据 —— TYPE_CHECKING 剔除后的成员集合

`features` 分量在「计入 TYPE_CHECKING」时由 5 成员变为 6 成员（ gained `features.registry`）。这是 BASE→R10.3 **唯一**的成员差异。剔除 TYPE_CHECKING-only 边后：

| 版本 | 直接边 (i) | SCC(i) | 父包边 (ii) | SCC(ii) |
|---|---:|---:|---:|---:|
| BASE | 227 | 1 | 392 | **7** |
| R09 | 345 | 2 | 551 | **8** |
| R10.1 | 344 | 1 | 551 | **8** |
| **R10.3** | **341** | **1** | **547** | **7** |

**剔除 TYPE_CHECKING 后，R10.3 的 7 个分量成员集合与 BASE 逐字节相同**（briefing 6 / case_study 2 / connectors 5 / **features 5** / ops 2 / report 2 / views 3）。`features.registry` **不再属于任何 SCC**。

即：该成员差异**完全且仅仅**由一条类型检查期边造成，**运行时不存在**。

---

## 6. `features.registry` 专项调查（授权 §6 要求）

| 问题 | 独立结论 | 证据 |
|---|---|---|
| **最早引入该变化的提交** | **`14901f6` = R05「Unified Research Engine」** | `git log --reverse -S "from macropulse.features.result import FeatureResult" -- src/macropulse/features/registry.py` 首条即 `14901f6`；其父 R04 `fb5c2b6` 中该文件 `features.result` 出现次数 **0**；BASE `809d8ba` 中 registry.py **无任何内部导入** |
| 是否仅类型检查期存在 | **是** | `features/registry.py:38-39`：`if TYPE_CHECKING:  # pragma: no cover - typing only` / `    from macropulse.features.result import FeatureResult`。AST 判定 `type_checking_only = true`（R09 / R10.1 / R10.3 三版本一致） |
| 是否存在真实运行时初始化依赖 | **否** | 剔除该边后 registry 脱离全部 SCC（§5）。运行时 registry.py 只导入 stdlib |
| 是否扩张既有 SCC | **是，但仅在把类型检查边当作运行时边的静态口径下**；扩张 **+1 成员**，非新增分量 | §3 / §5 对照 |
| 是否违反原始 No new cycle 契约 | **否**（论证见 §7） | — |
| 是否构成当前发布阻断 | **否** | 无运行时环；且**非 R10.3 引入**，R10.3 边集纯删除 |
| 是否记为后续技术债 | **是，P3**（见 debt-register N9） | 建议把 TYPE_CHECKING 边在依赖台账中显式标注，避免口径歧义复发 |

**Codex 报告称「since at least R09」——属实但不精确；本轮把引入点前推并钉死到 R05。**
**未将类型检查边误报为已证明的运行时崩溃。**

---

## 7. 动态导入披露与反指标规避控制

R10.3 在 `analysis/` 下的动态导入站点**穷举为 2 处**（R10.1 为 0 处）：

```
src/macropulse/analysis/__init__.py:55  import_module(f".{name}")            # name ∈ _SUBMODULES（4 个，闭集）
src/macropulse/analysis/__init__.py:58  import_module(f".{_EXPORTS[name]}")  # name ∈ _EXPORTS（22 个，闭集）
```

两处目标均由**封闭字典/冻结集合**约束，**不存在任意模块加载**。二者**已在本文披露**，未被隐藏为字符串以规避统计。

**反规避判定**：若把这 2 处动态边按 R10.1 的拼写计入静态图，`analysis → research` 等边会恢复，口径 (ii) 的 analysis 环也会恢复。因此**必须同时给出真实初始化行为证据**，否则单看静态图不足以判定改善。该行为证据由 Main 在**真实服务环境**下独立取得（`r104_lazy_probe.py` → `R10.4/main/lazy-service-env.json`，**23 检查 ALL_TRUE**）：

- `import macropulse.analysis` 后 `sys.modules` 中 **0 个子模块**；
- `dir()` 后仍 **0 个**；
- 缺失名 `hasattr` / `getattr` 后仍 **0 个**，且正确抛 `AttributeError`；
- 冷导入 `aggregation` / `vintage` / `publication` 优先，**research 均未加载**；
- 首次访问 `PairResearch` **按需**加载 research，且 `is` 身份与子模块对象相同；
- 4 个子模块包级访问身份全部 `is` 相同。

**结论：这是真实的初始化依赖改善，不是空转发、不是把决策藏在模块层、不是字符串藏依赖。** 真实的按需访问依赖依然存在并已被披露 —— 按授权 §7「允许记录正常的按需访问依赖」，它不等同于模块初始化循环。

---

## 8. 门禁裁定

| 口径 | BASE | R10.3 | 新增分量 | 既有分量扩张 | 裁定 |
|---|---:|---:|---:|---:|---|
| **(i) deepest-prefix** | 1 | 1 | **0** | **0** | **PASS**（成员完全相同，且为门禁明文豁免链） |
| **(ii) parent-inclusive，剔除 TYPE_CHECKING（运行时诚实口径）** | 7 | 7 | **0** | **0** | **PASS**（成员集合与 BASE 逐字节相同） |
| (ii) parent-inclusive，把 TYPE_CHECKING 当运行时边 | 7 | 7 | 0 个新分量 | features **+1 成员** | 见下方论证 |

**对第三行的论证（为何不构成 HOLD）**：
1. `features` 分量**在 BASE 中已存在**，这不是「新增循环」，而是既有分量在纯静态口径下 +1 成员；
2. 造成该差异的边**只在 `if TYPE_CHECKING:` 下存在，运行时永不执行**，因此**不存在运行时初始化环**（§5 已证）；
3. 门禁自身的豁免先例明确把静态包边定性为「a static package edge, **not a proven crash**」，本轮遵循同一标准；
4. 授权 §6 明文要求「**不得将已有类型检查边误报为已证明的运行时崩溃**」；
5. 该边**由 R05 引入，非 R10.3 引入**；R10.3 对边集**只删不增**（§4）。R09 携带同一 registry 扩张已被接受并打过成功标签，可作旁证（非决定性依据）。

**最终裁定：R10.2 遗留的「No new cycle」阻断项 —— 已闭合（CLOSED）。**
`analysis` 相关新增 SCC 在**两种口径下均真实消失**，并有静态图与真实初始化行为**双重证据**。

---

## 9. 证据状态与局限

| 项 | 状态 |
|---|---|
| 四版本两口径重算 | **NEWLY-EXECUTED** |
| R09→R10.1 (ii) 零差分 | **REPRODUCED**（独立实现复现 R10.2 结论） |
| TYPE_CHECKING 剔除变体 | **NEWLY-EXECUTED** |
| features.registry R05 provenance | **NEWLY-EXECUTED** |
| 服务环境惰性行为 23 检查 | **NEWLY-EXECUTED** |
| 动态站点穷举 | **NEWLY-EXECUTED** |

**局限（如实声明）**：
- 口径 (ii) 沿用 R10.2 的「**目标的**祖先包」规则，**未**加入「每个模块 → 自身父包」的无条件边。后者会使几乎所有包与其子模块成环，与 R10.2/R09 历史数字不可比。本轮为保持可比性刻意沿用，并在此显式声明该建模选择。
- 静态图不覆盖 `app/`（与 R10.2 同口径）；`app/dashboard.py` 的复杂度指标由 Agent A 单独跟踪。
- `.pyi` 被排除的理由是「存根永不执行」；若某扫描器计入存根，analysis 环会在纸面上复现 —— 该口径不符合运行时事实，本轮不采用，但予以披露。
- **自查缺陷 D1**：首版惰性探针错误地要求「对**已存在**导出 `hasattr` 也不得加载子模块」。PEP 562 下 `hasattr` 必须解析属性，必然加载其所有者，这与 R10.1 行为一致。该断言为**我的 oracle 缺陷，非产品缺陷**，已改为「缺失名不加载 / 已存在名按需加载」后重跑通过。原始失败已如实记录。
