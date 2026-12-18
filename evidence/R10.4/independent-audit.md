# R10.4 独立验收审计 — Agent A（依赖架构审计员）

> **角色声明**：本审计由 **Agent A** 独立完成。我**没有**实现被审代码。本报告的全部结论均来自我本人对 Git 对象、源码与真实解释器行为的**一手取证**，不采信实现方（Codex）或 Main 的任何数字作为证据。
> **独立性声明**：在形成本报告全部结论之前，我**未读取、未复制** Agent B 的 `evidence/R10.4/reproduction.md`，也未读取本目录下其他代理产出的 `dependency-closure.md` / `readiness.md`。
> **写入边界**：本次审计在仓库内**只写入本文件一个文件**。其余全部产物位于私有 scratch 目录（见 §12）。未修改 `src/`、`tests/`、`scripts/`、`migrations/`、应用配置、`pyproject.toml`，未触碰只读 prompt 包，未触碰任何历史 evidence。未执行 `git commit/tag/push/checkout/stash`，HEAD 未移动。未运行完整 pytest 套件，未运行浏览器 harness。未连接任何数据库/服务，未向 :8000（pid 10402）或任何既有监听进程发送信号。未发起真实付费模型调用或外部网络请求。未输出任何凭据值。

---

## 0. 候选身份与范围（REPRODUCED）

| 角色 | 标签 | SHA-1（我本人 `git rev-parse` 复核） |
|---|---|---|
| 基线 | BASE / U16.7 | `809d8ba369dbc51396affc506c9e72c962c2954a` |
| 中间 | R09 | `d6442a8469857ad7512720be4a4b0ceb2b410ac8` |
| 前候选 | R10.1 | `b2420af9f9d4b0c7534d104b686c929851e8b403` |
| **受审候选** | **R10.3 = HEAD** | **`abf0234d99b80f9d78e82e501faad758ba366822`** ✓ |

- `git diff --stat R10.1..R10.3` = **恰好 4 个文件，+230 / −49** ✓（我本人复算）
- 4 个文件为：`src/macropulse/analysis/__init__.py`（改写）、`src/macropulse/analysis/__init__.pyi`（新增）、`tests/test_analysis_imports.py`（新增）、`evidence/R10.3/checks.md`（新增证据）。
- **产品代码变更面 = 1 个文件**（`analysis/__init__.py`）。其余为类型存根、新测试、证据文档。
- 工作目录：`/Users/henryliu/Developer/macro-pulse-refactor-20261217`（隔离 worktree）。全程未 `cd` 进入 `/Users/henryliu/Developer/macro-pulse`。
- 解释器：`/Users/henryliu/venvs/mp-dev/bin/python`（3.13.14）。未使用 anaconda 的 `python`。

---

## 1. 方法论声明（单一、一致、可复现）

四个版本、两种口径、两种 TYPE_CHECKING 处理，**全部使用同一套规则**，无任何版本特例、无任何硬编码参考值作为通过条件。所有历史版本的源码**一律取自 Git 对象**（`git ls-tree -r -l <sha>` + 单次 `git cat-file --batch`），**绝不用工作树替代历史版本**。每个 blob 均做 SHA-1 完整性校验（`sha1(b"blob " + len + b"\0" + content)` 必须等于 tree 中记录的 blob id），四版本 + R05 共 5 棵树 **`integrity_failures = NONE`**。

### 1.1 模块发现规则
- **根**：`src/macropulse/**.py` 与 `app/**.py`（主口径 **VAR_A**）。
- **是否包含 `app/`**：**包含**。理由：`QUALITY_GATES.md:7` 要求追踪 "entry fan-out"，而唯一真实入口 `app/dashboard.py` 不在 `src/` 下；排除它会使入口扇出指标无法计算，也会漏掉入口对纯代码层的真实依赖。为与 Main/Codex 的 src-only 口径对账，我**同时**计算了 **VAR_B（仅 `src/`）**，见 §3.3。
- **`.pyi` 是否排除**：**排除**。理由（三条，均已实证）：
  1. `.pyi` 是 PEP 561 类型存根，**从不被 CPython 执行**，不产生任何 import 边；
  2. 实测加载器为 `SourceFileLoader`、`spec.origin` 指向 `.py`，`.pyi` **从未出现在 `sys.modules`**；
  3. **反事实实证**：我构造了删除存根的树 `tree-R10.3-nostub`，其运行时行为与含存根树**完全一致**（22 个导出名、`children_after_package_import = []`、全部对象身份 `True`、计时同量级）。
  → 把 `.pyi` 计入依赖图会凭空制造不存在的边。**排除是正当的，不是规避。**
- `__init__.py` → 映射为**包名**（去掉 `.__init__`）；`src/` 前缀剥离；`app/` 保留为顶层模块名（`app:dashboard` 形式记法，节点名 `app.dashboard`）。
- 非 `.py` 文件、`tests/`、`scripts/`、`alembic/`、`docs/` **不作为图节点**（它们不是产品运行时模块；`tests/` 与 `scripts/` 单独计入 §7 的规模指标）。

### 1.2 解析与边解析
- **AST 解析**：`ast.parse(text, filename=path)`，**遍历整棵树**（`ast.walk`），因此函数体内、`if` 分支内、类体内的 import 全部计入。
- **相对导入**（`ImportFrom.level > 0`）：**包感知**解析。
  `base = mod if is_pkg else mod.rsplit(".", 1)[0]`，再向上截断 `level - 1` 层；若 `node.module` 非空则拼接 `base + "." + node.module`。
  （非包感知的朴素 `rsplit` 会把 `from . import x` 在子模块中错解一层；我实测两种规则，采用包感知，因为它符合 CPython `importlib._bootstrap._resolve_name` 语义。）
- **绝对导入**：`Import` 取每个 `alias.name`；`ImportFrom(level=0)` 取 `node.module`。
- **别名展开**（R10.2 Agent A 规则，VAR_A/VAR_B 采用）：`from a.b import c` 的候选目标集为 `{a.b, a.b.c}`——因为 `c` 可能是 `a.b` 的子模块（真实初始化会加载它），也可能是属性。两种可能都保留，交由 §1.3 的前缀解析裁决。
- **口径 (i) deepest-prefix（语句所指模块）**：对每个候选目标，取**存在于模块集中的最长点分前缀**，产生**一条**边。语义 = "这条语句点名了哪个模块"。
- **口径 (ii) parent-inclusive（父包全含）**：对每个候选目标，把**存在于模块集中的每一个祖先前缀**都连边。语义 = CPython 真实初始化顺序：导入 `a.b.c` 必先执行 `a`、`a.b` 的 `__init__`。**这是能反映初始化环的口径。**
- **去重**：节点集为 `set`；邻接表为 `defaultdict(set)`，同源同靶多重语句只记一条；**自环丢弃**（`best != m`）。
- **SCC**：**迭代式 Tarjan**（显式栈，避免 114 节点 × 深图的递归限制），只报告**非平凡分量**（`len > 1`；自环已丢弃故不计）。
- **TYPE_CHECKING 处理**：**两种都报**。识别 `if TYPE_CHECKING:` / `if typing.TYPE_CHECKING:` 守卫子树内的 import 节点，标记为 TC-only；分别给出 **含 TC** 与 **排除 TC** 的边数与 SCC。
- **动态导入**：单独穷举披露（§6.2），并做**反事实计数**（§6.3）。主口径**不**把字符串目标当作无条件静态边——理由与代价在 §6.3 完整披露，不隐藏。

### 1.3 复杂度指标定义（与 R10.2 一致）
- **M(f)** = 1 + 整棵子树内的判定节点数（`If, IfExp, For, AsyncFor, While, Try, TryStar, ExceptHandler, With, AsyncWith, Match, match_case, comprehension`）+ Σ(`len(BoolOp.values) - 1`)。嵌套 `def` **既单独计数，也计入外层**（whole-span 口径）。
- **Mc(f)**（McCabe 变体）= 1 + `If, IfExp, For, AsyncFor, While, ExceptHandler, comprehension` + BoolOp 连接数（**不含** `With/Try/Match`）。
- **嵌套控制深度** = `If/For/AsyncFor/While/Try/TryStar/With/AsyncWith/Match` 的最大 AST 层数。
- **精确重复 AST 体** = 产品函数 `span >= 6` 且 `ast.dump(Module(body=fn.body))` 完全相同（**含 docstring，不做任何归一化**）。这是**语法克隆**，不等于语义重复；语义重复另行判断（§7.3）。
- **死代码启发式** = 单下划线前缀函数（含方法）在 产品 + tests + scripts + app 全域的 `Name`/`Attribute` 命中数为 0。**这是启发式，有误报**（见 §7.4）。

---

## 2. 完整性与范围核验（mandate 1）

### 2.1 三个代码/测试文件的 SHA-256（NEWLY-EXECUTED）

我分别从 **Git 对象**与**工作树**计算 SHA-256，并与 `evidence/R10.3/checks.md` 的声明比对：

| 文件 | SHA-256（我计算） | git == worktree | == checks.md 声明 |
|---|---|---|---|
| `src/macropulse/analysis/__init__.py` | `7cf0c7e576ce09c617f53e39f992e91c8c047e473965afef40c73133e718db7c` | ✓ | **MATCH** |
| `src/macropulse/analysis/__init__.pyi` | `1f735b4d758b0f899dd0f3fa3601fe82e4b5a93f5675be7d99a86c32da01de46` | ✓ | **MATCH** |
| `tests/test_analysis_imports.py` | `b2f6e3df8ed59fbf880fe4197c987222b0c5db7171457ec5de0aba1e10c0a1e2` | ✓ | **MATCH** |

### 2.2 范围核验（NEWLY-EXECUTED，逐条）

| 核验项 | 结果 | 标签 |
|---|---|---|
| 其他产品代码变更 | **无**（`src/` 下仅 `analysis/__init__.py` + 新增 `.pyi`） | NEWLY-EXECUTED |
| schema / migration 变更 | **无**：`alembic/`、`alembic.ini` **UNCHANGED**（541 行 / 7 文件，R10.1 == R10.3） | NEWLY-EXECUTED |
| 应用配置变更 | **无**：`pyproject.toml`、`requirements.txt`、`package.json`、`docker-compose.yml`、`.streamlit/`、`app/` 全部 **UNCHANGED** | NEWLY-EXECUTED |
| 浏览器 harness 变更 | **无**：`scripts/` 下 **26 个文件逐一字节比对，differing = NONE**，含 `scripts/smoke_browser.js` | NEWLY-EXECUTED |
| 既有测试被删除 | **NONE** | NEWLY-EXECUTED |
| 既有测试被修改/弱化 | **NONE**（唯一 tests 变更是**新增** `test_analysis_imports.py`） | NEWLY-EXECUTED |
| 历史 evidence 被篡改 | **无**：`evidence/R10/`、`R10.1/`、`R10.2/`、`R10.3/` 的 tracked diff 为空；未跟踪文件 mtime（`R10/` 13:14–13:30、`R10.2/` 15:02–16:35）**全部早于** R10.3 提交时间 `2026-12-18T17:21:18+08:00` | NEWLY-EXECUTED |
| 依赖扫描器脚本被改 | **仓库内不存在依赖扫描器脚本**（Main 的扫描器在 scratch，不在版本控制内）；`scripts/` 26 文件字节恒等已覆盖此风险 | NEWLY-EXECUTED |
| 质量门文档被改 | `QUALITY_GATES.md` **不在本 worktree 的版本控制内**（prompt 包在仓库外），且 R10.3 diff 不含 `prompts/`；我记录其指纹 `sha256=91356c7ef9469020e9c51be4946665b4d5cde64b7bbf3d36686dd9ca1800f01e`，3038 bytes，**未修改** | REUSED-VERIFIED |
| 隐藏 import 期副作用 | **无**：`sys.addaudithook` 全程监听，R10.3 冷导入包仅 **4 个事件，全部是源码/pycache 的 `open`**；**零 socket / 零 subprocess / 零 DB / 零网络** | NEWLY-EXECUTED |
|  secrets / 生产数据 | 新增 3 文件中**无**凭据、无 DSN、无生产数据、无个人数据。本报告亦不含任何凭据值 | NEWLY-EXECUTED |
| 工作树 == HEAD（产品路径） | ✓；暂存区为空；跑完聚焦测试后 `git status` 无变化 | NEWLY-EXECUTED |

**只读 prompt 包指纹（REUSED-VERIFIED，未修改）**：`QUALITY_GATES.md` 见上；`AUDIT_CROSSWALK.md` `f4fa7169…`（20561 B）；`TEST_STRATEGY.md` `5d2e5395…`；`ARCHITECTURE_TARGET.md` `371ad33a…`；`DEPENDENCY_MAP.md` `fc1b683e…`；`R10_Independent_Validation.md` `702e472f…`。

### 2.3 逐行审阅 `analysis/__init__.py`（NEWLY-EXECUTED）

66 行。第 1–19 行为**未改动的 docstring**。执行体顶层语句清单（AST 实测）：
`Expr(docstring)` → `ImportFrom(importlib, import_module)` → `Assign(_EXPORTS)` → `Assign(__all__)` → `Assign(_SUBMODULES)` → `FunctionDef(__getattr__)` → `FunctionDef(__dir__)`。

- **无 I/O、无网络、无 DB、无业务逻辑、无判定被搬到模块级**。模块级只有 3 个纯数据赋值。
- `_EXPORTS`：22 个名字 → 属主子模块名的**显式映射**（`research` / `aggregation` / `vintage`）。
- `_SUBMODULES = frozenset((*_EXPORTS.values(), "publication"))` = `{aggregation, publication, research, vintage}`，**恰好等于真实子模块集合**（我枚举 `analysis/` 目录核对）。
- `__getattr__`：先查 `_SUBMODULES`（返回子模块对象），再查 `_EXPORTS`（导入属主、取属性、**写入 `globals()` 缓存**、返回）；两者都不命中则 `raise AttributeError`。**有界**。
- `__dir__`：`sorted(set(globals()) | _SUBMODULES | _EXPORTS.keys())`。
- 第 21 行注释明确披露意图："Importing a child first initializes this package. Resolve conveniences only after initialization, so loading one kernel never pulls in its consumers."

**结论：这是一个纯粹的导出延迟化改造，没有移动任何决策或逻辑。**

---

## 3. 四版本 × 两口径依赖图（mandate 2）

### 3.1 主口径 VAR_A（`app/**.py` + `src/**.py`，`.pyi` 排除，别名展开，包感知）— NEWLY-EXECUTED

| 版本 | 模块数 | 直接边 (i) | 父包含边 (ii) | SCC (i) | SCC (ii) | 边(i) 排除TC | 边(ii) 排除TC | SCC(i) 排除TC | SCC(ii) 排除TC |
|---|---|---|---|---|---|---|---|---|---|
| BASE U16.7 | **96** | **274** | **445** | **1** | **7** | 274 | 445 | 1 | 7 |
| R09 | **114** | **385** | **598** | **2** | **8** | 383 | 592 | 2 | 8 |
| R10.1 | **114** | **384** | **598** | **1** | **8** | 382 | 592 | 1 | 8 |
| **R10.3** | **114** | **381** | **594** | **1** | **7** | 379 | 588 | 1 | 7 |

> **交叉验证（REPRODUCED）**：VAR_A 在 BASE / R09 / R10.1 三个校准点上**逐数字精确复现** `evidence/R10.2/independent-audit.md` 中 Agent A 的权威结果（96/274/445/1/7；114/385/598/2/8；114/384/598/1/8）。这是最强的方法论一致性证据：我的扫描器与上一轮独立审计**同一口径、同一实现语义**。

### 3.2 对照口径 VAR_B（仅 `src/`）— NEWLY-EXECUTED

| 版本 | 模块数 | 边 (i) | 边 (ii) | SCC (i) | SCC (ii) |
|---|---|---|---|---|---|
| BASE | 95 | 245 | 410 | 1 | 7 |
| R09 | 113 | 367 | 577 | 2 | 8 |
| R10.1 | 113 | 366 | 577 | 1 | 8 |
| **R10.3** | **113** | **363** | **573** | **1** | **7** |

### 3.3 与 Codex / Main 数字的差异**完全分解**（NEWLY-EXECUTED）

Codex 在 `evidence/R10.3/checks.md` 声明：U16.7 `95/227/392/1/7`；R09 `113/347/557/2/8`；R10.1 `113/346/557/1/8`；R10.3 `113/343/553/1/7`。

我枚举了 8 种规则组合，找到**唯一精确复现全部四个版本**的配置：
**`src-only` + `walk-all` + 不做别名展开 + 包感知** → `95/227/392`、`113/347/557`、`113/346/557`、**`113/343/553`** ✓ **EXACT MATCH**。

差异因此被**完全解释**，不是任何一方算错：

| 版本 | VAR_A(i) | = Codex(i) | + 入口扇出(i) | + 别名展开增量 |
|---|---|---|---|---|
| BASE | 274 | 227 | +29 | +18 |
| R09 | 385 | 347 | +18 | +20 |
| R10.1 | 384 | 346 | +18 | +20 |
| R10.3 | 381 | 343 | +18 | +20 |

| 版本 | VAR_A(ii) | = Codex(ii) | + 入口扇出(ii) | + 别名展开增量 |
|---|---|---|---|---|
| BASE | 445 | 392 | +35 | +18 |
| R09 | 598 | 557 | +21 | +20 |
| R10.1 | 598 | 557 | +21 | +20 |
| R10.3 | 594 | 553 | +21 | +20 |

> **关键裁定：在所有口径变体下（VAR_A / VAR_B / Codex 规则 / 含TC / 排除TC），SCC 结论完全一致。** 计数差异不影响任何验收判断。Codex 的 R10.3 数字 `113/343/553/1/7` 我**独立复现成功**（REPRODUCED），不是采信。

### 3.4 动态导入披露（NEWLY-EXECUTED，穷举）

**整个产品树（`src/` + `app/`）只有 2 处动态导入，均在 `analysis/__init__.py`**：

| 位置 | 语句 | 目标 |
|---|---|---|
| `src/macropulse/analysis/__init__.py:55` | `return import_module(f".{name}", __name__)` | `name ∈ _SUBMODULES` = 4 个真实子模块 |
| `src/macropulse/analysis/__init__.py:58` | `module = import_module(f".{_EXPORTS[name]}", __name__)` | `_EXPORTS[name] ∈ {research, aggregation, vintage}` |

配套：`:59 getattr(module, name)`、`:60 globals()[name] = value`。
**`analysis/` 内不存在 `__import__`、`eval`、`exec`、`sys.modules` 操作**（正则穷举确认）。

**若把它们计为边，是否会恢复环？——见 §6.3 反事实，答案是：口径 (i) 不会，口径 (ii) 会。我如实披露，不隐瞒。**

---

## 4. SCC 成员全集、边差、成员变化（mandate 3）

### 4.1 口径 (i) 的 SCC 成员全集（VAR_A）— NEWLY-EXECUTED

- **BASE**（1 个）：`{views, views.labels, views.regression}`
- **R09**（2 个）：`{views, views.labels, views.regression}` + **`{analysis, analysis.research}`**
- **R10.1**（1 个）：`{views, views.labels, views.regression}`
- **R10.3**（1 个）：`{views, views.labels, views.regression}`

排除 TYPE_CHECKING 后：**四个版本的 (i) 分量集合与含 TC 完全相同**（TC 边不参与 (i) 的环）。

### 4.2 口径 (ii) 的 SCC 成员全集（VAR_A，含 TC）— NEWLY-EXECUTED

**BASE（7 个）**
1. `{briefing, briefing.claims, briefing.generate, briefing.llm, briefing.prose, briefing.run}` (6)
2. `{connectors, connectors.fred, connectors.ilostat, connectors.persist, connectors.worldbank}` (5)
3. `{features, features.country_profile, features.overview_feature, features.releases_timeline, features.research_cases}` (5)
4. `{views, views.labels, views.pairing, views.regression}` (4)
5. `{case_study, case_study.china_health}` (2)
6. `{ops, ops.scheduler}` (2)
7. `{report, report.qa}` (2)

**R09 == R10.1（8 个）**：同上，但
- 第 3 项 `features` **扩为 6 员**：`{features, features.country_profile, features.overview_feature, features.registry, features.releases_timeline, features.research_cases}`（**+registry**）
- **新增第 8 项**：`{analysis, analysis.aggregation, analysis.research}` (3)

**R10.3（7 个）**
1. `{briefing, briefing.claims, briefing.generate, briefing.llm, briefing.prose, briefing.run}` (6)
2. `{features, features.country_profile, features.overview_feature, features.registry, features.releases_timeline, features.research_cases}` (6)
3. `{connectors, connectors.fred, connectors.ilostat, connectors.persist, connectors.worldbank}` (5)
4. `{views, views.labels, views.pairing, views.regression}` (4)
5. `{case_study, case_study.china_health}` (2)
6. `{ops, ops.scheduler}` (2)
7. `{report, report.qa}` (2)

→ **`analysis` 分量在 R10.3 彻底消失**；其余 6 个分量与 R09/R10.1 **逐成员字节级相同**。

### 4.3 排除 TYPE_CHECKING 后的口径 (ii)（VAR_A）— NEWLY-EXECUTED

- **`features.registry` 在四个版本中从未进入 SCC**（因为闭合边 `registry → features` 是 TC-only）。
- **R10.3 排除 TC 后的 SCC 划分与 BASE 排除 TC 后的划分 `==` 为 `True`**（7 个分量，成员逐一相同）。
- 口径 (i) 排除 TC 后同样与 BASE `==` `True`。

> **这是本次审计最有力的单条证据**：在剔除类型期依赖后，R10.3 的运行时强连通结构与基线**完全同构**——不多一个环，不多一个成员。

### 4.4 边差（VAR_A）— NEWLY-EXECUTED

**R10.1 → R10.3，口径 (i)：removed = 3，added = 0**
```
- analysis -> analysis.aggregation
- analysis -> analysis.research
- analysis -> analysis.vintage
```

**R10.1 → R10.3，口径 (ii)：removed = 4，added = 0**
```
- analysis -> macropulse
- analysis -> analysis.aggregation
- analysis -> analysis.research
- analysis -> analysis.vintage
```

**R09 → R10.1**：(i) removed = 1 / added = 0；**(ii) removed = 0 / added = 0**（REPRODUCED R10.2 Agent A 的"零口径(ii)效果"结论——这正是上一轮拒绝给 R10.1 加分的理由）。

**BASE → R10.3**：(i) removed = 29 / added = 136；(ii) removed = 33 / added = 182。（反映 U16.7→R10 的整体重构：`app/dashboard.py` 4072→425 行、入口扇出 29→18、新增 `ui/renderers/` 6 文件等。）

### 4.5 BASE → R10.3 的**成员**变化（计数相等 ≠ 成员相同）— NEWLY-EXECUTED

口径 (ii)，7 个分量 vs 7 个分量，**逐一比对成员集合**：

| 分量 | BASE 成员 | R10.3 成员 | 判定 |
|---|---|---|---|
| briefing | 6 员 | 6 员 | **IDENTICAL** |
| connectors | 5 员 | 5 员 | **IDENTICAL** |
| **features** | **5 员** | **6 员** | **GAINED `features.registry`** |
| views | 4 员 | 4 员 | **IDENTICAL** |
| case_study | 2 员 | 2 员 | **IDENTICAL** |
| ops | 2 员 | 2 员 | **IDENTICAL** |
| report | 2 员 | 2 员 | **IDENTICAL** |

- **没有任何分量丢失成员。**
- **唯一差异 = `features` 分量 gained `features.registry`**（+1 员）。
- **R10.3 没有新建任何多节点环，也没有扩张任何既有环**（R10.1→R10.3 added = 0）。该扩张发生在 **R05**，不是 R10.3（§5）。

### 4.6 `analysis` 分量"真消失"的双口径证明（NEWLY-EXECUTED）

R10.3 的 `analysis` 子图（口径 ii）实测边集：
```
analysis.aggregation -> macropulse / analysis / analysis.publication
analysis.research    -> macropulse / analysis / analysis.aggregation / analysis.vintage
                        / catalog / metrics / metrics.transforms
features.research_cases -> analysis / analysis.research
features.result         -> analysis / analysis.research
ui.renderers.overview   -> analysis / analysis.research
ui.renderers.research   -> analysis / analysis.research
views.annual_comparison -> analysis / analysis.aggregation
views.indexing          -> analysis / analysis.vintage
views.pairing           -> analysis / analysis.research
views.regression        -> analysis / analysis.research
views.replay            -> analysis / analysis.publication
```
**`analysis` 节点的出度 = 0（两种口径均为 0）。** 剩余含 `analysis` 的边全部是**入边**（子→父、消费者→包）。出度为 0 的节点在数学上**不可能属于任何非平凡 SCC**。
→ **口径 (i) 与口径 (ii) 下，`{analysis, analysis.aggregation, analysis.research, analysis.vintage, analysis.publication}` 均不构成环。证毕。**

**真实初始化行为佐证（NEWLY-EXECUTED，全新解释器，`PYTHONPATH` 钉住，断言 `macropulse.__file__` 前缀）**：

| 冷导入首个目标 | R10.3 加载的 analysis 子模块 | R10.1 / R09 |
|---|---|---|
| `macropulse.analysis`（仅包） | **`[]`** | 全部 4 个子模块 |
| `…analysis.aggregation` | `[aggregation, publication]`，**research 未加载** | 全部 4 个 |
| `…analysis.vintage` | `[vintage]` | 全部 4 个 |
| `…analysis.publication` | `[publication]` | 全部 4 个 |
| `…analysis.research` | 全部 4 个（research 真实依赖 vintage） | 全部 4 个 |

- `dir(package)` **不加载任何模块**；访问不存在的属性 → `AttributeError`，**不加载任何模块**。
- 包导入耗时 **0.000305 s / 109 个 `sys.modules`**，对比 R10.1 **0.024226 s / 127 个**（约 **79×** 更快，少 18 个模块）；仅导入 aggregation 内核时 116 vs 127 个模块。
- **内核隔离达成**：加载一个内核不再拉入其消费者。

---

## 5. `features.registry` 专项调查（mandate 4）— NEWLY-EXECUTED

### 5.1 溯源（`git log -S` + 逐提交 `git show` + 15 提交 bisect）

`git log -S "from macropulse.features.result import FeatureResult"` → **唯一命中**。

| 提交 | registry 是否在 SCC(ii) | SCC(ii) 总数 |
|---|---|---|
| BASE U16.7 `809d8ba` | **否** | 7 |
| R01 / R02 / R03 / R04 | **否** | 7 |
| **R05 `14901f6a60efd91540b2235e5d3a78f35409abcd`** | **是（首次）** | **8** |
| R05.1 / R06 / R07 / R08 / R08.1 / R09 / R10.1 | 是 | 8 |
| **R10.3** | 是（含TC）/ **否（排除TC）** | **7** |

- **最早引入边 = R05**。该提交 diff **+39 / −4**，新增了 `if TYPE_CHECKING:` 守卫（`registry.py:38-39`）与两个 `@runtime_checkable` Protocol。
- BASE 的 `registry.py` 只导入 `__future__`、`collections.abc.Callable`、`dataclasses.dataclass`——**没有任何 features 包内依赖**。
- **R05 同时创建了两个变化**：`features` 分量 5→6 员，**以及** `analysis` 分量首次出现（BASE 根本没有 `macropulse.analysis` 包——我枚举 BASE 模块集确认 `analysis` 相关模块数 = 0）。

> **对 Codex 声明的更正（P3，报告准确性）**：`checks.md` 称 "features component includes registry since at least R09"。该表述**技术上为真但严重低估了年龄**——真实起点是 **R05，早了五个单元**。同理，`analysis` SCC 也起源于 **R05 而非 R09**。这不影响 R10.3 的验收结论，但影响债务账龄与"是否本轮引入"的判断，必须更正。

### 5.2 是否仅类型期？（读实际守卫，NEWLY-EXECUTED）

`src/macropulse/features/registry.py`（141 行）：
```python
:33  from __future__ import annotations
:35  from dataclasses import dataclass
:36  from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable
:38  if TYPE_CHECKING:  # pragma: no cover - typing only; keeps the module light
:39      from macropulse.features.result import FeatureResult
:48      def __call__(self, ...) -> FeatureResult: ...
```
- `from __future__ import annotations`（PEP 563）使**所有注解成为字符串，永不求值**。`:48` 的 `-> FeatureResult` 是字符串。
- `@runtime_checkable` Protocol 的 `isinstance()` **只检查方法名是否存在，不检查签名/注解**，因此不会触发 `FeatureResult` 的求值或导入。
- **运行时真实导入 = `dataclasses` + `typing`，仅此二者。**

**裁定：`registry → features` 是 TYPE_CHECKING-only 边，不存在真实运行时初始化依赖。**
**我不会把它报成"已证实的运行时崩溃"。** 实测也证实：冷导入 `macropulse.features.registry` 不会因该边产生任何额外加载。

### 5.3 闭合边的另一侧是真实的

`src/macropulse/features/__init__.py` 是**急切初始化器**，导入全部 6 个子模块（`country_profile, overview_feature, registry, releases_timeline, research_cases, result`）。
→ `features → features.registry` 是**真实运行时边**；只有闭合边 `registry → features` 是 TC-only。
→ 因此含 TC 的口径 (ii) 会把它算成环成员，排除 TC 后它**从未**在环内（§4.3 实测）。

### 5.4 逐问回答

| 问题 | 结论 |
|---|---|
| 最早引入 commit | **R05 `14901f6a60efd91540b2235e5d3a78f35409abcd`** |
| 是否仅类型期 | **是**（`__future__.annotations` + `runtime_checkable` 语义双重保证） |
| 有无真实运行时初始化依赖 | **无** |
| 扩张既有 SCC 还是新建 | **扩张既有**（`features` 5→6 员），**未新建分量** |
| BASE 中是否已存在 | **否**（BASE 无此边、无此成员） |
| 是否违反 "No new cycle" | **就 R10.3 而言：不违反**（R10.3 added = 0，未引入任何新边）。就 R05 而言：它在含 TC 的口径 (ii) 下确实扩张了一个既有分量——这是**历史遗留**，不是本轮增量 |
| 是否阻断 CURRENT 发布范围 | **不阻断**。无运行时依赖、无崩溃路径、无初始化顺序问题；且 `QUALITY_GATES.md:7` 自身即承认"静态包边不等于已证实的崩溃" |
| 未来技术债与严重度 | **P3**（若门禁的边解析规则继续不被钉死，则升级为 **P2 治理**）。见 §10 新发现 A-5 |

> **平衡裁定**：我既不把 TC-only 边夸大为运行时崩溃，**也不因为"计数没变"就否认一次真实的分量扩张**。`features` 分量确实比 BASE 多了一员，这一事实被完整记录在 §4.5，并作为债务结转。

---

## 6. 指标 gaming / 惰性导入真实性裁定（mandate 5）

### 6.1 五类依赖的严格区分（NEWLY-EXECUTED）

| 类别 | 定义 | R10.3 `analysis` facade 的实测归属 |
|---|---|---|
| **(a) 静态模块图** | AST 中 `Import`/`ImportFrom` 语句 | **已消除**：initializer 内**零**相对/绝对子模块 import（新测试的 AST 守卫 + 我的独立 AST 枚举双重确认） |
| **(b) 包初始化期执行的 import** | `import macropulse.analysis` 时真实执行的导入 | **仅 `importlib`**。子模块加载数 = **0**（实测 `sys.modules`） |
| **(c) 首次公共属性访问的运行时依赖** | `p.aggregate_annual_rows` 触发 | **真实存在且已披露**：首次访问前 `[]`，访问后 `[aggregation, publication, research, vintage]` |
| **(d) 类型期依赖** | `TYPE_CHECKING` 守卫内 | facade 本身**无**；`registry.py:38-39` 有（§5） |
| **(e) 正常业务调用依赖** | 函数被调用时的依赖 | **不变**：`research → catalog / metrics / metrics.transforms / vintage` 全部保留 |

> **门禁语义对齐**：`QUALITY_GATES.md:7` 原文区分 "a static package edge, **not a proven crash**" 并要求 "**Test both cold import orders**"。这说明门禁关心的是 **(b) 初始化期**，而非把 (c)/(e) 机械等同于初始化环。**正常的按需访问依赖是被允许的**，我未将其判为违规。

### 6.2 真实性逐项审查（NEWLY-EXECUTED）

| 审查点 | 实测结果 | 判定 |
|---|---|---|
| 是否"空心转发"（hollow forwarding） | facade **不含任何业务逻辑**，22 个名字全部转发到**真实属主模块的同一对象**（`is` 身份检查 **22/22 True**，用权威 `_EXPORTS` 映射，非启发式） | **不是空心转发**——真实实现仍在原处，未搬空 |
| 是否把决策/逻辑藏到模块级 | 模块级只有 3 个纯数据赋值；`__getattr__` M=3、`__dir__` M=1；**无任何判定被移出函数** | **否** |
| 是否把依赖藏成字符串以规避门禁 | 依赖以**显式 `_EXPORTS` 字典 + `.pyi` 存根 + 第 21 行注释**三重披露；`_SUBMODULES` 恰等于真实子模块集 | **否——是披露而非隐藏**。但见 §6.4 的门禁盲点 |
| `.pyi` 排除是否正当 | 存根从不执行；`spec.origin` = `.py`；**删存根树行为完全一致** | **正当** |
| `__getattr__` 是否有界 | 拒绝 `os, sys, json, numpy, streamlit, importlib, macropulse.db.models, macropulse.api.main, "../evil", "aggregation.sub", "research.compute_pair_research", "", "AGGREGATION", "missing_export", __wrapped__, __deepcopy__, __setstate__` → **全部 AttributeError**；接受的名字只新增 analysis 子模块 + `catalog` + `metrics` + `metrics.transforms` | **有界，无任意模块穿透** |
| 是否吞掉 ImportError / AttributeError | 用 finder 阻断子模块加载：**ImportError 原样传播**（blocker fired，未被吞）；属主缺名：**AttributeError 原样传播** | **不吞异常** |
| 是否可能递归 / 暴露半初始化模块 | 自定义 `MetaPathFinder` 包装 `exec_module`，在"包体已执行完、import 尚未完成"窗口访问 facade：`children_right_after_body=[]`、`in_sys_modules=True`、`parent_attr_set=False`、**`access_ok=True`**、`final_identity=True` | **无递归、无半初始化失败** |
| `__all__` 与对象身份是否保持不变 | `__all__` **顺序与 R10.1 逐项相等 = True**（22 名）；存根 22 条 `ImportFrom`，名字集 == `__all__`，**属主不匹配 = NONE**，全部 `level == 1`、全部 `X as X`，存根 `__all__` 顺序 == R10.1，**存根内零可执行语句** | **完全保持** |
| dunder 压力 | `__getstate__` 等不触发加载；`copy.copy` 在**两个版本都** TypeError（**非回归**）；`dir()` 有序且去重 | **无回归** |
| monkeypatch 隔离 | 基线 1 行、值 **6.5**；模块级 patch 生效（1 次调用，结果同）；**facade 级 patch 不泄漏进内核**（0 次调用，结果同）；`kernel_alias_identity=True`；`facade_rebind_after_del=True` | **隔离保持** |
| import 期副作用 | audit hook：**4 事件，全部 `open` 源码/pycache**；零 socket/subprocess/DB/网络 | **干净** |

### 6.3 反事实：把动态目标当作**无条件静态边**（NEWLY-EXECUTED，如实披露）

| 口径 | 原边数 | +动态边 | 合计 | SCC 数 | `analysis` 环是否恢复 |
|---|---|---|---|---|---|
| **(i)** | 381 | +4 | **385** | **1** | **否** |
| **(ii)** | 594 | +5 | **599** | **8** | **是** → `{analysis, analysis.aggregation, analysis.research}` |

口径 (i) 不恢复的原因：`research.py:74/75/80` 直接点名子模块，故 (i) 下不存在 `research → analysis` 边。

**我的裁定（必须诚实说明代价）**：
1. 这第三种读法把**潜在可达性**与**初始化依赖**混为一谈。若采用它，则门禁**自己豁免**的 `views/__init__.py:25 → labels.py:38 → regression.py:34 → package` 链、以及**每一个** `TYPE_CHECKING` 导入都会被判为环——门禁文本明确不接受这种等同（"not a proven crash"）。
2. 该读法下"环"的存在**不预示任何真实故障**：实测冷导入包加载 0 个子模块，5 种冷顺序全部通过，无 ImportError、无半初始化窗口失败。
3. R10.3 采用的补救方案**正是** `evidence/R10.2/independent-audit.md` §4.3 中 Agent A **预先承诺**的闭合条件 **(b)**：「把 `analysis/__init__.py` 的重导出改为 PEP 562 `__getattr__` 惰性导出（保持 `__all__` 与对象身份不变），则两种口径下环都消失，且新测试应同时覆盖口径 (ii)」。实现与预先承诺**逐字吻合**，不是事后挑选有利口径。
4. **但治理层面的歧义只是被收窄，并未被形式化关闭**：`QUALITY_GATES.md` 仍未钉死边解析规则（该文件只读、字节恒等）。见 §10 新发现 A-5。

### 6.4 门禁工具盲点（NEWLY-EXECUTED）

`tests/test_import_boundaries.py` 的 `_roots_from_source` 只遍历 `Import` / `ImportFrom` 节点，**看不见字符串形式的 `import_module`**。因此既有的纯代码层边界守卫对**动态导入形式天然失明**。
- 本轮**未造成实际违规**：我穷举确认 facade 的动态目标严格限于 4 个真实子模块，且纯层禁用根（`streamlit/plotly/sqlalchemy/psycopg/httpx/fastapi/uvicorn/alembic/requests/socket/subprocess`）在 `analysis/`、`metrics/`、`lenses/`、`catalog.py`、`scope.py`、`features/registry.py`、`features/result.py` 中**违规 = NONE**。
- 新增的冷导入测试以**行为方式**覆盖了这个缺口（实测 `sys.modules`），但**静态守卫本身未升级**。→ P3，见 §10 A-6。

### 6.5 真实性总裁定

> **R10.3 的 PEP 562 改造是「真实的初始化依赖改善」，不是「指标 gaming」。**
> 依据：(1) 静态 SCC 证据——两种口径下环均消失，(ii) 下 8→7，删除 4 条边、新增 0 条；(2) 真实初始化行为证据——全新解释器实测包导入加载 **0** 个子模块、5 种冷顺序全通过、内核隔离达成、耗时降约 79×；(3) 无逻辑/决策搬移、依赖三重披露、`__getattr__` 有界、不吞异常、无递归/半初始化暴露、22 个对象身份与 `__all__` 顺序完全保持、存根从不执行。
> **静态证据与真实初始化证据两者齐备**，符合 mandate 5 的双重要求。
> **唯一保留意见**：第三种"潜在可达性"读法下 (ii) 仍为 8（§6.3），且门禁规则未钉死——这是**治理遗留**，不是实现造假。

---

## 7. 架构指标（四版本，mandate 6）— NEWLY-EXECUTED

### 7.1 主表（VAR_A = `app/` + `src/`，`.pyi` 排除）

| 指标 | BASE | R09 | R10.1 | **R10.3** | 门禁要求 |
|---|---|---|---|---|---|
| 产品物理行数 | 33154 | 37549 | 37549 | **37544**（−5） | 追踪 |
| 产品文件数 | 96 | 114 | 114 | **114** | 追踪 |
| 函数总数 | 664 | 761 | 761 | **763**（+2） | 追踪 |
| **M > 15 的函数数** | **41** | **53** | **53** | **53**（不变） | 任何新增需理由+直测 |
| Mc > 15 的函数数 | 38 | 50 | 50 | **50**（不变） | — |
| **峰值 M** | **77** | **109** | **109** | **109**（不变） | 追踪 |
| 峰值 Mc | 77 | 91 | 91 | **91** | — |
| **峰值嵌套控制深度** | **6** | **8** | **8** | **8**（不变） | >5 需理由 |
| 峰值函数跨度（行） | 325 | 753 | 753 | **753** | — |
| **`app/dashboard.py` 行数** | **4072** | **425** | **425** | **425** | 追踪 |
| dashboard 函数数 | 11 | 1 | 1 | **1** | — |
| dashboard M 总和 | 121 | 4 | 4 | **4** | — |
| dashboard 峰值 M | 55 | 4 | 4 | **4** | — |
| dashboard 峰值深度 | 5 | 1 | 1 | **1** | — |
| **入口扇出 (i) / (ii)** | **29 / 35** | **18 / 21** | **18 / 21** | **18 / 21** | 追踪 |
| 精确重复 AST 体 | 3 组 / 7 处 | 3 / 7 | 3 / 7 | **3 / 7** | 追踪 |
| 死代码启发式候选 | 1 | 1 | 1 | **1** | — |
| renderer 文件数 | 0 | 6 | 6 | **6** | — |
| `TAB_LABELS` 条目（职责数） | — | 6 | 6 | **6** | 追踪 |
| tests 行数 / 文件数 | 47745 / 87 | 61001 / 99 | 61023 / 99 | **61097 / 100**（+74 / +1） | — |
| scripts `.py` 行 / 文件 | 6419 / 23 | 6419 / 23 | 6419 / 23 | **6419 / 23** | — |
| scripts `.js` 行 / 文件 | 8187 / 3 | 8187 / 3 | 8195 / 3 | **8195 / 3** | — |
| alembic 行 / 文件 | 352 / 5 | 541 / 7 | 541 / 7 | **541 / 7** | — |
| `src/` `.pyi` 行 | 0 | 0 | 0 | **47** | — |
| `waitForTimeout` 静态等待点 | 111 | 111 | 110 | **110** | T3 遗留 |
| 运行时依赖 / dev / js / js-dev | 9 / 2 / 2 / 1 | 同 | 同 | **9 / 2 / 2 / 1** | — |
| 版本号 | 0.1.6 | 0.1.6 | 0.1.6 | **0.1.6** | — |
| numpy / pandas 是否声明 | **否** | 否 | 否 | **否** | N4 遗留 |

**含存根变体**：R10.3 产品物理行数 = **37591**（37544 + 47）。我采用**排除存根**的 37544 作为主指标（存根不执行），并披露另一读数。

### 7.2 峰值定位（NEWLY-EXECUTED）

- **峰值 M**：BASE = `src/macropulse/features/releases_timeline.py:454 build_timeline`（span 241, M 77, Mc 77, depth 3）；R09/R10.1/R10.3 = `src/macropulse/ui/renderers/overview.py:137 render_overview`（span 753, **M 109**, Mc 91, depth 6）。
- **峰值深度**：BASE = `src/macropulse/metrics/transforms.py:152 pct_change_series`（depth 6）；R09/R10.1/R10.3 = `src/macropulse/ui/renderers/comparison.py:139 render_comparison`（**depth 8**, M 90, Mc 86, span 706）。
- 次高：`ui/renderers/provenance.py:115 render_provenance`（M 80, Mc 70, depth 5, span 649）。

> **门禁合规裁定**：R10.3 **没有新增任何 M>15 函数**（53→53），**没有提高任何峰值**（M 109、深度 8、跨度 753 全部不变），**没有增加入口扇出**（18/21 不变）。新增的 2 个函数 `__getattr__`（M=3, Mc=3, depth=1, span=9）与 `__dir__`（M=1, Mc=1, depth=0, span=2）**远低于 15 阈值**，无需额外理由。
> **既有的 53 个 M>15 与 depth 8 是 R09 遗留**，其"理由 + 直测"文档**仍缺失**（§9 A2 遗留 OPEN）。R10.3 未恶化也未改善。

### 7.3 重复 AST 体 vs 语义重复（NEWLY-EXECUTED）

3 组 / 7 处，四个版本完全相同：
1. `connectors/bis.py:292 __init__`、`connectors/ilostat.py:110 __init__`、`connectors/worldbank.py:101 __init__`
2. `lenses/digital.py:109 __post_init__`、`lenses/payment.py:68 __post_init__`
3. `metrics/standardize.py:71 __post_init__`、`metrics/transforms.py:66 __post_init__`

**语义判定：全部为 dataclass 样板代码**（字段赋值 / 派生字段校验），**不是业务逻辑语义重复**。不构成"重复实现同一经济计算"的风险。**不建议为消除这 3 组而引入共享基类**——那会增加耦合，收益为负。

### 7.4 死代码启发式的误报说明（NEWLY-EXECUTED）

唯一候选：`src/macropulse/briefing/facts.py:53 _period_is_iso`。
**这是误报**：它被 `@field_validator` 装饰器以**字符串/引用方式**注册，Pydantic 在运行时调用它，因此 `Name`/`Attribute` 静态命中为 0 但**绝非死代码**。**不可删除。** 四版本同一候选，无变化。

### 7.5 职责与扇出（NEWLY-EXECUTED）

- `app/dashboard.py`：4072 → 425 行，11 → 1 个函数，M 总和 121 → 4，峰值深度 5 → 1。**入口已彻底薄化**（R09 完成，R10.3 保持）。
- `ui/navigation.py` `TAB_LABELS` = `("Overview","Country view","Comparison view","Research lab","Provenance view","AI briefing")` → **6 个职责入口**，四版本（R09 起）不变。
- `ui/renderers/` **6 个文件**，与 6 个 tab 一一对应。
- 入口扇出 (i) 18 / (ii) 21，R09→R10.3 **零增长**。
- `PROFILE_REGISTRY` 全树**恰好 1 次出现**：`app/dashboard.py:120`（**死赋值**，遗留）。

---

## 8. 四版本评分卡（mandate 6）

### 8.1 量规复用声明（REUSED-VERIFIED）

**完全沿用** `evidence/R10.2/independent-audit.md` §7 的量规，**不新造框架**：
- 刻度锚点（`AUDIT_CROSSWALK.md:131`）：**0 = 缺失；50 = 靠调用方自律；75 = 主路径已有明确约束；100 = 跨入口强制且有完整回归保护**。**±5 分以内不具实质意义。**
- **可维护性** = 4 项等权均值：模块边界 / 可读与复杂度 / 复用 / 测试可维护性
- **可扩展性** = 4 项等权均值：供应商适配 / 资产身份 / 研究引擎复用 / 界面扩展
- **总体架构** = 5 项等权均值：可维护性 / 可扩展性 / 研究完整性 / 运行防护 / 验证覆盖广度

**校准验证（NEWLY-EXECUTED）**：我用 `scorecard.py` 重算 BASE/R09/R10.1，**三个校准点的全部 9 个数字与 R10.2 权威值逐一相等**（69.75/63.75/63.00；82.25/77.50/78.75；82.50/78.125/79.375），`ALL CALIBRATION POINTS MATCH: True`。**量规未被偷换。**

### 8.2 分项评分与理由

| 分项 | BASE | R09 | R10.1 | **R10.3** | Δ | 理由 |
|---|---|---|---|---|---|---|
| **模块边界** | 55 | 80 | 80 | **85** | **+5** | **唯一有实质新证据的边界项**。两种口径下 `analysis` 环真实消除：(i) −3 边、(ii) −4 边、**added = 0**；SCC(ii) 8→7；`analysis` 出度 = 0；排除 TC 后 SCC 划分与 BASE **逐成员相同**；真实冷导入实测 0 子模块、内核隔离达成。这正是 R10.2 预先承诺的闭合条件 (b)。同时 E2 遗留（"修复未系统化"）经债务登记自己列出的另一分支「惰性化 facade」而闭合。**不给更高的理由**：豁免的 `views` SCC 仍在（`regression.py:60`）；`features/research_cases.py:56-66` 仍依赖 **9 个** views 子模块；`features` 分量仍含 TC-only 的 `registry`（相对 BASE 的真实 +1 员）；`comparison` 深度 8；**门禁边解析规则仍未钉死**；第三读法下 (ii) 仍为 8。按锚点语义，85 = 主路径有约束 + 反向验证的回归保护，但**未跨入口强制**（任何未来消费者仍可重新加入急切包级导入，无机制禁止）。**+5 恰在"±5 不具实质意义"的阈值上——真正的结论是定性的环消除，不是这 5 分。** |
| **可读与复杂度** | 45 | 55 | 55 | **55** | **0** | 产品行 −5（−0.013%，噪声级）；函数 +2（M=3 / M=1，均平凡）；**M>15 = 53 不变、峰值 M 109 不变、峰值深度 8 不变、跨度 753 不变、dashboard 425/4/1 不变、扇出 18/21 不变、克隆 3组/7处 不变**。**明确拒绝把"少了 5 行"当作可读性改善。** 另有轻微可读性**代价**：读者需查 `_EXPORTS` + `.pyi` 才知名字来源，不如显式 import 直观；与显式映射带来的清晰度相抵，净零。 |
| **复用** | 80 | 90 | 90 | **90** | **0** | 22 个对象身份全部保持（权威属主映射，`is` 检查 22/22 True）；`__all__` 顺序与 R10.1 逐项相等；monkeypatch 隔离保持（模块 patch 生效 1 次调用、facade patch 不泄漏 0 次调用）；内核别名身份 True；唯一内核未动；克隆 3组/7处 不变。`assembly.py:82-92` 的弱显示策略仍在（E4 遗留）。`annual_comparison.py:50` 的旧式拼写现在经惰性路径正确工作——但这已计入**模块边界**，**不重复计功**。 |
| **测试可维护性** | 75 | 85 | 87.5 | **88.75** | **+1.25** | **加分依据（反向验证，NEWLY-EXECUTED）**：新 `tests/test_analysis_imports.py`（+74 行 / +7 用例）在**完整性校验过的 R10.1 树**上产生 **6 failed / 1 passed**——4 个冷顺序 + 存根 parity + 静态守卫失败，`[research]` 通过。**证明它不是同义反复，能判别缺陷。** 它测量**真实运行时初始化**（`sys.modules`），即口径 (ii) 的语义内容，且在**全新解释器**中运行，独立于 pytest 自身的导入顺序。覆盖 5 种冷顺序 + `dir()`/缺失属性无副作用 + 存根/运行时 parity + initializer 静态守卫。我自己的 25 用例 × 3 版本探针矩阵 + 8 组顺序矩阵全通过。**不给更多的理由**：(a) `assert set(__all__) <= set(dir())` 由 `__dir__` 的构造**恒真**，是弱自洽断言；(b) `len(__all__) == 22` 硬编码魔数；(c) **没有任何测试计算父包含 SCC 图**——闭合条件 (b) 的第 2 半「新测试覆盖口径 (ii)」只在**行为层**满足，未在**图层**满足；(d) `_roots_from_source` 对字符串 `import_module` 失明（§6.4）；(e) 全部既有遗留不变（110 静态等待、64 行子串断言 / 19 文件、numpy/pandas 未声明、移动端诊断零覆盖、G1–G8）。**+1.25 = R10.1 哨兵 harness 所获 +2.5 的一半**，因为这是一次更窄但确经反向验证的新增。 |
| **供应商适配** | 65 | 90 | 90 | **90** | **0** | `connectors/` 未触及（blob 恒等）。无新证据。 |
| **资产身份** | 40 | 50 | 50 | **50** | **0** | `db/models.py` 未触及；仍为宏观单资产；合成模型仍在 `tests/`。**A6 OPEN**，属未来多资产范围。 |
| **研究引擎复用** | 80 | 90 | 90 | **90** | **0** | `research.py` / `aggregation.py` / `vintage.py` / `publication.py` **blob 恒等**（4 文件 diff 已证）。722 个聚焦 parity/pairing/regression/annual/replay/indexing/vintage 测试通过。无新证据。 |
| **界面扩展** | 67 | 85 | 87.5 | **87.5** | **0** | 无 UI 变更；renderers 未触及；`TAB_LABELS` 6 不变；`PROFILE_REGISTRY` 死赋值仍 1 处；**renderer 复杂度理由表在 `docs/` 中仍为 NONE**（A2 遗留）。 |
| **研究完整性** | 72 | 85 | 85 | **85** | **0** | `research.py` blob 恒等；722 聚焦绿。遗留未动：`replay.py:33-37` DAY 精度、`release == retrieval` 代理、`assembly.py:82-92`。 |
| **运行防护** | 75 | 85 | 85 | **85** | **0** | guard / llm / api 未触及。watchdog 延迟 + 无 reconcile worker 仍 OPEN。 |
| **验证覆盖广度** | 75 | 85 | 85 | **85** | **0** | **刻意保持不动（反通胀纪律）**。R10.2 不给此项加分的理由**全部仍然成立**：完整套件与浏览器 harness 由 Main 独占、我 **NOT-EXECUTED**；T3 110 不变；M2 宽松；移动端零覆盖；G1 未扩展。新增的初始化顺序覆盖**已在「测试可维护性」计功，不重复计入本项**。 |

### 8.3 汇总（NEWLY-EXECUTED，`scorecard.py` / `scorecard.json`）

| 版本 | **总体架构** | **可维护性** | **可扩展性** |
|---|---|---|---|
| BASE U16.7 | **69.75** | **63.75** | **63.00** |
| R09 | **82.25** | **77.50** | **78.75** |
| R10.1 | **82.50** | **78.125** | **79.375** |
| **R10.3** | **82.8125** | **79.6875** | **79.375** |

**Δ R10.1 → R10.3**：总体架构 **+0.3125**；可维护性 **+1.5625**；可扩展性 **0**。

算式：可维护性 = (85 + 55 + 90 + 88.75)/4 = 318.75/4 = **79.6875**；可扩展性 = (90 + 50 + 90 + 87.5)/4 = **79.375**；总体 = (79.6875 + 79.375 + 85 + 85 + 85)/5 = 414.0625/5 = **82.8125**。

### 8.4 反通胀声明（必读）

1. **85+ 是目标，不是强制门禁。** `QUALITY_GATES.md:8` 原文："…85+ each for architecture, maintainability and extensibility are **goals only**." R10.3 三项均 **< 85**（82.81 / 79.69 / 79.38），**目标未达成**，但这**不构成验收阻断**。
2. **不因单一架构修复而通胀。** 11 个分项中**只有 2 个**被移动（模块边界 +5、测试可维护性 +1.25），其余 **9 个全部原值结转**。总体架构仅 +0.3125。
3. **±5 分以内不具实质意义**（R10.2 量规）。因此 **+0.3125 的总体变化在统计上不可区分**；**+1.5625 的可维护性变化亦在噪声阈值内**。**真正的验收结论是定性的**：一个真实的初始化环在两种口径下被消除，并有真实解释器行为佐证。**分数不证明发布就绪。**
4. **未把按需访问依赖机械判为初始化环**（mandate 5 要求），也**未把 TC-only 边夸大为运行时崩溃**（mandate 4 要求）。
5. **未重复计功**：`annual_comparison.py:50` 的修复只计入模块边界；新测试覆盖只计入测试可维护性。

---

## 9. 既有发现结转（`evidence/R10.2/architecture.md` + `debt-register.md`）

### 9.1 R10.2 §4.3 闭合条件 — **条件 (b) 已满足（NEWLY-EXECUTED 验证）**

> 原文 (b)：「真正消除包边：把 `analysis/__init__.py` 的重导出改为 PEP 562 `__getattr__` 惰性导出（保持 `__all__` 与对象身份不变），则两种口径下环都消失，且新测试应同时覆盖口径 (ii)。」

| 子条件 | 实测 | 判定 |
|---|---|---|
| 改为 PEP 562 `__getattr__` 惰性导出 | ✓（`__getattr__` + `__dir__` + `importlib.import_module` + `_EXPORTS`） | **满足** |
| 保持 `__all__` 不变 | 顺序逐项相等 = True（22 名） | **满足** |
| 保持对象身份不变 | 22/22 `is` True | **满足** |
| 两种口径下环都消失 | (i) SCC 1（views，豁免）；(ii) SCC 7，analysis 分量消失；`analysis` 出度 0 | **满足** |
| 新测试覆盖口径 (ii) | **行为层满足**（全新解释器实测 `sys.modules`，5 冷顺序，反向验证 6 fail/1 pass）；**图层未满足**（无父包含 SCC 计算测试） | **部分满足 → P3 遗留 A-2** |

### 9.2 债务登记结转（REUSED-VERIFIED + NEWLY-EXECUTED 复核）

| ID | R10.2 状态 | R10.3 复核 | 判定 |
|---|---|---|---|
| **N6 / M6 / N-A1**（SCC 口径闭合，P0-治理） | OPEN，"唯一剩余验收阻断项"，推荐方案 (b) | **方案 (b) 已落地并经我独立双口径 + 真实初始化验证** | **技术层 CLOSED**；**治理层 PARTIAL**（门禁规则仍未钉死 → A-5） |
| **E2**（重导出拼写不统一） | PARTIAL，闭合路径「改为直接子模块导入**或惰性化 facade**」 | `views/annual_comparison.py:50 from macropulse.analysis import aggregation` **仍是旧式**，但**现已无害**（facade 惰性，身份验证 True）；它是**唯一**仍用包级形式的产品消费者，其余全部直接子模块导入 | **CLOSED（经另一分支）** |
| **T2**（新守卫只覆盖口径 (i)） | PARTIAL | 新冷导入测试以行为覆盖 (ii)，但**静态守卫仍只看 Import/ImportFrom**，且**无图级 (ii) SCC 测试** | **PARTIAL（收窄）** |
| **A2**（renderer 复杂度理由表缺失） | PARTIAL | `docs/` 25 个 md 中**提及 renderer 复杂度理由者 = NONE** | **OPEN，不变** |
| **A3**（features → views 依赖） | PARTIAL | `features/research_cases.py:56-66` 仍导入 6 个具名 views 子模块 + `:64 gdp_levels` + `:65 naming` + `:66 overview` = **9 个** | **OPEN，不变** |
| **A6**（多资产身份） | OPEN | `db/models.py` 未触及 | **OPEN，未来范围** |
| **E1 / E3 / E4** | OPEN / PARTIAL | `views/assembly.py:82-92 newest_by_period` 循环仍在（仅显示旗标）；`replay.py:33-37` DAY 精度、`release==retrieval` 代理未动 | **不变** |
| **T3**（110 静态等待） | OPEN | `waitForTimeout` = **110**，不变 | **OPEN** |
| **S1 / N1** | OPEN | 未触及 | **OPEN，未来范围** |
| **N4**（numpy/pandas 未声明） | OPEN | 声明 = False；产品导入 = **0**；测试导入 = `tests/test_briefing_lab.py:43 pandas`、`tests/test_regression.py:34 numpy` | **OPEN，不变** |
| **F8**（5 个历史 evidence 文件含明文凭据，P2） | OPEN，需人类授权脱敏 | **禁止触碰历史 evidence**，我未触碰、未复制、未在本报告中重现任何凭据值 | **OPEN，需人类授权** |
| **豁免 views 链** | 门禁明文豁免 | `views/regression.py:60 from macropulse.views import pairing`；`views/__init__.py:25` labels；`views/labels.py:38` regression — **链完整仍在** | **豁免，不变** |
| **PROFILE_REGISTRY 死赋值** | 1 处 | `app/dashboard.py:120`，**恰好 1 处** | **不变** |
| **纯层禁用根** | NONE | `analysis/ metrics/ lenses/ catalog.py scope.py features/registry.py features/result.py` 中 streamlit/plotly/sqlalchemy/psycopg/httpx/fastapi/uvicorn/alembic/requests/socket/subprocess **违规 = NONE** | **合规，不变** |

**R10.2 15-ID 矩阵结转**：VERIFIED 5（A1, A5, E2, T1, S2）→ **E2 现已 CLOSED， VERIFIED 6**；PARTIAL 7（A2, A3, A4, E3, E4, T2, S1）→ **T2 收窄但仍 PARTIAL**；OPEN 3（A6, E1, T3）→ **不变**。P1 剩余 4 项（A6/E1/S1/N1）**全部属未来范围**。

---

## 10. 新发现（mandate 7）

> 全部为 **NEWLY-EXECUTED**。**无 P0 / P1 新发现。** 所有新发现均**不阻断 CURRENT 发布范围**。

### A-1 · P3 · facade 属性删除后的语义变化（行为差异，非回归）
- **位置**：`src/macropulse/analysis/__init__.py:53-62`（`__getattr__` + `globals()[name] = value`）
- **复现**：全新解释器，`import macropulse.analysis as p; p.aggregate_annual_rows; del p.aggregate_annual_rows; p.aggregate_annual_rows`
  - **R10.1 / R09**：第二次访问 → **AttributeError**（急切导入的名字被永久移除）
  - **R10.3**：第二次访问 → **惰性重新解析，返回原对象**（`facade_rebind_after_del = True`）
- **影响**：可观察语义的小变化，方向是**自愈**。任何已测路径均无回归；`copy.copy` 的 TypeError 在**两版本都存在**（非新增）。
- **阻断性**：**不阻断 CURRENT**；对未来多资产生产亦无实质风险。
- **建议**：在 `docs/` 或 facade docstring 中记录该语义（无需改代码）。

### A-2 · P3 · 口径 (ii) 只有行为覆盖，无图级 SCC 回归保护
- **位置**：`tests/test_analysis_imports.py`（全文）；缺失项 = 无任何测试计算父包含 SCC
- **复现**：`grep -rn "parent\|ancestor\|scc\|tarjan" tests/test_analysis_imports.py` → 无命中；该文件只断言 `sys.modules` 子集与 AST initializer 形状。
- **影响**：R10.2 闭合条件 (b) 的第 2 半「新测试应同时覆盖口径 (ii)」在**行为层满足、图层未满足**。未来若有人重新引入急切包级导入，冷导入测试会失败（已反向验证），但**分量成员扩张**（如 `features.registry` 那类）不会被任何自动测试捕获。
- **阻断性**：**不阻断 CURRENT**（当前图已由我独立计算并记录）；属**未来回归保护缺口**。
- **建议**：把父包含 SCC 计算纳入一个离线脚本/测试（可复用我的 `scan.py`），钉住分量成员集而非仅计数。

### A-3 · P3 · 新测试中的弱断言与硬编码魔数
- **位置**：`tests/test_analysis_imports.py` — `assert set(package.__all__) <= set(dir(package))` 与 `assert len(package.__all__) == 22`
- **复现**：`__dir__` 定义为 `sorted(set(globals()) | _SUBMODULES | _EXPORTS.keys())`，而 `__all__ = list(_EXPORTS)`，故 `set(__all__) <= set(dir())` **由构造恒真**，除非 `__dir__` 自身损坏，否则不可能失败。`22` 为硬编码。
- **影响**：该子断言**判别力为零**；魔数在合法增删导出时会误报。其余断言（冷顺序、身份、存根 parity、静态守卫）**判别力已由反向验证证实**（6 fail / 1 pass）。
- **阻断性**：**不阻断**。
- **建议**：把恒真断言改为「`dir()` 不触发加载」（已有）+「`__all__` 与存根名字集相等」（已有，更强）；魔数改为从存根推导。

### A-4 · P3 · 构建后端下限低于保证 `.pyi` 自动入轮的版本
- **位置**：`pyproject.toml` `[build-system] requires = ["setuptools>=68"]`；依赖存根的新测试 `tests/test_analysis_imports.py::test_analysis_exports_match_type_stub`
- **证据**：我在审计 venv 中**无 setuptools**（`ModuleNotFoundError`）；在 `/opt/anaconda3/envs/macropulse/lib/python3.13/site-packages/setuptools`（**83.0.0**）读到 `command/build_py.py:25` `_IMPLICIT_DATA_FILES = ('*.pyi', 'py.typed')`，于 `:129` 作为 `extra_patterns` 使用 → **`.pyi` 会被自动纳入 wheel**。仓库内**无 `MANIFEST.in` / `setup.py` / `setup.cfg`** 可覆盖此行为。
- **风险**：声明下限 `>=68` **未钉住**保证该隐式包含的版本。若构建环境解析到旧 setuptools，存根可能不入轮，而新测试依赖存根存在。
- **标签**：**PARTIAL / NOT-EXECUTED** — 我**未构建 wheel**（安装面证明属 Main 的 G18）。上述为**源码级证据**，非安装面实证。
- **阻断性**：**不阻断 CURRENT**（源码树内测试已绿；Codex 声明离线 wheel 含存根，但我**未独立复现该 wheel**）。
- **建议**：Main 在 G18 中实测 wheel 内容；或把下限提到确保隐式包含的版本。

### A-5 · P3（若门禁规则持续不钉死则升 P2 治理）· 边解析规则仍未在门禁中形式化
- **位置**：`/Users/henryliu/Developer/macro-pulse/prompts/MacroPulse_Refactor/QUALITY_GATES.md:7`（**只读，字节恒等**，sha256 `91356c7e…`）
- **复现**：门禁要求"Track import edges and SCCs. No new cycle"，但**未定义**：(a) 是否含 `app/`；(b) 是否做别名展开；(c) 相对导入是否包感知；(d) **动态/字符串导入目标是否计为边**；(e) TYPE_CHECKING 边是否计入。我实测 8 种规则组合，边数从 343 到 385 不等（§3.3），**第三读法下 (ii) 的 SCC 为 8 而非 7**（§6.3）。
- **影响**：**所有 SCC 结论在各变体下一致**，故本轮**不影响验收**；但"计数"本身不可跨代理直接比较，未来仍可能因口径选择产生争议。`features.registry` 的 TC-only 成员身份正是此歧义的产物。
- **阻断性**：**不阻断 CURRENT**（技术层环已真实消除，且有真实初始化证据）。**治理层歧义被收窄，未被形式化关闭。**
- **建议**：需**人类授权**修改只读门禁，钉死单一边解析规则（推荐：包感知 + 父包含 + 排除 TC 作为"运行时初始化环"判据，另列含 TC 的"静态可达环"作为信息项；动态目标按属性门控计，不作无条件边）。**我未修改该文件。**

### A-6 · P3 · 纯层边界守卫对字符串动态导入失明
- **位置**：`tests/test_import_boundaries.py` `_roots_from_source`（只遍历 `Import` / `ImportFrom`）
- **复现**：向纯层模块加入 `importlib.import_module("streamlit")`，该守卫**不会失败**（AST 中无 Import/ImportFrom 节点）。
- **影响**：R10.3 把 facade 依赖改成了字符串形式，**恰好落在这个盲点里**。本轮**无实际违规**（我穷举确认动态目标仅限 4 个真实子模块，纯层禁用根违规 = NONE），且新冷导入测试以行为方式覆盖了该缺口。但**静态守卫本身未升级**，未来恶意/误用的字符串导入可规避它。
- **阻断性**：**不阻断 CURRENT**。
- **建议**：扩展 `_roots_from_source` 以识别 `import_module(...)` / `__import__(...)` 的字面量与可解析 f-string 目标。

### A-7 · P3 · 实现方报告溯源准确性
- **位置**：`evidence/R10.3/checks.md`（"features component includes registry since at least R09"）
- **复现**：`git log -S "from macropulse.features.result import FeatureResult"` → 唯一命中 **R05 `14901f6a60efd91540b2235e5d3a78f35409abcd`**；15 提交 bisect 确认 BASE/R01–R04 均无此成员。`analysis` 分量同样起源于 **R05**（BASE 无 `macropulse.analysis` 包）。
- **影响**：表述技术上为真但**低估账龄五个单元**，可能误导"是否本轮引入"的判断。**不影响 R10.3 验收结论。**
- **阻断性**：**不阻断**。
- **建议**：在最终报告中更正为 R05。**我未修改该历史证据文件**（禁止触碰）。

---

## 11. 阻断项裁定（mandate 7）

### 11.1 "No new cycle" 阻断项是否在两种口径下闭合？

> ## **裁定：是。R10.3 在口径 (i) 与口径 (ii) 下均闭合了 "No new cycle" 阻断项。**

**依据（全部 NEWLY-EXECUTED，非采信）：**

1. **边层**：R10.1 → R10.3，口径 (i) **removed 3 / added 0**；口径 (ii) **removed 4 / added 0**。**零新增边** ⇒ **R10.3 未引入任何新环，也未扩张任何既有环**。
2. **分量层**：SCC(i) **1 → 1**（仅门禁明文豁免的 `views` 链）；SCC(ii) **8 → 7**，`{analysis, analysis.aggregation, analysis.research}` **分量消失**，其余 6 个分量**逐成员字节级相同**。
3. **结构层**：R10.3 的 `analysis` 节点**出度 = 0（两口径）**，数学上不可能属于任何非平凡 SCC。`{analysis, aggregation, research, vintage, publication}` 五模块集合在**两口径下均无环**。
4. **基线对齐**：**排除 TYPE_CHECKING 后，R10.3 的 SCC 划分与 BASE 逐成员完全相同（`==` True，两口径）**。含 TC 时相对 BASE 的唯一差异是 `features` 分量 **+`features.registry`**，该边为 **TC-only、起源于 R05、无运行时初始化依赖、不阻断 CURRENT**（§5）。
5. **真实初始化层**：全新解释器实测——包冷导入加载 **0** 个子模块（R10.1 为 4）；5 种冷顺序全部通过；`dir()`/缺失属性不触发加载；内核隔离达成（aggregation-only 116 vs 127 模块）；包导入耗时降约 **79×**；audit hook **零 socket/subprocess/DB/网络**；无递归、无半初始化窗口失败；ImportError/AttributeError 原样传播。
6. **测试判别力**：新测试在完整性校验过的 R10.1 树上 **6 failed / 1 passed**（反向验证成功，非同义反复）；在 R10.3 树与仓库候选上均 **16 passed**；更广聚焦子集 **722 passed / 5 skipped**（DB 守卫 fail-closed 跳过）。
7. **口径稳健性**：在 **VAR_A / VAR_B / Codex 规则 / 含TC / 排除TC** 全部变体下，**SCC 结论一致**。Codex 的 `113/343/553/1/7` 我**独立精确复现**。
8. **真实性**：**非指标 gaming**（§6.5）——无逻辑搬移、依赖三重披露、`__getattr__` 有界、不吞异常、22 身份与 `__all__` 顺序完全保持、存根从不执行且删除后行为一致。

### 11.2 残留风险（如实列出，不淡化）

| 风险 | 严重度 | 是否阻断 CURRENT |
|---|---|---|
| 第三读法（动态目标计为无条件边）下口径 (ii) SCC = **8**，`analysis` 环"恢复" | **P3**（治理歧义，非真实故障） | **否**——该读法与门禁自身文本冲突，且无任何真实故障路径；已完整披露（§6.3） |
| 门禁边解析规则未钉死（只读，需人类授权） | **P3 → P2 治理**（若持续不钉死） | **否**（技术层已闭合；治理层 PARTIAL） |
| `features` 分量含 TC-only 的 `registry`（相对 BASE +1 员，R05 遗留） | **P3** | **否**——无运行时依赖 |
| 口径 (ii) 无图级 SCC 回归测试（A-2） | **P3** | **否** |
| 纯层静态守卫对字符串导入失明（A-6） | **P3** | **否**（本轮无违规，行为测试已覆盖） |
| `.pyi` 入轮依赖未钉住的 setuptools 下限（A-4） | **P3** | **否**（wheel 实测属 Main G18，我 NOT-EXECUTED） |
| 豁免 `views` SCC、A2/A3/A6/E1/E3/E4/T3/N4/F8 等既有遗留 | 沿用 R10.2 定级 | **否**（全部属未来范围或需人类授权） |
| 完整套件 / 浏览器 harness / wheel 安装面 | — | **由 Main 独占执行；我 NOT-EXECUTED，不代为背书** |

### 11.3 对未来多资产生产的影响

- **A6（资产身份）** 仍 OPEN：`db/models.py` 未触及，仍为宏观单资产，合成模型仍在 `tests/`。**这是未来多资产生产的真实前置工作**，R10.3 未推进也未恶化。
- **A3**（`features/research_cases.py` → 9 个 views 子模块）与 **A2**（renderer 复杂度理由缺失，峰值 M 109 / 深度 8）在多资产扩展时会放大耦合与改动成本。**P1，未来范围。**
- **A-2 / A-6** 的回归保护缺口在多资产、多团队并行改动时风险上升（成员扩张与字符串导入都不被自动捕获）。**建议在未来单元优先补齐。**
- **A-5** 若不在人类授权下钉死门禁规则，未来每轮都会重复口径争议。**治理债，建议优先处理。**

### 11.4 最终结论

> **R10.3 的产品增量（1 个文件，`analysis/__init__.py`）是一次真实、有界、已披露、经反向验证的初始化依赖改善。它在两种口径下消除了 `analysis` 包环，未新增任何依赖边，未删除或弱化任何既有测试，未触碰 schema/migration/配置/浏览器 harness/依赖扫描器/质量门文档/历史证据，无隐藏 import 期副作用，无凭据或生产数据。**
> **"No new cycle" 阻断项：CLOSED（技术层，双口径）。**
> **残留为治理层与回归保护层缺口（A-2 / A-4 / A-5 / A-6 / A-7，全部 P3），以及 R10.2 已结转的未来范围债务。无 P0 / P1 新发现。**
> **评分：总体架构 82.8125 / 可维护性 79.6875 / 可扩展性 79.375。三项均低于 85 目标；按 `QUALITY_GATES.md:8`，85+ 仅为目标，不构成门禁，故不阻断。**
> **完整套件、浏览器 harness、wheel 安装面由 Main 独占执行一次；本审计不代为背书。**

---

## 12. 证据清单、标签与可复现脚本（绝对路径）

**私有 scratch 根目录**：`/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.4/agentA/`
**解释器**：`/Users/henryliu/venvs/mp-dev/bin/python`
**仓库内唯一写入**：`/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.4/independent-audit.md`（本文件）

### 12.1 脚本（全部由我用 Write 工具创建；沙箱拒绝 heredoc / 多行 `python -c`）

| 绝对路径 | 作用 | 产物 |
|---|---|---|
| `…/agentA/scan.py` | 独立扫描器：Git 对象取源、blob SHA-1 校验、模块发现、AST、包感知相对导入、别名展开、两口径解析、迭代 Tarjan、TC 识别、动态导入枚举、全部复杂度指标 | `graph_{A,B}_{BASE,R09,R10.1,R10.3}.json`、`summary.json` |
| `…/agentA/detail.py` | 11 节明细：边差、SCC 成员差、analysis 子图、环见证路径 | `detail.txt`（1176 行） |
| `…/agentA/provenance.py` | `features.registry` 15 提交 bisect 溯源 | `provenance.txt`、`provenance.json` |
| `…/agentA/integrity.py` | 9 节完整性：SHA-256、scripts 字节比对、测试增删、配置恒等、历史 evidence mtime | `integrity.txt`、`integrity.json` |
| `…/agentA/materialize.py` | 从 Git 对象物化 5 棵历史树 + 完整性校验 | `materialize.json`、`tree-BASE`(183 文件)、`tree-R09`(213)、`tree-R10.1`(213)、`tree-R10.3`(215)、`tree-R05`(195)；全部 `integrity_failures NONE` |
| `…/agentA/probe.py` + `runprobes.py` | 25 用例 × R10.3/R10.1/R09 真实解释器探针 | `probes.json`、`probes.txt` |
| `…/agentA/probe2.py` + `runprobes2.py` | 修正版探针（MetaPathFinder 半初始化窗口、blocker/applicable 旗标、正确签名）；构造删存根树 | `probes2.json`、`probes2.txt`、`tree-R10.3-nostub` |
| `…/agentA/probe3.py` | **权威 `_EXPORTS` 属主映射**的 22 身份检查（修正首匹配启发式伪影） | `probe3-nostub.json` |
| `…/agentA/counterfactual.py` | A–G 节：动态导入穷举 + 两种反事实计数 | `counterfactual.txt` |
| `…/agentA/variants.py` | 8 种规则组合对账 Codex/Main + 其余规模指标 | `variants.txt`、`extra_metrics.json` |
| `…/agentA/fixmetrics.py` | 修正 `tomllib` 依赖计数（`psycopg[binary]` 正则陷阱）与 `TAB_LABELS`（AnnAssign+Tuple） | `fixed_metrics.json` |
| `…/agentA/carryforward.py` | R10.2 遗留逐条复核 + 纯层禁用根 + 字符串导入面 | `carryforward.txt` |
| `…/agentA/scorecard.py` | **量规复用 + 三校准点验证 + R10.3 评分** | `scorecard.json` |
| `…/agentA/pytest-r101.ini`、`pytest-r103.ini` | 私有 pytest 配置，`pythonpath` 钉住 respective tree 的 `src`，`addopts = -p no:cacheprovider` | — |

### 12.2 证据标签汇总

| 证据项 | 标签 |
|---|---|
| 四版本 × 两口径 × 两 TC 处理的模块/边/SCC 计算（VAR_A、VAR_B） | **NEWLY-EXECUTED** |
| VAR_A 在 BASE/R09/R10.1 复现 R10.2 Agent A 权威数字 | **REPRODUCED** |
| Codex/Main `95/227/392`、`113/347/557`、`113/346/557`、`113/343/553` 的规则反推与精确复现 | **REPRODUCED** |
| SCC 成员全集、边差、BASE→R10.3 成员比对、`analysis` 出度 0 | **NEWLY-EXECUTED** |
| `features.registry` R05 溯源（`git log -S` + 15 提交 bisect） | **NEWLY-EXECUTED** |
| `registry.py` TC 守卫与 `__future__.annotations` 语义审读 | **NEWLY-EXECUTED** |
| 真实冷导入 / 内核隔离 / 有界 `__getattr__` / 异常传播 / 半初始化窗口 / audit 副作用 / 计时 / 22 身份 / `__all__` 顺序 / monkeypatch 隔离 / dunder 压力 | **NEWLY-EXECUTED** |
| 删存根反事实树行为一致性 | **NEWLY-EXECUTED** |
| 动态导入穷举 + 两种反事实计数（(i) 385/SCC 1；(ii) 599/SCC 8） | **NEWLY-EXECUTED** |
| 三文件 SHA-256（git == worktree == checks.md） | **NEWLY-EXECUTED** |
| scripts 26 文件字节恒等、无测试删除/弱化、配置/schema/migration/app 恒等、历史 evidence mtime 早于提交 | **NEWLY-EXECUTED** |
| 全部四版本复杂度/规模/职责/扇出/克隆/死代码指标 | **NEWLY-EXECUTED** |
| 新测试反向验证（R10.1 树 6 failed / 1 passed） | **NEWLY-EXECUTED** |
| 聚焦测试：R10.3 树 16 passed；仓库候选 16 passed；广聚焦 722 passed / 5 skipped | **NEWLY-EXECUTED** |
| R10.2 量规三校准点（9 个数字）逐一相等 | **REPRODUCED** |
| R10.2 分项分数、债务登记 15-ID 矩阵、闭合条件 (b) 原文 | **REUSED-VERIFIED** |
| 只读 prompt 包 6 文件指纹（未修改） | **REUSED-VERIFIED** |
| setuptools 83.0.0 `_IMPLICIT_DATA_FILES` 源码级证据 | **PARTIAL**（源码已读，wheel 未构建） |
| **构建 wheel 并验证 `.pyi` 入轮（安装面）** | **NOT-EXECUTED**（Main G18） |
| **完整 pytest 套件** | **NOT-EXECUTED**（Main 独占，运行一次） |
| **浏览器 harness（25 sessions / 239 steps）** | **NOT-EXECUTED**（Main 独占，运行一次） |
| Codex 声明的 206 聚焦测试 / 3378 全套通过 / 1212.01 s 浏览器 | **NOT-EXECUTED by me**（不采信为证据；我只复现了自己的聚焦子集） |
| Agent B 的 `reproduction.md` | **NOT-READ**（独立性要求；形成本报告全部结论前未读取） |

### 12.3 复现指引（人类可重跑）

```
# 1. 图与指标（四版本 × 两口径 × 两 TC 处理）
/Users/henryliu/venvs/mp-dev/bin/python /Users/henryliu/.macropulse/refactor/refactor-20261217/R10.4/agentA/scan.py
# 2. 明细 / 边差 / SCC 成员
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/detail.py
# 3. registry 溯源
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/provenance.py
# 4. 完整性
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/integrity.py
# 5. 物化历史树（Git 对象，含 SHA-1 校验）
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/materialize.py
# 6. 真实解释器探针（需先物化）
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/runprobes.py
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/runprobes2.py
# 7. 反事实 / 口径对账 / 修正指标 / 遗留结转
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/counterfactual.py
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/variants.py
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/fixmetrics.py
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/carryforward.py
# 8. 评分卡（含三校准点断言）
/Users/henryliu/venvs/mp-dev/bin/python …/agentA/scorecard.py
```
（`…` = `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.4/agentA`。所有脚本只读仓库，只写 scratch。）

**聚焦测试复现（不跑全套、不跑浏览器）**：
```
PYTHONDONTWRITEBYTECODE=1 /Users/henryliu/venvs/mp-dev/bin/python -m pytest \
  -c …/agentA/pytest-r103.ini --rootdir=…/tree-R10.3 \
  …/tree-R10.3/tests/test_analysis_imports.py …/tree-R10.3/tests/test_import_boundaries.py
```
**反向验证**：把 `tree-R10.3/tests/test_analysis_imports.py` 复制到 `tree-R10.1/tests/`，用 `pytest-r101.ini` + `--rootdir=tree-R10.1` 运行 → 预期 **6 failed / 1 passed**。
（运行时三个 DB 守卫环境变量 `MACROPULSE_TEST_DB_URL` / `MACROPULSE_REFACTOR_ADMIN_URL` / `MACROPULSE_REFACTOR_PROVISIONING` **全部缺失** → fail-closed 跳过，**不连接任何数据库**。）

### 12.4 脱敏声明

本报告**不含**任何凭据值、`*_URL` 环境变量值、DSN、原始载荷、个人数据。进程仅以别名/端口/cwd 标识（:8000 / pid 10402，**未发送任何信号**）。历史 evidence 中的明文凭据（F8）**未复制、未重现**，仍需人类授权的脱敏 pass。

---

*Agent A — Dependency Architecture Auditor · R10.4 INDEPENDENT final acceptance · 2026-12-18*
*候选 `abf0234d99b80f9d78e82e501faad758ba366822` · 本文件为仓库内唯一写入*
