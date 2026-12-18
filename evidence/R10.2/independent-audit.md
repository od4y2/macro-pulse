# R10.2 · Agent A 独立架构与修复审计报告

> **本文件是 Agent A 在 R10.2 的唯一仓库写入。** 除此之外本人对仓库全程只读。
> 全部度量由本人本轮从 Git 对象与源码独立重算；凡引用他人数字，均标注来源与本人复核结果。
> 实现者（Codex）的 `evidence/R10.1/checks.md` 仅作为**待检验主张**读取，其数字**未被采纳为本人证据**。

---

## 0. 身份、授权与溯源

| 项 | 值 |
|---|---|
| 角色 | Agent A — Independent Architecture & Repair Auditor（R10.2） |
| 独立性 | 本人**未实现**本次验收范围内任何代码、测试、迁移、配置或证据；与 R10.1 实现者（Codex）无共享会话结论 |
| RUN / UNIT | `refactor-20261217` / `R10.2` |
| 工作树（cwd） | `/Users/henryliu/Developer/macro-pulse-refactor-20261217` |
| 分支 | `codex/macropulse-refactor-20261217`（本地 HEAD；未 push、未 tag —— 预期且已授权） |
| BASE (U16.7) | `809d8ba369dbc51396affc506c9e72c962c2954a` |
| R09（远端锚点） | `d6442a8469857ad7512720be4a4b0ceb2b410ac8`；annotated tag 对象 `085bf9b730c3d2a34e1200a9193da944a3908536`，peeled `d6442a84…` |
| R10.1 候选 = HEAD | `b2420af9f9d4b0c7534d104b686c929851e8b403`；**本人复核 `git rev-parse HEAD^` = `d6442a84…`**（REPRODUCED） |
| 解释器 | `~/venvs/mp-dev/bin/python`（3.13.14）；`node v24.18.0` |
| 开始 / 结束 (UTC) | 2026-12-18T06:35:09Z / 2026-12-18T07:02:10Z（`date -u` 实测，见 §11） |
| 私有草稿区 | `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.2/A/`（仓库外） |

**授权边界遵守声明（REPRODUCED，逐项自查）**

- 未执行任何 `git add/commit/tag/push/checkout/stash/reset/restore` 或改 ref 命令；仅用 `log/show/diff/ls-tree/cat-file/rev-parse/status/tag -l`。
- 未创建/写入/删除任何数据库；未启动/停止任何服务；未触碰两个外部用户服务（本机回环 :8000 / pid 10402 与 :8001 / pid 88335；地址按脱敏要求略）。
- 未运行完整 pytest 套件，未运行浏览器 harness（二者为 Main 单飞门禁）。仅运行**聚焦**测试，且三个守卫环境变量全部缺失（本人实测 `MACROPULSE_TEST_DB_URL` / `MACROPULSE_REFACTOR_ADMIN_URL` / `MACROPULSE_REFACTOR_PROVISIONING` 均 absent），DB 用例 fail-closed 跳过。
- 零网络出口、零真实 API key、零付费模型调用。
- 未嵌套委派（未调用 Agent / Workflow 工具）。
- 仓库写入仅本文件；所有草稿（含从 Git 对象物化的 BASE/R09 临时包树、合成反例树、JS 探针）均在私有草稿区。
- 运行 pytest 时设 `PYTHONDONTWRITEBYTECODE=1` 与 `-p no:cacheprovider`，避免在仓库内生成 `__pycache__` / `.pytest_cache`。运行后 `git status --porcelain -- src app tests scripts migrations pyproject.toml` 为空（REPRODUCED）。
- 未改写任何历史证据（`evidence/R10/`、`evidence/R10.1/`、`evidence/U*/`、`evidence/R0*/` 只读）。
- 全文脱敏：无连接串、无口令、无 token、无完整主机名；主机仅以 `host_tail`（≤12 字符）或"合成占位"表述。

**editable-install 陷阱处置（REPRODUCED）**：本人每一次 Python 调用均显式 `PYTHONPATH=<目标>/src`，并在子进程内断言 `macropulse.__file__` 前缀。实测解析路径：

- HEAD 探针 → `/Users/henryliu/Developer/macro-pulse-refactor-20261217/src/macropulse/__init__.py`
- R09 探针 → `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.2/A/tree-R09/src/macropulse/__init__.py`
- BASE 探针 → `…/R10.2/A/tree-BASE/src/macropulse/__init__.py`

三者均**不**落在原仓库 `/Users/henryliu/Developer/macro-pulse/src`。另：Main 本轮告知 installed distribution 为 `macropulse 0.1.5`（stale path-`.pth` 指向原仓库），而候选 `pyproject.toml:7` 与 `__init__.py` 均为 `0.1.6`；本人独立复核 `pyproject.toml` 确为 `version="0.1.6"`（REPRODUCED），版本 skew 作为**已测事实**引用（安装面证明由 Main 的 G18 拥有，本人 NOT-EXECUTED）。

---

## 1. 方法与显式声明口径

**本人独立实现**的扫描器：`…/R10.2/A/scan.py`（本轮新写，非复用 Main 的 `r10_arch_metrics.py`）。三个 SHA 走**同一份代码、同一口径**，无任何按点调整。

数据来源：`git ls-tree -r <sha>` + **单次** `git cat-file --batch`（全部字节来自 Git 对象，不依赖工作树）。

> **本人扫描器自查发现并修复的一个缺陷（NEWLY-EXECUTED，透明披露）**：初版以 `blob_sha -> path` 建映射，而**空文件共享同一 blob**（`e69de29…`），导致 `src/macropulse/api/__init__.py` 被吞掉，BASE/R09 模块数少 1（95/113）。改为 `blob_sha -> [paths]` 后得 96/114/114，与 Main 精确一致。**下文所有数字均为修复后的重跑结果。**

### 1.1 构图口径（三点完全一致）

- **production 模块集** = `app/**.py` + `src/**.py`；`src/` 前缀剥离；`__init__.py` → 包名。
- **边**：对每个 production 模块做 `ast.walk`（**含函数级 / 类级导入**）。
  - `ast.Import` → 每个 `alias.name`。
  - `ast.ImportFrom` → 由 `node.level` 解析绝对 base，**包感知**：包模块 level=1 的 base 是**包自身**；普通模块 level=1 的 base 是其**所属包**。再对每个 alias 追加 `base.<alias>`（子模块重导出）。
  - 目标与 production 模块集求交；fan-out 去重；自环丢弃。
- **口径 (i) deepest（最深模块解析）**：每个目标取**存在于模块集的最长 dotted 前缀**，产生**一条**边。
- **口径 (ii) parent-inclusive（父包 inclusive）**：每个目标取**所有**存在于模块集的 dotted 前缀，即**真实运行时导入链**（`import a.b.c` 在运行时确实会初始化 `a` 与 `a.b`）。
- **SCC**：Tarjan（本人实现为**迭代式**，避免递归深度问题），仅计非平凡分量（`len>1` 或自环）。

> **与 Main 扫描器的口径差异（显式声明，非静默调整）**
> 1. Main 的 `edges_of` 对 `from pkg import sub` 产生**包 + 子模块两条边**，但对 `import pkg.sub` 只产生**最深一条边** —— 这是一个**混合口径**，正是 R10.1 "SCC 消失" 的机制来源（见 §4）。
> 2. Main 的相对导入 base 计算 `base = pkg if ispkg else pkg`（`ispkg` 计算后**未使用**），对**包 `__init__.py` 内的 level=1 相对导入**会解析错一层。本人实现为包感知。本轮该差异未改变 SCC 结论（views 包用绝对导入），但属 Main 扫描器的潜在缺陷。
> 3. Main 的 `max_func_metric` 取 `spans.sort(reverse=True)` 后的 `spans[0][1]`，即**最长函数的 metric**，不是最大 metric。其 BASE 输出 `max_func_metric: 1`（`chrome_css.dashboard_css`，span 325 / metric 1）与**同一 JSON 内** `top5_by_metric` 首项 `77` 自相矛盾。本人独立测得 BASE 最大函数 metric = **77**（`features/releases_timeline.py:454 build_timeline`），**支持 R10 Agent A 的 77，否定 Main JSON 的该字段**。（NEWLY-EXECUTED）

### 1.2 复杂度与其余度量口径

- **metric `M(f)`** = `1 + 函数整个子树内决策节点数`，节点集 = `If, IfExp, For, AsyncFor, While, Try, TryStar, ExceptHandler, With, AsyncWith, Match, match_case, comprehension`，再加每个 `BoolOp` 的 `len(values)-1`。嵌套 def **既单独计量、也计入外层**（whole-span 约定）。**定义与 Main 相同，实现为本人独立代码。**
- **经典 McCabe 变体 `Mc(f)`** = `1 + If + IfExp + For + AsyncFor + While + ExceptHandler + comprehension + BoolOp 连接数`（**不含** With/Try/Match）。本人同时输出，便于与原始审计口径对照。
- **嵌套深度** = `If/For/AsyncFor/While/Try/TryStar/With/AsyncWith/Match` 的最大 AST 层数（`elif` 是 `If` 节点，故计入）。
- **物理行** = `len(text.splitlines())`，含空行/注释/内嵌样式/常量。production = app+src Python；tests 单列；scripts 单列 Python/JS；alembic 单列。**不**把 scripts 计入 production 或 tests。
- **精确重复 AST 体** = production 函数 span≥6 且 `ast.dump(Module(body=fn.body))` 完全相等（**含 docstring，不做归一化**）。
- **死代码候选** = 单下划线函数（含类方法），在 production+tests+scripts+app 的 `Name`/`Attribute` 引用集中零命中。**启发式，非可删证明。**
- **依赖数** = `pyproject.toml [project].dependencies` 与 `optional-dependencies.dev`；JS 另计 `package.json`。

---

## 2. A1 · 修复增量真实性

| 检查 | 结果 | 标签 |
|---|---|---|
| `git diff --stat d6442a8 b2420af`（全量） | **恰好 4 文件，+97/−9**：`evidence/R10.1/checks.md`(+58)、`scripts/smoke_browser.js`(+24 变更行)、`src/macropulse/analysis/research.py`(1 行替换)、`tests/test_import_boundaries.py`(+22) | REPRODUCED |
| `git diff --stat … -- src app tests scripts migrations pyproject.toml` | **仅 3 个可执行/测试文件，+39/−9**；`app/`、`migrations/`、`pyproject.toml` **零变更** | REPRODUCED |
| `smoke_browser.js` 的 hunk 数 | **1 个**：`@@ -7282,19 +7282,27 @@ async function runSentinelSession` —— 全部改动局限于该函数 | REPRODUCED |
| 工作树可执行路径 == `b2420af` | `git diff --stat HEAD -- src app tests scripts migrations pyproject.toml` **空**；`git status --porcelain -- <同上>` **空** | REPRODUCED |
| 工作树整体状态 | 恰为 ` M SESSION_STATE.md / STATUS.md / TASKS.md / docs/CoBuildLog.md / docs/decisions.md` + `?? evidence/R10/`；**staged 空** —— 预期交接态 | REPRODUCED |
| `analysis/__init__.py` blob | R09 与 HEAD **同为 `5fed05d654b3a074f3be1bb024ea8069443450f8`** → 公共导出面**逐字节未变** | REPRODUCED |
| 无 R10/R10.1/R10.2 tag | `git tag -l \| grep -i R10` 空 —— 预期，非缺陷 | REPRODUCED |

### 2.1 SHA-256 指纹（本人 `shasum -a 256` 独立重算）

| 文件 | 本人实测 | 实现者主张 | 判定 |
|---|---|---|---|
| `scripts/smoke_browser.js` | `5febe9b7dcfb91a85ddf5588671f87301d3c2e921aab838fad59b83b54a626f1` | `5febe9b7…` | **MATCH** |
| `src/macropulse/analysis/research.py` | `e84467b53547522b98d923aa050943bff592bfca5526b16a2ebe3ecce5a3709c` | `e84467b5…` | **MATCH** |
| `tests/test_import_boundaries.py` | `5175c01e29185eaf7278b34b873d85cad682bc10fc64509e45b845618b19b9ab` | `5175c01e…` | **MATCH** |

标签：**REPRODUCED**（Main 本轮亦独立重算得同值，双方一致）。

### 2.2 逐行审阅结论

- `research.py:74`：`from macropulse.analysis import aggregation as aggregation_kernel` → `import macropulse.analysis.aggregation as aggregation_kernel`。**唯一一行**，`:75` 起的 `from macropulse.analysis.aggregation import (...)` 未动，行号未漂移（`compute_pair_research` 仍在 `:1457`）。
- `test_import_boundaries.py:120-139`：新增 1 个测试函数，8→9。详见 §5。
- `smoke_browser.js:7285-7309`：详见 §3。
- `evidence/R10.1/checks.md`：实现者报告，58 行，**只读**，其数字未被采纳。

**A1 判定：VERIFIED。** 增量真实、范围精确、指纹一致、无夹带。

---

## 3. A2 · 浏览器诊断契约（12 项独立核验）

产品侧对照代码：`src/macropulse/ui/renderers/provenance.py:742-764`（本人逐行读取）：

- `:747` `with st.expander("Database sentinel")`
- `:757` `st.caption(f"Source: query service {API_URL}")`
- `:758` `if st.button("Load service diagnostic", key="load-service-diagnostic"):`
- `:760` `diagnostic = _views_client.QueryServiceClient(API_URL).diagnostics()`
- `:761` `st.json(diagnostic)`
- `:763` `st.info(f"Service diagnostic unavailable ({type(exc).__name__}).")`

服务侧：`src/macropulse/api/snapshot.py:119-139` → `{"source","revision","sentinel"}`；**两条降级路径返回 HTTP 200 且无 `sentinel` 键**：`:133` `"sentinel unavailable (no bound engine)"`、`:138` `"sentinel unavailable (database unreachable)"`。
脱敏契约源：`src/macropulse/ops/db_sentinel.py:58-86`（`host_tail = host[-12:]`，`alias`/`branch`/`dbname` 恒在，`alembic_head`/`normalized_observations`/`preserved_md5` 仅在可得时出现）。

### 3.1 12 项契约表

| # | 契约 | 证据（path:line） | 判定 | 标签 |
|---|---|---|---|---|
| 1 | 展开 Database sentinel 展开器 | `smoke_browser.js:7271-7284`；以 `<details open>` 为权威开启信号（`:7276-7280`），非零高度包裹 | **VERIFIED** | REPRODUCED |
| 2 | 点击前断言**无**诊断 JSON | `:7288-7289` `if (await jsonEl.count()) throw` | **VERIFIED**（探针 P14 REJECT） | NEWLY-EXECUTED |
| 3 | 点击前断言**无**敏感连接信息 | `:7290-7291` `/postgres(ql)?:\/\/\|password/i` 扫 `exp.innerText()` | **PARTIAL** —— 仅覆盖两种模式；完整主机名、`user:pass@host`、带驱动后缀 DSN 均漏（探针 A15/A07/A01） | NEWLY-EXECUTED |
| 4 | 正确识别 `Load service diagnostic` 按钮 | `:7286` `exp.getByRole("button",{name:"Load service diagnostic",exact:true})` ↔ `provenance.py:758` 字面完全一致；`:7287` 先等 visible | **VERIFIED** | REPRODUCED |
| 5 | 真实点击并触发查询服务诊断 | `:7292` `await load.click()` → `provenance.py:760` `QueryServiceClient(API_URL).diagnostics()`；`:7293` `steps.push("sentinel-requested")` | **VERIFIED**（代码路径）；实际浏览器点击由 Main 拥有，本人 NOT-EXECUTED | REPRODUCED / NOT-EXECUTED |
| 6 | 正确等待"结果 OR 不可用" | `:7294-7295` `jsonEl.or(unavailable).first().waitFor({state:"visible",timeout:STEP_TIMEOUT})`；二者皆无 → 60s 超时抛错（探针 P17） | **VERIFIED** | NEWLY-EXECUTED |
| 7 | 正确读取**嵌套** sentinel 数据 **与** viewer markup | `:7301-7309`：`JSON.parse` 失败则逐字段正则回退；`:7303` `parsed?.sentinel ?? parsed` | **PARTIAL** —— 结构化路径只支持**一层**嵌套；正则回退**与嵌套/对象无关**，可从任意对象取字段（探针 P19/A14/A16 假阳性） | NEWLY-EXECUTED |
| 8 | alias / normalized_observations / alembic_head 对照**已验证 pin** | `:7313-7317`；pin 源 `:393` 默认 `{alias:"local-dev", normalizedObservations:null, alembicHead:null}`，`:399-412` 深合并 pins 文件 | **PARTIAL** —— **默认 null pin 下 count/head 完全不校验**（探针 A04b/A05b ACCEPT）。只有提供 pins 文件时才成立。本人复核 `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10/pins-env1.json:773-777` 的 `sentinel = {alias:"r10-env1", normalizedObservations:16065, alembicHead:"c3d4e5f6a7b8"}`（**输入已验证**；该次运行本身 REUSED，未重跑） | NEWLY-EXECUTED / REUSED-VERIFIED(输入) |
| 9 | 无连接 URL / password / 非法 host_tail 泄漏 | `:7320-7323` 扫**整个面板文本**；`host_tail` 长度 >12 抛错 | **PARTIAL** —— 见 §3.3 的 8 项脱敏缺口 | NEWLY-EXECUTED |
| 10 | **`unavailable` 必须真实失败** | `:7297-7298` `/sentinel unavailable\|service diagnostic unavailable/i` → throw。**同时覆盖** `provenance.py:763` 的 `st.info` 与 `api/snapshot.py:133,138` 的 200+note 两条路径 | **VERIFIED** —— 探针 P11/P12/P13/A13 **全部 REJECT**；A12（异体措辞）走超时亦 REJECT | NEWLY-EXECUTED |
| 11 | 面板再次折叠 | `:7327-7332` 点 summary 后 `waitForFunction(!details.hasAttribute("open"))` | **VERIFIED** | REPRODUCED |
| 12 | **桌面与移动**诊断路径**各自独立**核验 | `:7257` `browser.newContext({viewport: DESKTOP})` —— **db-sentinel 会话仅桌面**。全文件 `Database sentinel` 仅出现在 `runSentinelSession`；其余会话的 MOBILE 段（如 `:730,972,1511,…,7211`）只设视口+截图+溢出检查，**不展开哨兵、不点按钮** | **OPEN —— 移动端诊断路径零覆盖** | REPRODUCED |

### 3.2 对抗审查：旧 vs 新断言集（逐项枚举）

| R09 旧断言 | R10.1 处置 | 评估 |
|---|---|---|
| `await jsonEl.waitFor({state:"attached", timeout:STEP_TIMEOUT})` | **删除**，替换为"点击前 count==0"+"点击后 `.or(unavailable).first().waitFor({state:'visible'})`" | **加强**：attached→visible，且以显式点击为前提 |
| `await page.waitForTimeout(1200)` | **删除** | **改进**（事件驱动替代固定睡眠）。**残余风险**：`visible` 触发时 Streamlit 可能仍在写入 JSON 内容 → `raw` 不完整 → 字段 undefined → **抛错（fail-closed）**。即风险是**假阴性/抖动**，**不是假绿**。另注：`clickTab` 的 `await page.waitForTimeout(2500)`（`:542`）**仍在**，且被本会话 `:7270` 调用 —— 哨兵路径并未完全去睡眠 |
| `if (/Database sentinel unavailable/i.test(panelText)) throw` | **替换**为 `/sentinel unavailable\|service diagnostic unavailable/i` | **加强（且修复了一个空转守卫）**：产品真实措辞是 `Service diagnostic unavailable (…)`（`provenance.py:763`）与 `sentinel unavailable (…)`（`snapshot.py:133,138`）。**旧正则对这两者都不匹配 → 旧 unavailable 守卫实际从不触发**。新正则覆盖两者 |
| alias / count / head pin 断言（`:7313-7317`） | **逐字未变** | 无削弱 |
| URL / password / host_tail 脱敏断言（`:7320-7323`） | **逐字未变** | 无削弱（缺口为**既有**，见 §3.3） |
| 折叠断言（`:7327-7332`） | **逐字未变** | 无削弱 |
| — | **净新增**：点击前无 JSON（`:7289`）、点击前无敏感信息（`:7290-7291`）、`sentinel-requested` 步骤（`:7293`）、`parsed?.sentinel ?? parsed`（`:7303`） | 前三项加强；**第四项是唯一新增的放宽面**（见 §3.3 G1） |

**结论：没有任何既有断言被无替代地删除；没有任何匹配规则被放宽以让错数据通过；unavailable 规则被显著加宽（加强）。**

- **固定睡眠**：哨兵自身的 1200ms 已移除（改进）；全文件 `await page.waitForTimeout(` 静态调用点 **R09 111 → HEAD 110**（本人 `grep -c` 实测），**T3 实质仍 OPEN**。
- **超时膨胀**：`const STEP_TIMEOUT = 60_000` 在 R09 与 HEAD **同为 `:438`、同值**；diff 未引入任何新的 per-step 超时字面量，全部沿用 `STEP_TIMEOUT`。**无超时膨胀**（REPRODUCED）。
- **跳过错误态 / 硬编码成功 / 不可靠回退**：未发现硬编码成功；`unavailable` 真实失败（探针证明）。**不可靠回退确有一处**：§3.3 G1 的正则跨对象回退。
- **U10 replay 未被触碰**：diff 仅 1 个 hunk 且位于 `runSentinelSession`；`git diff … -- scripts/smoke_browser.js | grep -c runU10Session` = **0**（REPRODUCED）。
- **`u14.archiveToday` 日期稳定性（Main 要求本人自验，不采纳其结论）**：本人读取 `smoke_browser.js:388` 默认 `archiveToday: "2026-12-16"`，`:5001` `setArchiveCutoff(page, PINS.u14.archiveToday, …)`；受保护 pins `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10/pins-env1.json:767` 覆写为 **固定字面量 `"2026-12-17"`**。取值链为 `PINS.u14.archiveToday`（字面量）→ `:5001` → `setArchiveCutoff(page, isoDate, …)`（定义于 `:4868`），**不经过 `new Date()`** → 它是**冻结快照上的固定归档截断日**，不是"今天"，因此**跨日运行日期稳定**。（REPRODUCED；本人独立确认 Main 的该项告知成立）
- **`node --check scripts/smoke_browser.js`**：本人本轮执行，**通过**（NEWLY-EXECUTED）。

### 3.3 负向探针（REQUIRED，本人本轮新建并执行）

探针文件：`…/R10.2/A/probe_sentinel.js`（**仓库外**）。把官方 harness `:7288-7323` 的解析/断言逻辑**逐字拷贝**，仅将 Playwright I/O 替换为注入输入。**官方 harness 未被修改、未被执行**；无浏览器、无网络、无 DB。

pin 两套：`PINS_DEFAULT`（harness `:393` 原值）与 `PINS_ENV1`（本人复核过的 `R10/pins-env1.json` sentinel 值）。

**39 例：25 例行为符合预期，14 例与预期不符（`unexpected-behaviour=14`，本人 `probe-out.txt` 实测）。其中 A06 属产品 `host[-12:]` 的设计行为（短主机的 tail 即全名），非缺陷；其余 13 例为真实缺口，归并为 G1–G8 八类。**

| 探针 | 输入 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| P01 | 嵌套 `{"sentinel":{…正确}}` | ACCEPT | ACCEPT | OK |
| P02 | 扁平 sentinel dict | ACCEPT | ACCEPT | OK |
| P03 | 错 alias | REJECT | REJECT | OK |
| P04 | 错 count（16064 vs 16065） | REJECT | REJECT | OK |
| P05 | 错 alembic_head | REJECT | REJECT | OK |
| P06 | 面板含 `postgresql://…` | REJECT | REJECT | OK |
| P07 | 面板含 `postgres://…` | REJECT | REJECT | OK |
| P08 | `password` 字段 | REJECT | REJECT | OK |
| P09 | host_tail 13 字符 | REJECT | REJECT | OK |
| P10 | host_tail 恰 12 字符 | ACCEPT | ACCEPT | OK（边界正确） |
| P11 | `Service diagnostic unavailable (QueryServiceError).`（st.info 路径） | REJECT | REJECT | OK |
| P12 | 200 + `"note":"sentinel unavailable (database unreachable)"` | REJECT | REJECT | OK |
| P13 | 200 + `"note":"sentinel unavailable (no bound engine)"` | REJECT | REJECT | OK |
| P14 | 点击前已有 stJson | REJECT | REJECT | OK |
| P15 | 点击前面板含连接 URL | REJECT | REJECT | OK |
| P16 | 点击前面板含 password 字样 | REJECT | REJECT | OK |
| P17 | 结果与 unavailable 皆不可见 | REJECT | REJECT（超时） | OK |
| P18 | viewer markup（非合法 JSON）逐字段回退 | ACCEPT | ACCEPT | OK |
| **P19** | **两层嵌套 `{"data":{"sentinel":{…}}}`** | REJECT | **ACCEPT** | **GAP → G1** |
| P20 | pin 已设但 count 字段缺失 | REJECT | REJECT | OK |
| **A01** | **带驱动后缀 DSN `postgresql+psycopg://…`** | REJECT | **ACCEPT** | **GAP → G2** |
| **A02** | **host_tail 字段完全缺失** | REJECT | **ACCEPT** | **GAP → G3** |
| **A03** | **host_tail 为数字（非字符串）** | REJECT | **ACCEPT** | **GAP → G3** |
| A04/A05 | 默认 pin + 错 count/head（alias 不匹配默认 pin） | REJECT | REJECT | OK（但被 alias 掩盖，故补 A04b/A05b） |
| **A04b** | **默认 null pin + alias 匹配 + count=1** | REJECT | **ACCEPT** | **GAP → G4** |
| **A05b** | **默认 null pin + alias 匹配 + head 全 f** | REJECT | **ACCEPT** | **GAP → G4** |
| A06 | host_tail 为 ≤12 字符的完整短主机名 | REJECT | ACCEPT | **按设计**（`host[-12:]` 对短主机即全名）→ 信息项，非缺陷 |
| **A07** | **`user:pass@host:port/db` 形式泄漏（全为占位符，无 password 字样）** | REJECT | **ACCEPT** | **GAP → G2** |
| **A08** | **`mysql://…` 泄漏** | REJECT | **ACCEPT** | **GAP → G2**（低危，本产品仅 PostgreSQL） |
| **A09** | **额外 `host` 字段携带完整主机名** | REJECT | **ACCEPT** | **GAP → G5** |
| **A10** | **`username` 字段** | REJECT | **ACCEPT** | **GAP → G5** |
| A11 | count 为字符串 `"16065"` vs 数字 pin | REJECT | REJECT（报错文案 `16065 != pinned 16065`） | OK（fail-closed，但**文案误导 + 潜在抖动**）→ G6 |
| A12 | unavailable 异体措辞 `Diagnostic unavailable.` | REJECT | REJECT（超时） | OK |
| A13 | 合法 JSON **且**面板含 unavailable note | REJECT | REJECT | OK |
| **A14** | **sentinel 缺 alias，另一无关对象 `other.alias` 恰为 pin 值** | REJECT | **ACCEPT** | **GAP → G1** |
| **A15** | **点击前面板含完整主机名（非 URL/非 password）** | REJECT | **ACCEPT** | **GAP → G5** |
| **A16** | **`"sentinel": null` + 另一对象携带正确字段** | REJECT | **ACCEPT** | **GAP → G1** |
| A17 | sentinel.alias 错 + 另一对象正确 | REJECT | REJECT | OK（结构化路径优先，正确） |

#### 缺口定级（本人新发现，标注是否 R10.1 引入）

| ID | 缺口 | 严重度 | 是否 R10.1 引入 | 证据 | 闭合条件 |
|---|---|---|---|---|---|
| **G1** | **逐字段正则回退与嵌套/对象无关**：`raw.match(new RegExp('"key"\\s*:\\s*…'))` 扫**整段 raw**，可从**任意**嵌套对象取 alias/count/head。叠加 R10.1 新增的 `parsed?.sentinel ?? parsed`（`:7303`），当 `sentinel` 缺失或为 `null` 时**静默回退到整个信封**，于是"降级/错误 payload + 任意处回声的正确字段"可判绿 | **P2 / 中**（需产品侧回归才可触发；当前 `db_sentinel` 白名单不含这些字段） | **正则回退为既有（U16.2/R09 逐字未变）；`?? parsed` 信封回退为 R10.1 新增，扩大了假阳性面** | 探针 P19 / A14 / A16；`smoke_browser.js:7303-7309` | 回退**仅在** `parsed === null` 时启用，且限定在同一 JSON 对象层级；`sentinel` 缺失/为 null 时**直接抛错**，不得回退信封 |
| **G2** | 脱敏正则只认 `postgres://` / `postgresql://` 与字面 `password`。**带驱动后缀 DSN（`postgresql+psycopg://`）、`user:pass@host`、其他 scheme 全部漏检** | **P2 / 中**（纵深防御缺口；产品白名单当前不产出这些） | 否（`:7320-7321` 逐字未变） | 探针 A01 / A07 / A08 | 改为通用 DSN 模式 `[a-z][a-z0-9+.-]*://[^\s]*:[^\s]*@` + 任意 `scheme://` + `@host:port` 组合 |
| **G3** | `host_tail` **缺失或非字符串时零断言**（`typeof hostTail === "string" && …`）。契约声称"host TAIL only"，但**未断言其存在** | P3 / 中低 | 否（`:7322-7323` 逐字未变） | 探针 A02 / A03 | 断言 `typeof hostTail === "string"` **且** `length>0` **且** `≤12` |
| **G4** | **默认 pin 下 count/head 完全不校验**（`:393` 为 null）。"对照已验证 pin"只在外部 pins 文件存在时成立 | **P2 / 中**（门禁可被"忘带 pins"静默绕过） | 否（既有设计） | 探针 A04b / A05b；`:393,7314,7316` | 哨兵会话开启时**强制要求**非 null count/head pin，否则 fail-closed 拒绝运行 |
| **G5** | 不扫完整主机名 / `username` / 额外 `host` 字段；点击前检查同样只覆盖两种模式 | P3 / 低中 | 否 | 探针 A09 / A10 / A15 | 增加"任何形如 FQDN 的字符串"与 `user`/`username`/`host` 键的拒绝规则 |
| **G6** | 严格类型比较 + 误导文案：字符串 `"16065"` 与数字 pin 报 `16065 != pinned 16065` | P3 / 低（fail-closed，但排障困难 + viewer 渲染差异可致抖动） | 否 | 探针 A11 | 数值字段统一 `Number()` 归一后比较，文案带类型 |
| **G7** | **移动端诊断路径零覆盖**（契约第 12 项） | **P2 / 中** | 否（会话自 U16.2 起即 DESKTOP-only） | `:7257`；全文件 `Database sentinel` 仅一处 | 增加 MOBILE 视口的哨兵会话（或在本会话内追加移动段），独立断言 12 项 |
| **G8** | **R10 M2 在 HEAD 仍在**：`:7501` `results.length < 23`、`:7502` `SENTINEL && results.length < 24`，而 `:7385-7476` 实际注册 **25** 个会话（本人逐行计数）；`:7505-7539` 报告 flag **缺 u167**（`u167ReleasesTimelineFlow` 不存在，`:7474` 会话却已注册） | **P2 / 中**（完成度门禁松于实际会话数 → 少跑 1–2 个会话仍可判绿；u167 结果在报告顶层不可见） | 否（R10 已记为 M2，R10.1 未修） | `:7385-7476`（25 项）、`:7501-7502`、`:7505-7539` | 守卫改为 24 / 25（或由注册表长度推导）；补 `u167ReleasesTimelineFlow` flag |

> 行号更正：任务书记载 M2 在 `:7493` / `:7508-7526`；**本人在 HEAD 实测为 `:7501-7502` / `:7505-7539`**（R10.1 在哨兵会话内净增 8 行导致下移）。**缺陷本身持续存在。**

**A2 判定：PARTIAL。** 12 项中 7 项 VERIFIED、4 项 PARTIAL、1 项 OPEN；R10.1 增量本身在断言轴上**净加强**（无删除、无放宽、修复了一个空转的 unavailable 守卫、移除了一个固定睡眠），但**既有**脱敏/回退/pin/移动端/完成度缺口共 8 项仍在，其中 G1 的信封回退面被 R10.1 扩大。

---

## 4. A3 · 循环依赖修复 —— 核心问题

### 4.1 双口径 SCC（本人独立扫描器，三点同一算法）

| 点 | 模块数 | 边数 (i) deepest | **SCC 数 (i)** | 边数 (ii) parent | **SCC 数 (ii)** | entry fan-out (i)/(ii) |
|---|---:|---:|---:|---:|---:|---:|
| BASE `809d8ba` | 96 | 274 | **1** | 445 | **7** | 29 / 35 |
| R09 `d6442a8` | 114 | 385 | **2** | 598 | **8** | 18 / 21 |
| R10.1 `b2420af` | 114 | **384** | **1** | **598** | **8** | 18 / 21 |

标签：**NEWLY-EXECUTED**（本人 `scan.py`，全部字节取自 Git 对象）。

**(i) deepest 下的 SCC 成员**

- BASE：`{views, views.labels, views.regression}`
- R09：`{analysis, analysis.research}` + `{views, views.labels, views.regression}`
- R10.1：`{views, views.labels, views.regression}`

**(ii) parent-inclusive 下的 SCC 成员**

- BASE（7）：`briefing{6}`、`case_study{2}`、`connectors{4}`、`features{4}`、`ops{2}`、`report{2}`、`views{views,labels,pairing,regression}`
- R09（8）：上述 7 组 + **`{analysis, analysis.aggregation, analysis.research}`**；`features` 增至 5（+`registry`）
- R10.1（8）：**与 R09 逐成员完全相同**

### 4.2 关键对抗测量：边集差分

本人对 R09 → R10.1 的**完整边集**做差分（`…/R10.2/A/detail.py`）：

```
DELTA deepest : removed = [(macropulse.analysis.research → macropulse.analysis)]   added = []
DELTA parent  : removed = []                                                        added = []
```

**这是本报告最重要的单一事实：**

- 口径 (i) 下，修复**恰好删除一条边** `research → analysis`（包节点），SCC 2→1。
- 口径 (ii) 下，**边集逐条完全相同，零差分**。SCC 8→8，且 analysis 分量成员**完全相同**（3 个）。

analysis 子图实测（HEAD，口径 (ii)）：

```
macropulse.analysis            → {macropulse, analysis.aggregation, analysis.research, analysis.vintage}
macropulse.analysis.aggregation→ {macropulse, macropulse.analysis, analysis.publication}
macropulse.analysis.research   → {macropulse, macropulse.analysis, analysis.aggregation, analysis.vintage,
                                  catalog, metrics, metrics.transforms}
```

环路径（口径 (ii)，HEAD 仍成立）：
`analysis/__init__.py:30` → `research`；`research.py:74` `import macropulse.analysis.aggregation` → **运行时初始化父包 `macropulse.analysis`** → 回到 `analysis`。
第三条成员由 `aggregation.py:48` `from macropulse.analysis.publication import confirmed_publication` 的父包边闭合。

### 4.3 诚实分类

**问：环是真的消失了，还是只是被扫描器的边解析规则藏起来了？**

**答：在真实运行时导入图意义上，环没有消失。** R10.1 改的是**导入语句的拼写**，使"最长前缀"解析器不再产出包节点边；Python 运行时对 `import a.b.c` **依然**先初始化 `a` 与 `a.b`。口径 (ii) 的零边差分是这一点的**直接测量证明**，不是推断。

**问：它是否与 `QUALITY_GATES.md:7` 明文豁免的 views 包环同类？**

**是，结构同类。** 本人实测：

- `QUALITY_GATES.md:7`（`/Users/henryliu/Developer/macro-pulse/prompts/MacroPulse_Refactor/QUALITY_GATES.md`）原文："Track import edges and SCCs. **No new cycle** or UI/DB import in pure code. Existing `src/macropulse/views/__init__.py:25 → labels.py:38 → regression.py:34 → package (pairing)` is **a static package edge, not a proven crash**. Test both cold import orders."
- HEAD 的 views 回边仍在 `views/regression.py:60` `from macropulse.views import pairing`（本人读取确认；R10 记为 :60，BASE 为 :34）。
- analysis 环同样是"包 `__init__` 重导出 + 子模块导入触发父包初始化"，**冷导入两序皆通过**（§4.4），**未证明任何崩溃**。

**但它不是"已豁免"的环。** 豁免文本**点名 views 链**，并未泛化到 analysis。因此：

| 口径 | "No new cycle"（相对 BASE） | 结论 |
|---|---|---|
| (i) deepest | BASE 1 → R09 2 → R10.1 **1** | **字面满足** |
| (ii) parent-inclusive | BASE 7 → R09 8 → R10.1 **8** | **仍偏离 +1** |

**门禁结论取决于一条未被写进 `QUALITY_GATES.md` 的边解析规则。** 本人判定：

1. **不是新的运行时危害**（冷导入 19/19 通过，R09 与 R10.1 皆然；无 ImportError、无部分初始化 AttributeError）。
2. **是真实的门禁口径歧义**，且 R10.1 的新测试把口径 (i) **固化进了测试套件**（§5），使门禁结果**自我实现**。这是治理风险，不是功能缺陷。
3. **不能仅凭口径 (i) 宣布胜利。** 实现者 `checks.md:9` 的 "The analysis/research SCC is gone" 在口径 (i) 下成立、在口径 (ii) 下**不成立**；该句**未声明口径**，本人予以保留分歧（§9）。

**闭合条件（二选一，本人建议 (b)）**
- (a) 在 `QUALITY_GATES.md` **显式钉住**边解析规则（`import a.b.c` 只计最深模块），并把 analysis 链与 views 链一并列入"静态包边"豁免，附两序冷导入证据；或
- (b) **真正消除包边**：把 `analysis/__init__.py` 的重导出改为 PEP 562 `__getattr__` 惰性导出（保持 `__all__` 与对象身份不变），则**两种口径下环都消失**，且新测试应同时覆盖口径 (ii)。

### 4.4 冷导入（fresh subprocess，两序 + 多序）

本人 `…/R10.2/A/coldimport.py`，每例一个**全新解释器**，`PYTHONPATH` 钉住，断言 `macropulse.__file__` 前缀，零 DB / 零网络 / 零服务。

| 点 | 用例数 | 通过 | 备注 |
|---|---:|---:|---|
| **R10.1 (HEAD)** | **19** | **19 / 19** | 含 `import macropulse.analysis` 先 / `import macropulse.analysis.research` 先 / `aggregation` 先 / `from … import research` / `from …research import compute_pair_research` / 子→包 / 包→子 / agg→research / publication→research / from-agg→research / views.pairing / views.regression / views.annual_comparison / views 包 / ui.renderers.research / features.research_cases / `__all__` 全名 hasattr / **identity** / **monkeypatch** |
| **R09** | **19** | **19 / 19** | **同一套用例在缺陷版本上亦全通过** —— 证明该"环"从未是运行时崩溃 |
| BASE | 5（+14 SKIP） | 5 / 5 | analysis / ui 在 BASE 不存在，按事实 SKIP，不计为通过 |

标签：**NEWLY-EXECUTED**。无任何 ImportError、无任何部分初始化 AttributeError。

### 4.5 公共导出面与对象身份

- `analysis/__init__.py` R09 与 HEAD **blob 同一**（`5fed05d6…`）→ 导出面**逐字节兼容**（REPRODUCED）。
- `facade.__all__` **22 个名字**，逐一 `hasattr` 通过（REPRODUCED）。
- 本人实测身份断言（HEAD 与 R09 **皆成立**）：
  - `facade.compute_pair_research is research.compute_pair_research` ✓
  - `facade.ResearchRequest is research.ResearchRequest` ✓
  - research 侧 13 个重导出名逐一 `is` ✓
  - aggregation 侧 7 个重导出名逐一 `is` ✓
  - `research.aggregation_kernel is macropulse.analysis.aggregation` ✓（**直接子模块导入正确**）
  - `views.pairing.build_pair_sample is research.build_pair_sample` ✓
  - `views.pairing.aggregate_annual_mean is research.aggregate_annual_mean` ✓
  - `views.regression.COVARIANCE_ESTIMATOR is research.COVARIANCE_ESTIMATOR` ✓
  - `views.regression.fit_ols is research.fit_ols` ✓
  - `views.regression.research_manifest is research.research_manifest` ✓
  - `views.annual_comparison.aggregation is analysis.aggregation` ✓

### 4.6 monkeypatch 行为（本人新执行）

以 12 个月合成观测驱动 `research.aggregate_annual_mean`（`research.py:236-262`，薄委托到 `aggregation_kernel.aggregate_annual_rows`）：

1. 基线：1 行输出，年均值 **6.5** ✓
2. patch **模块属性** `agg.aggregate_annual_rows = spy` → `research.aggregation_kernel.aggregate_annual_rows is spy` ✓，再算结果与基线**逐字段相等** ✓，**spy 恰被调用 1 次** ✓ → **别名在调用时解引用模块，patch 生效**
3. patch **facade 重导出** `facade.aggregate_annual_rows = spy` → `research.aggregation_kernel.aggregate_annual_rows is orig` ✓，结果不变、spy 计数仍为 1 ✓ → **facade 重绑定不会泄漏进内核**（正确隔离）
4. `research.aggregation_kernel is agg` ✓

标签：**NEWLY-EXECUTED**。**R09 上同一探针亦全通过** → monkeypatch 语义**无回归**。

### 4.7 聚焦测试（非全套）

命令（本人执行，`PYTHONDONTWRITEBYTECODE=1`、`-p no:cacheprovider`、`PYTHONPATH` 钉住工作树 src、三守卫变量全缺）：

```
python -m pytest tests/test_import_boundaries.py -q
  → 9 passed in 0.28s
python -m pytest tests/test_r05_research_parity.py tests/test_pairing.py tests/test_regression.py \
    tests/test_research_lab.py tests/test_regression_lab.py tests/test_u16_annual_comparison.py \
    tests/test_vintage_control.py tests/test_pairing_views.py tests/test_regression_views.py -q -rs
  → 512 passed, 5 skipped in 25.24s
```

5 个 skip **全部**在 `tests/test_vintage_control.py:201,253,284,303,308`，原因均为 `guarded disposable cluster not configured (R01)`。

| 能力 | 覆盖 | 标签 |
|---|---|---|
| pairing / regression / annual comparison / aggregation / research manifest / parity | **512 passed** | NEWLY-EXECUTED |
| 中央 AST 导入边界 | **9 passed** | NEWLY-EXECUTED |
| `test_vintage_control.py` 的 5 个 DB 用例 | **NOT-EXECUTED** —— 需要本人不拥有的一次性守卫库；按红线**不建库** | NOT-EXECUTED |
| 完整 pytest 套件 / 浏览器 harness | **NOT-EXECUTED** —— Main 单飞门禁。Main 本轮告知 3371 passed / 0 failed / 0 skipped / 258.39s / exit 0，以及一次完整浏览器运行；**这些是 Main-run 事实，本人未重跑，不作为本人证据** | NOT-EXECUTED（引用为 Main-run） |

**A3 判定：PARTIAL。** 导入拼写修复正确、身份与 monkeypatch 无回归、冷导入两序皆通过、聚焦计算测试全绿；**但运行时包环在口径 (ii) 下逐边未变，"环已消除"仅在口径 (i) 下成立**。

---

## 5. A4 · 新 AST 回归测试：真实还是同义反复？

测试全文：`tests/test_import_boundaries.py:120-139`（本人完整读取该文件，`wc -l` = **139 行**）。

### 5.1 反向验证（REQUIRED，隔离临时环境，仓库外）

本人把 R09 的 `src/` + `app/` **从 Git 对象**物化到 `…/R10.2/A/tree-R09/`（114 个 .py，`git show d6442a8:<path>`），并把 HEAD 工作树 src 作为对照。在**全新子进程**中运行**逐字取自 HEAD 测试体**的断言逻辑（`…/R10.2/A/a4_reverse.py`）：

| 目标 | `macropulse.__file__` | identity 断言 | AST 违规 | 测试判定 |
|---|---|---|---|---|
| **R09 research.py** | `…/R10.2/A/tree-R09/src/macropulse/__init__.py` | **True** | `[["ImportFrom==package", 74, "macropulse.analysis"]]` | **FAIL** ✅ |
| **HEAD research.py** | `/Users/henryliu/Developer/macro-pulse-refactor-20261217/src/macropulse/__init__.py` | **True** | `[]` | **PASS** ✅ |

标签：**NEWLY-EXECUTED**。

**结论：该测试确实能抓住原始 R09 缺陷**（精确定位到 `research.py:74`），并在 HEAD 通过。**不是同义反复**——它对真实 AST 结构做断言，而非匹配某个字符串常量；对 R09 源码实测失败。

### 5.2 形式枚举（20 个反例，合成最小包树，仓库外）

本人在 `…/R10.2/A/syn/<form>/` 构造最小 `macropulse.analysis` 包（`__init__` 重导出 research、`aggregation.py`、变体 `research.py`），逐例运行同一测试体：

| 导入形式 | 测试判定 | 说明 |
|---|---|---|
| `from macropulse.analysis import aggregation as aggregation_kernel`（**R09 原缺陷**） | **FAIL（捕获）** | 绝对 from-包 |
| `from macropulse.analysis import aggregation` | **FAIL（捕获）** | |
| `import macropulse.analysis` | **FAIL（捕获）** | |
| `import macropulse.analysis as an` | **FAIL（捕获）** | 别名不逃逸（`alias.name` 仍是全名） |
| `from macropulse import analysis` | **FAIL（捕获）** | 第二条断言命中 |
| `from macropulse import analysis as an` | **FAIL（捕获）** | |
| `from . import aggregation`（**`node.module is None`**） | **FAIL（捕获）** | `resolve_name(".", pkg)` → 包名，正确 |
| `from .aggregation import annual_means` | PASS（放行） | 子模块，口径 (i) 下非包边 |
| `from ..analysis import aggregation` | **FAIL（捕获）** | level=2 正确解析回包 |
| `from .. import analysis` | **FAIL（捕获）** | |
| **`import macropulse.analysis.aggregation as aggregation_kernel`（R10.1 新形式）** | **PASS（放行）** | **漏：运行时父包边** |
| `from macropulse.analysis.aggregation import annual_means` | **PASS（放行）** | **漏：运行时父包边** |
| `from .aggregation import annual_means as am` | **PASS（放行）** | **漏：运行时父包边** |
| `from macropulse.analysis import *` | **FAIL（捕获）** | 星号不逃逸 |
| 函数内 `from macropulse.analysis import aggregation` | **FAIL（捕获）** | `ast.walk` 覆盖嵌套 |
| 类内 `import macropulse.analysis` | **FAIL（捕获）** | |
| `importlib.import_module("macropulse.analysis")` | **PASS（放行）** | **漏：动态导入**（文件头已声明不含动态加载） |
| `import macropulse` | PASS（放行） | 正确：不初始化 analysis |
| 仅注释提及 | PASS（放行） | 正确：AST 不见注释 |
| 仅字符串字面量提及 | PASS（放行） | 正确：AST 不见字符串 |

**捕获 12 种、放行 8 种**（本人 `a4-results.json` 实测计数），其中**4 种放行是真实的运行时父包边**（口径 (ii) 意义下的漏检：`from .aggregation import …`、`import macropulse.analysis.aggregation as …`、`from macropulse.analysis.aggregation import …`、`from .aggregation import … as am`），1 种是动态导入漏检，其余 3 种放行正确（仅导入根包 / 仅注释 / 仅字符串）。

### 5.3 `resolve_name` 语义核验（本人实测）

```
resolve_name(".",  "macropulse.analysis")            -> "macropulse.analysis"        ✓
resolve_name("..", "macropulse.analysis")            -> "macropulse"                 ✓
resolve_name(".aggregation", "macropulse.analysis")  -> "macropulse.analysis.aggregation" ✓
resolve_name("..analysis",   "macropulse.analysis")  -> "macropulse.analysis"        ✓
resolve_name("macropulse.analysis", <any>)           -> "macropulse.analysis"（绝对，原样返回） ✓
resolve_name("...", "macropulse.analysis")           -> ImportError: beyond top-level package
```

- **`node.module is None` 处理正确**：`"." * 1 + ""` = `"."` → 包名，`from . import x` 被捕获（实测）。
- `node.level` 处理正确（level 1/2 均实测）。
- level 超出顶层时 `resolve_name` **抛 ImportError** → 测试以 ERROR 失败（fail-closed，可接受）。
- **潜在脆弱点（本人新发现，P3）**：测试用 `package = facade.__name__` 而非 `research.__package__`。当前两者恰好相等（`macropulse.analysis`），故正确；但若 research 日后被移入子包，base 会静默错一层。建议改用 `research.__package__`。
- **另一脆弱点（P3）**：文件只 `import importlib`（`:23`）却用 `importlib.util.resolve_name`（`:132`）。本人实测在 3.13.14 下 `import importlib` 后 `hasattr(importlib,"util")` 为 **True**（且 pytest 自身会加载它），故当前可用；但这是**隐式依赖子模块已被他处加载**，建议显式 `import importlib.util`。

### 5.4 对象身份断言是否增值？

**对"抓环"零增值。** 本人实测：identity 断言在 **R09（缺陷在位）与 HEAD 皆为 True**。它们只守护重导出身份，**环存在时照样通过**。这与 R10 Agent A 的冷导入结论一致。

**但它们并非无价值**：它们防止"为消环而破坏公共面"的错误修法（例如把 facade 改成惰性副本而非同一对象）。作为**兼容性护栏**有效，作为**环检测器**无效。

### 5.5 是否同义反复？

**不是同义反复，但是口径绑定的窄守卫。**

- 它断言的是真实结构边界（research 的导入语句不得指名其重导出包），对 R09 源码实测 FAIL → 有真实回归价值，能阻止**该拼写**的回退。
- 它**不**断言"无运行时环"。R10.1 的新形式满足它，而口径 (ii) 边集**逐条未变**（§4.2）。**它把口径 (i) 写进了套件**，于是"No new cycle"门禁变成自我实现。
- 它**不**覆盖动态导入（文件头已声明），**不**覆盖 `import a.b.c` / `from a.b import c` 的父包初始化。

### 5.6 实跑计数

```
PYTHONPATH=<worktree>/src ~/venvs/mp-dev/bin/python -m pytest tests/test_import_boundaries.py -q -p no:cacheprovider
→ 9 passed in 0.28s
```

**真实计数 9**（R09 为 8）。与实现者主张一致，但**这是本人本轮实跑**（NEWLY-EXECUTED），非采纳。

**A4 判定：VERIFIED（作为拼写回归守卫）/ PARTIAL（作为环边界守卫）。**

---

## 6. A5 · 架构度量（BASE / R09 / R10.1，同一口径）

全部由本人 `scan.py` 从 Git 对象重算。标签：**NEWLY-EXECUTED**。

### 6.1 主表

| 度量 | BASE `809d8ba` | R09 `d6442a8` | R10.1 `b2420af` | Δ(R09→R10.1) |
|---|---:|---:|---:|---:|
| production 物理行（app+src .py） | 33154 | 37549 | **37549** | **0** |
| tests 物理行 | 47745 | 61001 | **61023** | **+22** |
| scripts Python 行（单列） | 6419 | 6419 | 6419 | 0 |
| scripts JS 行（单列） | 8187 | 8187 | **8195** | **+8** |
| alembic 行（单列） | 352 | 541 | 541 | 0 |
| production 文件数 | 96 | 114 | 114 | 0 |
| tests 文件数 | 87 | 99 | 99 | 0 |
| scripts py / js 文件数 | 23 / 3 | 23 / 3 | 23 / 3 | 0 |
| **模块数** | 96 | 114 | 114 | 0 |
| **边数 (i) deepest** | 274 | 385 | **384** | **−1** |
| **边数 (ii) parent** | 445 | 598 | **598** | **0** |
| **SCC 数 (i)** | **1** | **2** | **1** | **−1** |
| **SCC 数 (ii)** | **7** | **8** | **8** | **0** |
| dashboard 行（`app/dashboard.py`） | 4072 | 425 | 425 | 0 |
| dashboard 函数 metric 之和 | 121 | 4 | 4 | 0 |
| dashboard 最大函数 metric | 55 | 4 | 4 | 0 |
| dashboard 最大嵌套深度 | 5 | 1 | 1 | 0 |
| entry fan-out (i) / (ii) | 29 / 35 | 18 / 21 | 18 / 21 | 0 |
| 函数数（production） | 664 | 761 | **761** | **0** |
| 函数数（tests） | 3048 | 3773 | **3774** | **+1** |
| 函数数（prod+tests） | 3712 | 4534 | **4535** | **+1** |
| metric>15（production） | 41 | 53 | 53 | 0 |
| metric>15（prod+tests） | 41 | 58 | 58 | 0 |
| **最大函数 metric** | **77** | **109** | **109** | **0** |
| 最大函数 span | 325 | 753 | 753 | 0 |
| 峰值嵌套深度（prod / 含 tests） | 6 / 6 | 8 / 8 | 8 / 8 | 0 |
| 峰值深度位置 | `metrics/transforms.py:152` | `ui/renderers/comparison.py:139` | 同 R09 | — |
| **精确重复 AST 体** | **3 组 / 7 处** | **3 组 / 7 处** | **3 组 / 7 处** | **0** |
| **死代码候选**（Name/Attribute 零引用，含类方法） | **1** | **1** | **1** | **0** |
| 声明依赖数（runtime / dev） | 9 / 2 | 9 / 2 | 9 / 2 | 0 |
| JS 依赖（runtime / dev） | 2 / 1 | 2 / 1 | 2 / 1 | 0 |
| `await page.waitForTimeout(` 静态调用点 | — | 111 | **110** | **−1** |
| `inspect.getsource(` 行 / 文件（tests） | — | 27 / — | **26 / 19** | −1 行 |

**重复 AST 体 3 组 / 7 处（三点完全相同，无新增克隆）**
1. `connectors/bis.py:292 __init__` · `connectors/ilostat.py:110 __init__` · `connectors/worldbank.py:101 __init__`
2. `lenses/digital.py:109 __post_init__` · `lenses/payment.py:68 __post_init__`
3. `metrics/standardize.py:71 __post_init__` · `metrics/transforms.py:66 __post_init__`

全部为 dataclass 样板。**本人明确不建议为降低克隆计数而删除 Pydantic 验证器或合并无关业务校验。**

**死代码候选 1 处（三点相同）**：`src/macropulse/briefing/facts.py:53 _period_is_iso` —— 实为 `@field_validator("period")` 装饰的校验器（本人读取 `:51-58` 确认），**属启发式假阳性，不可删**。三点均**无可确认删除的私有函数**。

**复杂度 Top 5（production，本人 metric 口径；span / M / Mc / depth / 位置）**

| 点 | #1 | #2 | #3 | #4 | #5 |
|---|---|---|---|---|---|
| BASE | 241/77/77/3 `features/releases_timeline.py:454 build_timeline` | 295/55/52/5 `app/dashboard.py:814 _render_research_case` | 192/55/54/4 `features/research_cases.py:693 build_vintage_result` | 254/44/44/4 `views/pairing.py:373 build_pair_sample` | 187/40/40/4 `features/releases_timeline.py:843 build_replay_timeline` |
| R09 = R10.1 | **753/109/91/6** `ui/renderers/overview.py:137 render_overview` | 706/90/86/**8** `ui/renderers/comparison.py:139 render_comparison` | 649/80/70/5 `ui/renderers/provenance.py:115 render_provenance` | 474/78/62/5 `ui/renderers/country.py:79 render_country` | 241/77/77/3 `features/releases_timeline.py:454 build_timeline` |

### 6.2 与 R10 度量的逐项差异解释

| 项 | R10 记载 | 本人 R10.2 实测 | 差异性质 |
|---|---|---|---|
| 模块数 BASE/R09 | 96 / 114（Main 与 Agent A 一致） | **96 / 114** | **精确一致**（修复空 blob 吞并后） |
| 边数 BASE/R09 | 274 / 385 | **274 / 385** | **精确一致**（口径 (i)） |
| SCC (i) BASE→R09 | 1 → 2 | **1 → 2** | **精确一致** |
| **SCC (ii)** | **R10 未测** | **7 → 8 → 8** | **本人新增口径**，非分歧；这是 R10.1 评估的关键缺口 |
| production 行 | 33154 → 37549 | 同 | 一致 |
| tests 行 | 47745 → 61001 | 同；R10.1 = **61023** | 一致 + 本轮 +22（新测试） |
| dashboard 行 | 4072 → 425 | 同 | 一致 |
| entry deps | 29 → 18 | 同（口径 (i)） | 一致 |
| PROD 函数数 | 664 → 761 | 同 | **精确一致**（最强口径校准点） |
| metric>15 | 41 → 53 | 同（production）；含 tests 为 41 → 58 | 一致；Main JSON 的 `over15` 字段本就是 41/58，"53" 是 production 子集 |
| **最大函数 metric** | Agent A **77 → 109**；Main JSON BASE 字段写 **1** | **77 → 109** | **本人支持 Agent A，否定 Main JSON 该字段**（Main 排序键缺陷，见 §1.1）。R09 的 109 恰好因最长函数亦为最复杂函数而巧合正确 |
| dashboard "metric" | Agent A **450 → 22**；Main **函数 metric 之和 121 → 4** | 本人 **121 → 4**（和）、**55 → 4**（最大） | **口径不同**：Agent A 未公开其定义（疑为文件级分支负担代理，含模块级），Main/本人为函数级决策节点计数。**方向与结论一致，绝对值不可比** |
| 峰值嵌套深度 | Agent A **9 → 2**；Main **6（含 tests）→ 8**，dashboard **5 → 1** | 本人 **6 → 8**（prod 与含 tests 同值），dashboard **5 → 1** | **口径不同**（Agent A 计 elif 且遍历范围不同）。**dashboard 深度大幅下降结论一致**；本人 BASE 峰值位置为 `metrics/transforms.py:152`，Main 为 `tests/test_u16_7_releases_timeline.py:654` —— **同为 6，并列时排序键不同**，非事实分歧 |
| 精确重复 AST 体 | 3 组 / 7 处，三点不变 | **3 组 / 7 处，三点不变** | **精确一致** |
| 死代码候选 | 仅 `briefing/facts.py:53`（Pydantic 验证器） | **仅 `briefing/facts.py:53`，三点相同** | **精确一致**（本人须把**类方法**纳入才复现；仅扫模块级函数会得 0 —— 口径已声明） |
| `inspect.getsource` 行 | 27 | **26** | R10.1 未删任何 getsource；差 1 行为**统计口径/计数边界**（本人 `grep -rn … \| wc -l` = 26，含 `test_import_boundaries.py` 的 2 行）。**非事实分歧**，方向一致 |
| 子串断言残留 | 48 行 / 约 19 文件 | **64 行 / 19 文件**（本人模式 `assert "…" (not )?in (src\|source)`） | **口径不同**（本人模式更宽，含 `in` 正向断言）。**T2 仍 PARTIAL 的结论一致** |
| 浏览器静态睡眠 | 111 | **R09 111 → HEAD 110** | 一致 + 本轮 −1 |
| `features/research_cases` 依赖 views 模块数 | 10 | **9 个子模块 + 1 个包节点 = 10 个导入目标** | **口径差异已解释**：`research_cases.py:56-66` 实为 6（包内具名）+ 3（直接）= **9 个子模块**，加 `macropulse.views` 包节点本身即 R10 的 10 |
| numpy/pandas 未声明（N4） | 成立 | **本人复核成立**：`tests/test_briefing_lab.py:43 import pandas as pd`、`tests/test_regression.py:34 import numpy as np`；`pyproject.toml:8` 的 9 项 runtime 与 `:12` 的 2 项 dev **均不含**二者。`src/`/`app/` 中 numpy/pandas **仅出现在 docstring 的"禁止导入"说明里**，无真实导入 | **REPRODUCED**，N4 在 HEAD 仍在 |
| `PROFILE_REGISTRY` 死赋值 | `dashboard.py:120`，全仓 1 次 | **本人实测：全仓（app/src/tests/scripts）恰 1 次，`app/dashboard.py:120`** | **REPRODUCED**，仍在 |
| `views/assembly.py` 较弱 latest 策略 | `:82-92` | **本人读取 `:82-92` 确认 `newest_by_period` 逐期比较循环仍在** | REPRODUCED，E4 残留仍在 |

### 6.3 本人明确声明

- **行数减少 ≠ 架构变好。** R09→R10.1 的 production 行数**零变化**；dashboard 4072→425 的收益发生在 **BASE→R09**，不是本次修复增量。
- **合成证明不计入生产能力。** R09 的多资产身份模型住在 `tests/r09_market_fixture.py`，`src/` 中零 instrument/issuer/listing/venue 概念；`uq_observation_identity`（`db/models.py:206`）仍是宏观 5 列。本人**不**把它计为已交付能力（A6 仍 OPEN）。
- **本次修复增量的真实架构收益 = 1 条静态边 + 1 个回归测试 + 哨兵会话可达且 fail-closed。** 其余一切复杂度负担（最大 metric 109、>15 共 53、depth 8、renderer 体量）**原样保留**。

---

## 7. A6 · 评分（0–100，依 `AUDIT_CROSSWALK.md:131`）

### 7.1 标尺与权重（本人读取原文确认）

`AUDIT_CROSSWALK.md:131`：**0 = 缺失；50 = 主要靠调用方自律；75 = 主路径已有明确约束；100 = 跨入口强制并有完整回归保护。** 中间值允许。

等权权重（crosswalk 原文）：
- **可维护性** = 4 项等权：模块边界、可读与复杂度、复用、测试可维护性
- **可扩展性** = 4 项等权：供应商适配、资产身份、研究引擎复用、界面扩展
- **总体（架构）** = 5 项等权：可维护性、可扩展性、研究完整性、运行防护、验证覆盖广度

**口径声明：本人沿用 R10 Agent A 的框架与锚点子项值（BASE 列），并明确声明"框架口径相同"。但 R10.1 列的每一个子项都由本人依据本轮实测重新推导，未继承 R10 的 R09 列结论。** 本人对 R09 列的复核结果与 R10 Agent A **一致**（见 §7.2 依据），故 R09 列沿用其值并标注 REUSED-VERIFIED（其引用的符号本人已在 HEAD 逐一确认存在，且 R10.1 diff 未触碰）。

**评分原则**：不 inflate；85+ 是目标不是门禁；**±5 分以内不具实质意义**。

### 7.2 可维护性子项

| 子项 | BASE | R09 | **R10.1（本人）** | R10.1 升降依据（本人实测） | 未达 100 的缺口 |
|---|---:|---:|---:|---|---|
| 模块边界 | 55 | 80 | **80（不变）** | **本人拒绝上调**：口径 (ii) 边集**零差分**（§4.2），运行时包环未消除；"No new cycle" 仅在未声明的口径 (i) 下满足。新测试把口径 (i) 固化，属治理风险。诊断点击门控本身（`provenance.py:758`）未变 | (a) analysis 包环在口径 (ii) 下仍在，且相对 BASE 仍 +1；(b) `features/research_cases.py:56-66` 仍依赖 9 个 views 子模块；(c) 既有 views SCC 未消除（`regression.py:60`）；(d) comparison depth 8 |
| 可读与复杂度 | 45 | 55 | **55（不变）** | production 行、函数数、最大 metric 109、>15 共 53、depth 8、dashboard 425/4/1 **全部零变化**（§6.1）。本次增量不含任何复杂度改善 | 负担迁移而非消除：`render_overview` 753 行 / M109；六个 renderer 的新 >15 / depth>5 仍无逐项理由 + 直接测试对应表 |
| 复用 | 80 | 90 | **90（不变）** | 唯一 `compute_pair_research`（`research.py:1457`）、唯一 `resolve_latest`（`vintage.py:229`）、唯一年度内核（`aggregation.py:182`）、唯一 `PROVIDER_BINDINGS`（`adapters.py:96`）本人逐一确认在 HEAD 存在；对象身份 11 项 `is` 全通过（§4.5）；monkeypatch 隔离正确（§4.6）；3 组 / 7 处克隆三点不变 | `views/assembly.py:82-92` 较弱 latest 策略仍在；`annual_comparison.py:50` **仍用旧式 `from macropulse.analysis import aggregation`** → 修复**未系统化**，同类拼写在他处留存 |
| 测试可维护性 | 75 | 85 | **87.5（+2.5）** | **升**：(1) 新 AST 守卫经**反向验证**确能抓 R09 缺陷（§5.1），非子串、含嵌套/别名/星号/相对形式；(2) 哨兵会话**从不可达变为可达且 fail-closed**——点击前无 JSON/无敏感信息、unavailable 两条产品路径均真实失败（探针 P11/P12/P13）、固定 1200ms 睡眠移除；(3) 聚焦 512 passed + 9 passed（本人实跑）。**降/抵**：本人 39 例探针中 **13 例真实缺口**（归并 G1–G8），其中 G1 信封回退面被 R10.1 扩大；M2 完成度守卫仍松（23/24 vs 25）；移动端诊断零覆盖；110 处静态睡眠仍在；64 行子串断言残留于 19 文件；numpy/pandas 未声明 | T2 PARTIAL、T3 OPEN、G1–G8、无多进程竞态测试、无列类型 parity 测试 |

```
BASE   = (55 + 45 + 80 + 75) / 4 = 255   / 4 = 63.75
R09    = (80 + 55 + 90 + 85) / 4 = 310   / 4 = 77.50
R10.1  = (80 + 55 + 90 + 87.5)/4 = 312.5 / 4 = 78.125
```

### 7.3 可扩展性子项

| 子项 | BASE | R09 | **R10.1（本人）** | 依据 | 缺口 |
|---|---:|---:|---:|---|---|
| 供应商适配 | 65 | 90 | **90（不变）** | `adapters.py:96 PROVIDER_BINDINGS`、`:104 binding_for`、`:112 register_binding` 本人确认在 HEAD；R10.1 diff 未触碰 `connectors/` | 位置参数 only；`register_binding` 原地改模块级 dict 无不可变护栏；新持久化 source 仍需治理 |
| 资产身份 | 40 | 50 | **50（不变）** | `db/models.py:206 uq_observation_identity` 本人确认仍为宏观唯一键；`src/` 零 instrument/issuer/listing/venue；合成模型仍在 `tests/` | **50 = 仅调用方自律**；A6 生产仍 OPEN；**不计为已交付能力** |
| 研究引擎复用 | 80 | 90 | **90（不变）** | frozen `ResearchRequest`（`research.py:1227`）/`PairResearch`；唯一入口 `:1457`；`sample_identity:1582` / `research_manifest:1594` / `manifest_json:1683` 本人确认在 HEAD 且行号未漂移；512 聚焦测试全绿 | 容器仍 list/dict，类型级不可变未强制；pairs CSV 仍无 indicator_id；indexing/replay/revisions/vintage_archive 下沉仍 defer |
| 界面扩展 | 67 | 85 | **87.5（+2.5）** | **升**：R10 在本子项明列的缺口"冒烟 harness 无法触达新的点击门控诊断（N3）"**已闭合**——`smoke_browser.js:7286-7298` 现能识别按钮、点击、等待结果或 unavailable 并真实失败（本人探针证明）。`ui/navigation.py:10 TAB_LABELS`、入口 425 行纯组合根 unchanged | renderer 体量偏大（overview 893 行 / span 753 M109；comparison depth 8）；`PROFILE_REGISTRY`（`dashboard.py:120`）仍是死赋值（本人复核全仓 1 次）；新增 TAB 仍需改入口分派；**移动端诊断路径零覆盖（G7）** |

```
BASE   = (65 + 40 + 80 + 67) / 4 = 252   / 4 = 63.00
R09    = (90 + 50 + 90 + 85) / 4 = 315   / 4 = 78.75
R10.1  = (90 + 50 + 90 + 87.5)/4 = 317.5 / 4 = 79.375
```

### 7.4 总体五组件

| 组件 | BASE | R09 | **R10.1（本人）** | 依据 |
|---|---:|---:|---:|---|
| 可维护性 | 63.75 | 77.50 | **78.125** | §7.2 |
| 可扩展性 | 63.00 | 78.75 | **79.375** | §7.3 |
| 研究完整性 | 72 | 85 | **85（不变）** | 命名年度策略 `aggregation.py:52-54`、`resolve_latest` `vintage.py:229`、`VintageConflictError:75`、`confirmed_publication`（`publication.py`，`aggregation.py:48` 导入）本人确认在 HEAD；512 聚焦 parity/pairing/regression/annual 全绿。**缺口未变**：`views/replay.py:33-37` 仍按 UTC **日**截断（无盘中）；真实数据 release_time == retrieval_time 的检索代理状态未变；`assembly.py:82-92` 较弱策略仍在 |
| 运行防护 | 75 | 85 | **85（不变）** | `briefing/guard.py:167 PaidPolicy`、`:133` advisory-lock key、`api/briefing.py:107-112` 闭合错误面 `{error_code, correlation_id}` 本人确认在 HEAD；点击门控服务端诊断 `provenance.py:758-763` 未变。**升的因素**（哨兵点击前零泄漏现已被 harness 断言）**被本人探针发现的 G2/G3/G5 脱敏缺口抵消**，故不上调。缺口未变：无总时限 watchdog、无 `pending_reconcile` 对账 worker、竞态测试为 5 线程而非多进程 |
| 验证覆盖广度 | 75 | 85 | **85（不变）** | 本人实跑 9 + 512 passed / 5 DB-skipped；tests +22 行 / +1 函数；Main-run 全套 3371 passed（**引用为 Main-run，非本人证据**）。**不上调的理由**：完整浏览器运行与全套均为 Main 单飞门禁、本人 NOT-EXECUTED；T3 110 睡眠未变；M2 完成度守卫仍松；移动端诊断零覆盖；G1 假阳性面扩大 |

```
BASE   = (63.75  + 63.00  + 72 + 75 + 75) / 5 = 348.75 / 5 = 69.75
R09    = (77.50  + 78.75  + 85 + 85 + 85) / 5 = 411.25 / 5 = 82.25
R10.1  = (78.125 + 79.375 + 85 + 85 + 85) / 5 = 412.50 / 5 = 82.50
```

### 7.5 三评分汇总

| 评分 | 原始审计 @a15316c | BASE @809d8ba | R09 @d6442a8 | **R10.1 @b2420af（本人）** | Δ(R09→R10.1) |
|---|---:|---:|---:|---:|---:|
| **架构（总体）** | 70 | 69.75 | 82.25 | **82.50** | **+0.25** |
| **可维护性** | 65 | 63.75 | 77.50 | **78.125** | **+0.625** |
| **可扩展性** | 63 | 63.00 | 78.75 | **79.375** | **+0.625** |

### 7.6 关于分数的明确声明

1. **85+ 目标未达成。** R10.1 总体 **82.50 < 85**；可维护性 78.125 < 85；可扩展性 79.375 < 85。本人**不会**为凑 85 上调任何子项。
2. **+0.25 / +0.625 完全不具统计意义。** 本人列出它只为算术透明。**正确解读是：本次修复增量在架构评分上不可分辨。** 它是一个正确、狭窄、低风险的拼写 + 测试 + harness 修复，**不是**架构改善。
3. **本人明确拒绝把 "SCC 2→1" 折算成模块边界加分**，因为口径 (ii) 边集零差分（§4.2）。若仅凭口径 (i) 上调，即为口径套利。
4. **分数上升不等于可发布。** 发布判断由 §8 矩阵与 §3.3 / §4.3 的缺口决定，不由分数决定。

---

## 8. A7 · 15-ID 审计矩阵（本人架构侧状态）

> 复用规则遵守声明：凡标 **REUSED-VERIFIED** 者，本人已 (a) 确认所引符号在 HEAD 存在（行号见下），(b) 确认 R10.1 diff（恰 4 文件、`smoke_browser.js` 仅 1 hunk 于 `runSentinelSession`）**未触碰**该目标，(c) 原证据有明确方法/结果/可追溯性，(d) 该项**不是**必须在新候选上重跑的集成门禁。凡属集成门禁（全套 pytest、完整浏览器、CLI/DB 生命周期）一律标 NOT-EXECUTED 或引用为 Main-run。

| ID | 本人状态 | 证据（path:line @ HEAD `b2420af`） | 标签 | 残余风险 | 闭合条件 |
|---|---|---|---|---|---|
| **A1** 分页静默截断 | **VERIFIED（架构侧）** | `views/client.py:205 _get_all`、`:216-226`（先锁首个总数、拒绝提前空页、offset 按实际页长前进）；R10.1 未触碰 `views/` | REUSED-VERIFIED（符号已核） | 同总数内容替换仍依赖 R04 revision pin；跨请求快照一致性属集成门禁 | 混批并发 + 同 URL 换库的集成回归（Main 拥有） |
| **A2** 页面编排集中 | **VERIFIED（架构侧）** | `app/dashboard.py` **425 行**、函数 metric 之和 **4**、最大深度 **1**、entry fan-out **18**（本人实测）；`ui/navigation.py:10 TAB_LABELS`；六 renderer 在 `ui/renderers/` | REPRODUCED（度量）+ REUSED-VERIFIED（结构） | 分支负担迁移进 renderer（comparison depth 8、overview M109）；新增 TAB 仍需改入口分派 | renderer 复杂度逐项理由 + 直接测试对应表；tab 注册表 |
| **A3** 同一案例重复计算 / 配套功能契约 | **PARTIAL** | 唯一 fit 点 `analysis/research.py:1457 compute_pair_research`（本人确认行号未漂移）；`features/research_cases.py:56-66` 仍 import **9 个 views 子模块**；`features/result.py` 容器仍 list/dict | REPRODUCED | 参数映射分散仍可能随维护分叉；类型级不可变未强制 | 一次计算多视图消费的契约测试 + 容器类型级冻结 |
| **A4** 缓存粒度 / **配套诊断绕过查询服务** | **PARTIAL（配套已 VERIFIED，主项仍 PARTIAL）** | **配套**：`provenance.py:752-763` 服务端 + 点击门控；`api/snapshot.py:119-139` allowlist；`ops/db_sentinel.py:58-86` 脱敏；**harness 现已可达并 fail-closed**（`smoke_browser.js:7286-7298`，本人探针 P11/P12/P13/P14/P15 全 REJECT）。**主项**：`views/fetch.py:73 CACHE_TTL=60`、`:83,95 @st.cache_data(ttl=…)` 仍在 | NEWLY-EXECUTED（配套）+ REUSED-VERIFIED（主项符号） | **G1–G5 脱敏/回退缺口**；**G4 默认 null pin 不校验 count/head**；**G7 移动端零覆盖**；TTL 仍为次要时间界 | 修 G1/G2/G3/G4/G7；批次号显式进入所有分页与缓存键 |
| **A5** 供应商双处分派 | **VERIFIED（架构侧）** | `connectors/adapters.py:96 PROVIDER_BINDINGS`、`:104 binding_for`、`:112 register_binding`；R10.1 未触碰 `connectors/`、`ops/refresh.py` | REUSED-VERIFIED（符号已核） | 位置参数 only；`register_binding` 无不可变护栏 | kwargs 分派 + 不可变注册表护栏 |
| **A6** 观察值身份限于宏观面板 | **OPEN** | `db/models.py:206 uq_observation_identity` 仍为宏观唯一键；`src/` 零 instrument/issuer/listing/venue；合成模型仅在 `tests/r09_market_fixture.py` | REPRODUCED | **仅测试设计，持久化未批准**；不计为生产能力 | 同国同日双证券 + 外汇独立注册的生产 schema 与迁移（需授权） |
| **E1** 发布日与可交易时间 | **OPEN（日内）** | `views/replay.py:33-37` 明写 cutoff 为 **UTC DATE（DAY precision, INCLUSIVE）**；`analysis/publication.py confirmed_publication` 经 `aggregation.py:48` 贯通 | REPRODUCED | 盘前截止若复用日终规则会看到同日稍晚发布；真实数据仍为检索代理 | 来源 + 可信度 + UTC 时点截止（生产日内模式未授权） |
| **E2** 年度均值口径与元数据 | **VERIFIED（架构侧）** | `analysis/aggregation.py:52 POLICY_PARTIAL_OBSERVED`、`:53 POLICY_COMPLETE_12`、`:54 ANNUAL_POLICIES`、`:182 annual_means`；`views/annual_comparison.py:50` 委托同一内核；本人 512 聚焦测试含 annual/parity 全绿 | NEWLY-EXECUTED + REPRODUCED | `annual_comparison.py:50` **仍用旧式包导入拼写**（修复未系统化）；两政策不可无标签互换 | 把 :50 改为直接子模块导入，或按 §4.3(b) 惰性化 facade |
| **E3** 导出无法可靠关联 | **PARTIAL** | `research.py:1582 sample_identity`、`:1594 research_manifest`、`:1683 manifest_json`（本人确认存在、行号未漂移）；manifest 分离 code/snapshot/双 CSV 哈希 | REUSED-VERIFIED（符号已核）+ NEWLY-EXECUTED（parity 测试） | pairs CSV **仍无 indicator_id**，关联只经 manifest；完整重建需上游留存 | CSV 内嵌样本标识或强制 manifest 同行交付 |
| **E4** 同版本冲突依赖顺序 | **PARTIAL** | 唯一 `analysis/vintage.py:229 resolve_latest` + `:75 VintageConflictError` 闭合词表；**但 `views/assembly.py:82-92` 仍保留另一套 `newest_by_period` 逐期比较**（本人读取确认） | REPRODUCED | 展示层较弱策略与内核策略并存，来源优先级仍需研究者确认 | 展示层委托 `resolve_latest`，或明确声明其为"仅展示标记、不参与选择" |
| **T1** 测试库目标不一致 / 重复初始化 | **VERIFIED（守卫设计侧）** | `tests/conftest.py:1-31` fail-closed 三变量守卫、`tests/refactor_db_guard.py` 存在；本人实测三变量全缺时 DB 用例**跳过而非静默通过**（5 skipped，原因明文） | NEWLY-EXECUTED（跳过行为）+ REUSED-VERIFIED（守卫设计） | **本人未执行任何 DB 路径**；per-worker 复用/真实提交/迁移矩阵属 Main 门禁 | Main 在一次性守卫库上重跑守卫矩阵（本人 NOT-EXECUTED） |
| **T2** 源码断言重复 | **PARTIAL** | 中央 AST 检查器 `tests/test_import_boundaries.py:29-50 _roots_from_source`、`:86-117` 自检 + 正对照、**`:120-139` 新守卫（反向验证通过）**；**但残留 64 行子串断言 / 19 文件**，例如 `tests/test_replay_views.py:471-473`、`tests/test_briefing_text.py:304-306,314-316,322-324`（含 `assert "caption" not in src` 这类可被注释误判的宽子串） | NEWLY-EXECUTED | 子串断言可误判注释/漏掉 from 导入；新守卫**只覆盖口径 (i)**（§5.5） | 把残留子串断言迁到中央 AST 检查器；新守卫补口径 (ii) 或按 §4.3 显式钉住口径 |
| **T3** 浏览器等待与路径重叠 | **OPEN（实质未变）** | `await page.waitForTimeout(` 静态调用点 **R09 111 → HEAD 110**（本人 `grep -c`）；哨兵自身 1200ms 已移除，但 `clickTab:542` 的 **2500ms 仍在且被哨兵会话 `:7270` 调用**；`STEP_TIMEOUT` 两点同为 `:438 = 60_000`，**无超时膨胀** | REPRODUCED | 固定延迟掩盖失败/拉长墙钟；冷启动配置重叠 | 以状态等待替代全部静态睡眠；保留 U12 跨页对账、移动端、资源失败与付费隔离路径 |
| **S1** 付费调用边界与超时预算 | **VERIFIED（架构侧）/ PARTIAL（总时限）** | `briefing/guard.py:167 PaidPolicy`、`:133` advisory-lock key、`:81 PaidPolicyError`；`api/briefing.py:107-112` 闭合错误面；R10.1 未触碰 `briefing/`、`api/` | REUSED-VERIFIED（符号已核） | **无总时限 watchdog**、**无 `pending_reconcile` 对账 worker**（R10 已记，本人确认相关符号未被 R10.1 触碰）；竞态测试为 5 线程非多进程 | 统一截止时间 + 对账 worker + 多进程竞态测试（Main 门禁） |
| **S2** 上游详情进入响应 | **VERIFIED（架构侧）** | `api/briefing.py:112 detail={"error_code": exc.code, "correlation_id": correlation_id}`（本人读取确认闭合面）；`:203 error_code="llm_transport_error"`；R10.1 未触碰 | REUSED-VERIFIED（符号已核） | 外部日志平台不在本验证范围；`ops/logging_setup.py` 通用序列化需同一脱敏策略 | 错误回显标记在日志/API/UI/持久化四处为零的集成回归 |

**矩阵小结**：15 项中本人给 **VERIFIED 7**（A1、A2、A5、E2、T1、S2，以及 S1 的架构侧——S1 的总时限子项仍 PARTIAL）、**PARTIAL 5**（A3、A4、E3、E4、T2）、**OPEN 3**（A6、E1、T3）。
**R10.1 真正改变状态的只有 A4-配套（N3 闭合）与 T2（+1 个反向验证通过的 AST 守卫）。** 其余一律未被该增量触碰。

---

## 9. 分歧记录（保留，不磨平）

### 9.1 与实现者报告 `evidence/R10.1/checks.md` 的分歧

| # | 实现者主张 | 本人实测 | 分歧性质 |
|---|---|---|---|
| D1 | `:9` "R10 Main AST/Tarjan scan reused on BASE, R09 and the candidate. SCC counts 1 → 2 → 1. **The analysis/research SCC is gone.**" | 口径 (i)：1→2→1 **成立**；口径 (ii)：**7→8→8**，且 R09→R10.1 **边集零差分**，analysis 分量成员完全相同 | **实质分歧（口径未声明）**。"gone" 仅在最长前缀解析下成立；运行时父包初始化边未变。本人**不采纳**无口径限定的 "gone" |
| D2 | `:7` "It waits for a visible result or an unavailable message, reads nested service data or viewer markup, and retains alias, count, head and sanitization checks." | 等待与 unavailable **成立且加强**；但"reads nested service data"只支持**一层**，且正则回退**跨对象/跨嵌套**（P19/A14/A16 假阳性）；"retains … count, head" 在**默认 null pin 下不校验**（A04b/A05b） | **部分主张过宽**。本人保留 G1/G4 |
| D3 | `:7` "No timeout increase. No changes to U10." | **完全成立**（`STEP_TIMEOUT` 两点同值同行；diff 单 hunk；`runU10Session` 零命中） | **无分歧**，本人独立复核通过 |
| D4 | `:8` "The AST regression checks absolute and relative imports back into the facade and public object identity." | **成立**（20 例中捕获 12 种，含 `node.module is None`）；但**不覆盖** `import a.b.c` / `from a.b import c` 的父包边（4 例）与动态导入（1 例）；identity 断言在 R09 缺陷在位时**亦通过** | **主张成立但范围被高估的风险**。本人明确：identity 部分对抓环零增值 |
| D5 | `:14` "Import boundaries 9 passed." | 本人实跑 **9 passed in 0.28s** | **无分歧**（本人 REPRODUCED，非采纳） |
| D6 | `:14` "R10 env1 pins reused, 16,065 normalized observations and head c3d4e5f6a7b8." | 本人复核 `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10/pins-env1.json:773-777` sentinel = `{alias:"r10-env1", normalizedObservations:16065, alembicHead:"c3d4e5f6a7b8"}` —— **输入一致**；但该次运行本身本人未重跑 | **输入 REUSED-VERIFIED；运行结果 NOT-EXECUTED** |
| D7 | `:15-16` 完整浏览器 25 sessions / 239 steps / exit 0 / 1226.82s；全套 3371 passed / 210.01s | 本人**未运行**二者（Main 单飞门禁）。Main 本轮告知全套 3371 passed / 258.39s / exit 0，浏览器正在运行 | **NOT-EXECUTED（本人）**；引用为 Main-run / 实现者主张，**不作为本人证据** |
| D8 | `:13` "Repository-wide Ruff still reports 18 findings and 54 files requiring formatting." | 本人未跑 ruff（非架构侧必要项）。Main 本轮告知 18 findings、54 files would be reformatted / 478 already formatted，并把 +5 分母差精确归因于 5 个新 Markdown 文件 | **NOT-EXECUTED（本人）**，引用为 Main-run |
| D9 | `:56` "Cleanup passed 9 checks. Both temporary services stopped and the R10.1 clone was dropped." | 本人未执行清理核验（不拥有 DB/服务生命周期） | **NOT-EXECUTED** |

### 9.2 与 R10 Agent A 报告的分歧 / 更正

| # | R10 记载 | 本人实测 | 性质 |
|---|---|---|---|
| D10 | R10 §3.3 把 SCC2 分类为"打包边，不是已证明的运行时循环"，并记为 N6（不阻断） | **本人同意该分类**，并进一步证明：R10.1 **未消除**该运行时包边（口径 (ii) 零差分）。R10 的分类正确，但 R10.1 的"修复"叙事超出了该分类所能支持的范围 | **一致 + 本人加强** |
| D11 | R10 未测口径 (ii) | 本人补测：BASE 7 / R09 8 / R10.1 8 | **本人新增口径**（R10 的缺口，非错误） |
| D12 | R10 记 M2 在 `smoke_browser.js:7493` / `:7508-7526` | HEAD 实测为 **`:7501-7502` / `:7505-7539`**（哨兵净增 8 行导致下移）；**缺陷持续** | **行号更正**，事实一致 |
| D13 | R10 记 `features/research_cases` 依赖 **10** 个 views 模块 | 实为 **9 个子模块 + 1 个包节点 = 10 个导入目标** | **口径澄清**，非事实分歧 |
| D14 | R10 记子串断言残留 **48 行 / 约 19 文件** | 本人模式得 **64 行 / 19 文件** | **口径差异**（本人模式含正向 `in` 断言），T2 PARTIAL 结论一致 |
| D15 | R10 记 `inspect.getsource` **27 行** | 本人 **26 行 / 19 文件** | 计数边界差异，方向一致 |
| D16 | R10 Agent A 的 dashboard metric **450→22**、最大函数 metric **81→99**、>15 **47→59**、峰值深度 **9→2** | 本人（Main 兼容定义）：dashboard 函数 metric 和 **121→4**、最大 **77→109**、>15(prod) **41→53**、峰值 **6→8** | **口径不同，方向一致，绝对值不可比**。本人**不主张**自己的绝对值取代 R10 的；两者并列呈现 |
| D17 | Main `arch-metrics.json` BASE `max_func_metric: 1` | 本人 **77**，且 Main 同一 JSON 的 `top5_by_metric` 首项亦为 77 | **Main 扫描器排序键缺陷**（`spans.sort(reverse=True)` 后取 `[0][1]`）。本人**否定该字段**，支持 R10 Agent A 的 77 |
| D18 | Main 扫描器相对导入 `base = pkg if ispkg else pkg` | 对包 `__init__.py` 内 level=1 相对导入会错一层 | **Main 扫描器潜在缺陷**；本轮未改变 SCC 结论（views 包用绝对导入），但应修 |
| D19 | R10 Agent A 三评分 82.25 / 77.50 / 78.75，85+ 未达成 | 本人 R10.1 = **82.50 / 78.125 / 79.375**，85+ **仍未达成**；Δ ≤ 0.625，**不具意义** | **框架口径相同，R10.1 列本人独立重导**；结论一致 |

### 9.3 本人新发现汇总（按严重度）

| ID | 发现 | 严重度 | 阻断发布？ |
|---|---|---|---|
| **N-A1** | **口径 (ii) 下 R09→R10.1 边集零差分；analysis 包环未消除，相对 BASE 仍 +1 SCC。"No new cycle" 门禁结果依赖一条未写入 `QUALITY_GATES.md` 的解析规则，且新测试把该规则固化** | **P2 / 中（治理）** | **不阻断功能**；但**阻断"环已消除"这一验收叙事**。须按 §4.3 (a) 或 (b) 闭合 |
| **N-A2** | 哨兵 harness 正则回退跨对象/跨嵌套 + R10.1 新增 `?? parsed` 信封回退 → 降级 payload 配任意处回声字段可判绿（P19/A14/A16） | **P2 / 中** | 不阻断（需产品侧回归才可触发）；应修 |
| **N-A3** | 默认 null pin 下 count/head 零校验（A04b/A05b）→ 忘带 pins 文件即静默绕过"对照已验证 pin" | **P2 / 中** | 不阻断；应改为 fail-closed 要求非 null pin |
| **N-A4** | **M2 持续**：完成度守卫 23/24 vs 实际 25 会话；报告 flag 缺 u167 | **P2 / 中** | 不阻断；少跑会话仍可判绿，应修 |
| **N-A5** | **移动端诊断路径零覆盖**（契约第 12 项 OPEN） | **P2 / 中** | 不阻断；应补 |
| **N-A6** | 脱敏正则漏带驱动后缀 DSN / `user:pass@host` / 其他 scheme / 完整主机名 / `username`（A01/A07/A08/A09/A10/A15） | P3 / 低中 | 不阻断；纵深防御应补 |
| **N-A7** | `host_tail` 缺失或非字符串时零断言（A02/A03） | P3 / 低中 | 不阻断 |
| **N-A8** | 修复未系统化：`views/annual_comparison.py:50` 仍用旧式包导入拼写 | P3 / 低 | 不阻断 |
| **N-A9** | 新测试用 `facade.__name__` 而非 `research.__package__`；隐式依赖 `importlib.util` 已被他处加载 | P3 / 低 | 不阻断 |
| **N-A10** | Main 扫描器 `max_func_metric` 排序键缺陷（BASE 输出 1，自相矛盾）；相对导入包感知缺陷 | P3 / 低（度量工具） | 不阻断；本人已用独立实现规避 |
| **N-A11** | **N4 持续**：`numpy`（`tests/test_regression.py:34`）与 `pandas`（`tests/test_briefing_lab.py:43`）未在 `pyproject.toml` 声明 | P3 / 低 | 不阻断；全新 `[dev]` 安装会失败 |
| **N-A12** | `PROFILE_REGISTRY`（`app/dashboard.py:120`）死赋值持续（全仓 1 次） | P3 / 低 | 不阻断 |
| **N-A13** | 数值 pin 严格类型比较 + 误导文案（A11：`16065 != pinned 16065`） | P3 / 低 | 不阻断；fail-closed 但排障困难 |

**本人未发现任何 P0 / P1 级新缺陷。** 未发现被删除的既有断言、被放宽以让错数据通过的匹配规则、超时膨胀、硬编码成功或被跳过的错误态。

---

## 10. 局限与 NOT-EXECUTED 清单

| 项 | 状态 | 原因 |
|---|---|---|
| 完整 pytest 套件 | **NOT-EXECUTED** | Main 单飞门禁。Main-run 结果（3371 passed / 258.39s / exit 0）仅作引用 |
| 完整浏览器 harness / 任何浏览器启动 | **NOT-EXECUTED** | Main 单飞门禁，且 Main 告知正在运行。本人只做**静态代码核验 + 仓库外纯逻辑探针** |
| 任何数据库创建/写入/删除、任何服务启停 | **NOT-EXECUTED（按红线禁止）** | Main 拥有全部 DB/服务生命周期；两个外部用户服务（:8000 pid 10402、:8001 pid 88335）未被触碰 |
| `test_vintage_control.py:201,253,284,303,308`（5 例） | **NOT-EXECUTED** | 需本人不拥有的守卫一次性库；fail-closed 跳过，原因明文 |
| 真实 provider / 付费模型 / 任何网络出口 | **NOT-EXECUTED（零 egress）** | 红线 |
| installed-wheel 证明（G18） | **NOT-EXECUTED** | Main 正在做；本人仅复核 `pyproject.toml version="0.1.6"` 与 Main 告知的 0.1.5 skew |
| ruff check / format | **NOT-EXECUTED** | 非架构侧必要项；引用 Main-run（18 findings / 54 files） |
| 清理 9 检查、临时服务停止、clone 删除 | **NOT-EXECUTED** | 不拥有该生命周期 |
| 哨兵会话的**真实浏览器点击**与 pins 对照运行 | **NOT-EXECUTED** | 本人以逐字拷贝的纯逻辑探针替代；真实 DOM/Streamlit 渲染时序未验证 |
| Streamlit `stJson` 在 `visible` 触发时是否已完整写入 | **NOT-EXECUTED** | 需真实浏览器；本人仅指出该风险为 fail-closed（假阴性而非假绿） |
| 动态导入 / `importlib` / `__import__` 运行时边 | **NOT-EXECUTED（静态口径已声明不含）** | 与 R10 及 crosswalk 口径一致 |
| 近似文本克隆（非精确 AST） | **NOT-EXECUTED** | 与 R10 口径一致，仅测精确 AST 体相等 |
| JS 依赖与条件路径的活性证明 | **NOT-EXECUTED** | 只计声明数，未证明全部活跃 |
| 多进程竞态、列类型 parity、盘中模式 | **NOT-EXECUTED** | 属 Main / 后续单元；本人仅确认相关缺口在 HEAD 仍在 |
| 原仓库 `/Users/henryliu/Developer/macro-pulse` | **未 cd 进入、未修改** | 仅只读读取 `prompts/MacroPulse_Refactor/AUDIT_CROSSWALK.md` 与 `QUALITY_GATES.md` |
| Main 的 `R10/checkout-base`、`checkout-prev`、`R10.2/checkout-cand` | **只读** | 本人用 `checkout-base`/`checkout-prev` 仅做**文件集差分**以定位模块数差异；未写入。本人自己的物化树在 `R10.2/A/tree-BASE`、`tree-R09` |

**口径局限声明**：本人的 SCC/边结论**完全取决于 §1.1 声明的两种解析口径**。本人**不主张**其中任一是"唯一正确"的；本人主张的是**门禁必须显式选定并写明其一**，否则 "SCC 2→1" 不可作为验收结论。本人的复杂度绝对值与 R10 Agent A 的绝对值**不可直接比较**（定义不同），只主张方向与结论。

---

## 11. 签署

> **本人以 R10.2 独立架构与修复审计代理（Agent A）身份签署本报告。**
>
> 本人声明：本人**未实现**本次验收范围内任何代码、测试、迁移、配置或证据；本报告的**全部度量由本人本轮从 Git 对象独立重算**（独立扫描器 `…/R10.2/A/scan.py`，三点同一算法、同一口径），全部判断由本人独立形成；本人**未采纳**实现者 `evidence/R10.1/checks.md` 的任何数字作为本人证据；本人**未运行**完整 pytest 套件、浏览器 harness、数据库、网络、付费 API 或任何服务；本人**未做任何 git 状态变更**；本人**未修改**任何既有仓库文件，`evidence/R10.2/independent-audit.md` 是本人唯一的仓库写入；本人**未输出**任何凭据、连接串、含机密 URL、完整主机名或原始 env dump。
>
> **两项修复的本人裁定：**
> 1. **循环依赖修复 = PARTIAL。** 导入拼写正确、公共面逐字节兼容、11 项对象身份成立、monkeypatch 隔离正确、19/19 冷导入两序皆通过、512 聚焦计算测试全绿。**但口径 (ii) 下 R09→R10.1 边集零差分，运行时包环未消除**；"SCC 2→1" 仅在未声明的最长前缀口径下成立。新 AST 守卫经反向验证**确能抓 R09 缺陷（R09 FAIL @ research.py:74 / HEAD PASS）**，但它把口径 (i) 固化进套件，**不是**环检测器；其 identity 断言在缺陷在位时亦通过。
> 2. **浏览器诊断契约修复 = PARTIAL（增量本身净加强）。** 12 项中 7 VERIFIED / 4 PARTIAL / 1 OPEN。**无任何既有断言被无替代删除、无匹配规则被放宽、无超时膨胀（`STEP_TIMEOUT` 两点同值）、U10 未被触碰**；旧 unavailable 正则对真实产品措辞**从不触发**，R10.1 修复了该空转守卫；1200ms 固定睡眠被事件等待替代（残余风险为 fail-closed 抖动，非假绿）。**但本人 39 例探针发现 13 例真实缺口（归并 G1–G8，另 1 例 A06 属产品设计行为）**，其中 G1 的跨对象正则回退为既有、其信封回退面被 R10.1 的 `?? parsed` 扩大；G4 默认 null pin 不校验 count/head；G7 移动端零覆盖；G8（R10 M2）完成度守卫与 u167 flag 缺失持续。
>
> **双口径 SCC（本人独立测量）：(i) deepest BASE 1 / R09 2 / R10.1 1；(ii) parent-inclusive BASE 7 / R09 8 / R10.1 8。**
>
> **本人三评分：架构（总体）82.50 / 可维护性 78.125 / 可扩展性 79.375。85+ 目标未达成。Δ(R09→R10.1) ≤ 0.625，不具统计意义；正确解读是本次增量在架构评分上不可分辨。分数用于排序，不用于发布判定。**
>
> **本人未发现 P0 / P1 级新缺陷。13 项新发现（N-A1…N-A13）均为 P2 / P3，不阻断功能，但 N-A1 阻断"环已消除"这一验收叙事。**
>
> 签名：Agent A（R10.2 Independent Architecture & Repair Auditor）
> 候选：`b2420af9f9d4b0c7534d104b686c929851e8b403`（parent `d6442a8469857ad7512720be4a4b0ceb2b410ac8`）
> 开始 UTC：2026-12-18T06:35:09Z
> 结束 UTC：2026-12-18T07:02:10Z
> 唯一仓库写入：`/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/independent-audit.md`
>
> **写入后只读复核（REPRODUCED，`date -u` = Fri Dec 18 07:02:10 UTC 2026）**：
> `git rev-parse HEAD` = `b2420af9f9d4b0c7534d104b686c929851e8b403`；`git rev-parse HEAD^` = `d6442a8469857ad7512720be4a4b0ceb2b410ac8`（**ref 未移动**）；
> `git status --porcelain -- src app tests scripts migrations pyproject.toml` **空**；
> `git diff --cached --stat` **空**；
> `git status --porcelain` 恰为 ` M SESSION_STATE.md / STATUS.md / TASKS.md / docs/CoBuildLog.md / docs/decisions.md` + `?? evidence/R10/`（既有）+ `?? evidence/R10.2/`（本人唯一新增）。
> **本人未改动任何既有文件，未产生任何 staged 变更，未触碰任何 ref。**
