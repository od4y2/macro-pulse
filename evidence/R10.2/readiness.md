# R10.2 · 独立复验就绪报告（Main）

> **单元**：R10.2 · MODE A 独立复验 + 补齐 R10 未完成门禁
> **候选**：`b2420af9f9d4b0c7534d104b686c929851e8b403`（R10.1，本地提交，未 push / 未 tag）
> **签署时间**：2026-12-18（UTC）
> **本文件不重写 R10 首次 HOLD 报告。** `evidence/R10/` 与 `evidence/R10.1/` 全部原样保留，
> 其 SHA-256 在本轮任何写入之前已捕获，并在收尾时复核未变（见 §6）。

---

## 0. 授权与范围

### 0.1 本轮授权

用户正式授权 **仅 R10.2**：独立复验 R10.1 的两项直接阻断修复；补齐 R10 全部未完成的强制验收；
重新分级全部技术债与发布风险；完成 R 系列最终验收与**符合条件的** Git checkpoint。
**不实施产品修复，不启动后续开发阶段。**

### 0.2 授权溯源（本轮显式落盘，闭合 R10 的 N8 记录缺口）

R10 首次验收因 HOLD 未创建 commit / tag / push，其 evidence 与五个状态文件至今未提交。
本轮授权**明确接受**该交接状态，并明确：

- 以**经过验证的本地 R10.1 SHA** 作为 R10.2 候选，**允许其尚无远程 tag**；
- 远程历史检查点**仍以 R09 为锚点**；
- **不得**因 R10 没有成功 checkpoint 而要求预先存在 R10 / R10.1 的远程成功标签；
- **不得**清理、覆盖或丢弃已有 R10 HOLD 证据。

本条即 `docs/decisions.md` 未回填部分的**本轮记录**；Main 不追溯改写他人文件。

### 0.3 禁止事项（全程遵守，收尾复核）

禁止修改 `src/`、`tests/`、`scripts/`、`migrations/`、应用配置、原始 prompt package、历史 evidence 内容；
禁止产品修复、schema 变更、生产库写入、Neon / staging 操作、真实模型与 provider 请求、
修改用户原有服务、删除用户文件、泄漏密钥、合并 / 部署 / 发布、force push 或改写历史。
仅清理**本轮创建且经确切身份验证**的临时资源。

---

## 1. 身份核验（执行前，全部 NEWLY-EXECUTED）

| 项 | 期望 | 实测 | 结论 |
|---|---|---|---|
| 工作目录 | 独立重构工作树 | `/Users/henryliu/Developer/macro-pulse-refactor-20261217` | ✓ |
| 工作树性质 | git worktree（`.git` 为文件） | 确认 | ✓ |
| 分支 | `codex/macropulse-refactor-20261217` | 同 | ✓ |
| HEAD | `b2420af9f9d4b0c7534d104b686c929851e8b403` | 同 | ✓ |
| HEAD 父提交 | R09 `d6442a8469857ad7512720be4a4b0ceb2b410ac8` | 同 | ✓ |
| 祖先链 | BASE `809d8ba` → R09 → R10.1 | `merge-base --is-ancestor` 逐段确认 | ✓ |
| R09 远程 annotated tag | 存在 | tag 对象 `085bf9b730c3d2a34e1200a9193da944a3908536`，peeled `d6442a8…` | ✓ |
| R10 / R10.1 / R10.2 标签 | **不应存在** | 本地与远程均无 | ✓（符合预期） |
| 远程分支 | 仍停在 R09 | `origin/codex/macropulse-refactor-20261217` = `d6442a8…` | ✓（R10.1 未 push） |
| 受保护远程 ref | 不动 | `origin/main` `0d2fbbe9…`；`origin/innovationlab-upgrade` `809d8ba3…` | ✓ |
| 本地 `main` ref | 不存在 | 确认无 | ✓ |
| 既有 R10.2 checkpoint | 不应存在 | 无 | ✓ |

### 1.1 交接工作树状态（与授权描述逐项一致）

```
 M SESSION_STATE.md
 M STATUS.md
 M TASKS.md
 M docs/CoBuildLog.md
 M docs/decisions.md
?? evidence/R10/
```

暂存区为空。**无预期范围之外的修改。** 未跟踪目录仅 `evidence/R10/`（R10 HOLD 证据，预期交接物）。

### 1.2 R10.1 修复增量范围（逐行核验的前提）

`git diff d6442a8..b2420af --stat`：**恰 4 文件，+97 / −9**

| 文件 | 变更 |
|---|---|
| `evidence/R10.1/checks.md` | +58（实施者报告） |
| `scripts/smoke_browser.js` | 24 行变更，**单 hunk**，位于 `runSentinelSession` |
| `src/macropulse/analysis/research.py` | **2 行**（1 增 1 删） |
| `tests/test_import_boundaries.py` | +22 |

**产品代码变更仅 1 行**：

```diff
-from macropulse.analysis import aggregation as aggregation_kernel
+import macropulse.analysis.aggregation as aggregation_kernel
```

Main 独立重算三个被改文件 SHA-256，与实施者 `checks.md` 记载**逐一相符**：

- `scripts/smoke_browser.js` `5febe9b7dcfb91a85ddf5588671f87301d3c2e921aab838fad59b83b54a626f1`
- `src/macropulse/analysis/research.py` `e84467b53547522b98d923aa050943bff592bfca5526b16a2ebe3ecce5a3709c`
- `tests/test_import_boundaries.py` `5175c01e29185eaf7278b34b873d85cad682bc10fc64509e45b845618b19b9ab`

---

## 2. 候选代码同一性（禁止验证错版本）

本轮所有门禁均针对 R10.1 候选执行，且**代码来源可证**：

| 用途 | 来源 | 同一性证明 |
|---|---|---|
| 全套 pytest / Ruff / CLI / 完整浏览器 / 计时 | 工作树 `src/` | 每次运行前断言 `macropulse.__file__` 前缀为工作树 `src`；HEAD 断言 `b2420af` |
| G17 BASE↔候选兼容性 | `R10.2/checkout-cand/`（2907 文件） | 逐文件与 `git ls-tree -r b2420af` **ALL_IDENTICAL** |
| G17 BASE 侧 | `R10/checkout-base/`（249 文件） | 逐文件与 `809d8ba` **ALL_IDENTICAL** |
| G18 已安装 wheel | 由 byte-verified 候选 checkout **离线**构建 | `macropulse-0.1.6-py3-none-any.whl` sha256 `2163cdf46c32140576a1b88229aade94dd9dc0a749bcf0beab56cd6346402dbd`；wheelenv 路径**不含**原仓库 `src` |

**已规避的两个假通过陷阱**（R10 已记，本轮复核仍在）：

1. **venv 继承**：统一使用 `~/venvs/mp-dev/bin/python`（3.13.14），不使用 anaconda `python`。
2. **editable 安装劫持**：`__editable__.macropulse-0.1.5.pth` 指向**原仓库** `src`，且已安装 dist 为陈旧的 0.1.5。
   凡需要"已安装包"证据处一律使用**独立 wheelenv**，并断言导入路径不含工作树与原仓库。

---

## 3. 环境与数据（隔离，全部本轮创建）

### 3.1 服务

| 环境 | API | DASH | pid | 数据库 | revision namespace |
|---|---|---|---|---|---|
| env1（主） | 127.0.0.1:8002 | 127.0.0.1:8132 | 89423 / 89426 | `mp_refactor_20261217_r102env1` | `…r102env1.1613075` |
| env2（第二隔离） | 127.0.0.1:8003 | 127.0.0.1:8133 | 92631 / 92632 | `mp_refactor_20261217_r102env2` | `…r102env2.1691648` |

两环境的 alias 分别为 `r102-env1` / `r102-env2`，**互不相同**；`host_tail` 均为 `127.0.0.1`。

**用户原有服务**：R10.2 **未向任何用户原有进程发送信号**。收尾复核：
- 用户 API **:8000 pid 10402 仍在运行** ✅ 未触碰。
- `SESSION_STATE.md` 中 U16.2 时期记录的用户 Streamlit **:8130 pid 96148 在收尾时已不存在**。
  **R10.2 的停止命令只包含 89423 / 89426 / 92631 / 92632 四个经 alias 正向识别的本轮进程**，
  **不含 96148**；该进程的退出时间**未被本轮仪表化**，故 Main **不声称"未触碰"也不声称"由本轮停止"**，
  仅如实记录"收尾时不存在、非本轮命令所致"，提请人工知悉。

**收尾处置**：四个本轮服务经 `MACROPULSE_DB_ALIAS` 正向识别后 **SIGTERM 停止，复核 0 存活**。

### 3.2 数据库（4 个，全部本轮拥有的临时克隆）

`…_r102env1`（Main 主环境）、`…_r102b`（Agent B 独占）、`…_r102env2`（G15 第二环境）、
`…_r102drill`（G16 重建 / G17 兼容性排练）。
**禁止多代理共用同一数据库**：A 全程零 DB，B 独占 `…_r102b`，Main 使用其余三个。

### 3.3 数据指纹（G20 之前，两环境相等）

| 项 | 值 |
|---|---|
| normalized_observations | **16065** |
| raw_observations | 26577 |
| derived_metrics | 3534 |
| countries / indicators | 10 / 15 |
| source_catalog | 15 |
| alembic head | **`c3d4e5f6a7b8`**（单一 head） |
| dataset_generation | **49809** |
| preserved_md5（排除 gdp_real_level / policy_rate_international） | **`4e1bbcfd2207cd05b682cbd60c06cd41`** |

迁移链：`bcc78be651f0 → c9af6b543047 → f2a9c4e71b38 → b7e3f1a9c2d4`(BASE/U16.7 head)
`→ a1b2c3d4e5f6`(r03_paid_ledger) `→ c3d4e5f6a7b8`(r04_dataset_generation)。

### 3.4 写入排序声明（重要）

**env2 的全部只读门禁**（核心浏览器 journeys、身份/隔离、快照/缓存、链路追踪）
**均在 G20 之前**、针对上表指纹完成，跨环境指纹相等在该时点断言成立。
其后 G20 **有意**向 env2 持久化 3 行探针数据（16065→16068，raw 26577→26583，gen 49809→49814），
G21 世代漂移探针再对两环境各净增 +2 世代（行数与 preserved_md5 精确还原）。
**G20 之后不再重新断言两环境 preserved_md5 相等**，因为它已因受控写入而不相等。
详见 `remaining-gates.md` §G20 / §G21 与 `R10.2/main/env2-results.json`。

---

## 4. R10 未完成门禁的逐项核对（对照 `evidence/R10/readiness.md` 第 4 节）

| 门禁 | R10 状态 | R10.2 状态 | 证据 |
|---|---|---|---|
| G15 第二隔离环境 | NOT-EXECUTED | **NEWLY-EXECUTED · PASS** | `remaining-gates.md` §G15 |
| G16 数据库重建与恢复演练 | NOT-EXECUTED | **NEWLY-EXECUTED · PASS** | §G16 |
| G17 BASE↔候选兼容性（五组） | PARTIAL | **NEWLY-EXECUTED · PASS** | §G17 |
| G18 冷导入与安装包兼容性 | PARTIAL | **NEWLY-EXECUTED · PASS** | §G18 |
| G19 双环境完整数据链路 | PARTIAL | **NEWLY-EXECUTED · PASS** | §G19 |
| G20 Provider 追踪（双环境） | PARTIAL | **NEWLY-EXECUTED · PASS** | §G20 |
| G21 并发一致性与模型隔离 | PARTIAL | **NEWLY-EXECUTED · PASS** | §G21 |
| 额外 A · 三次匹配焦点性能 | NOT-EXECUTED（R10 仅 1 次） | **NEWLY-EXECUTED · PASS** | §Extra-A |
| 额外 B · 独立 SQL 重算 | PARTIAL | **NEWLY-EXECUTED · PASS** | §Extra-B |

---

## 5. 方法与证据复用口径

### 5.1 状态标签（每项证据必标）

`REPRODUCED`（本轮亲自重跑并复现）/ `REUSED-VERIFIED`（历史证据，四项复用条件全部核实）/
`NEWLY-EXECUTED`（本轮首次执行）/ `PARTIAL`（部分完成，缺口明列）/ `NOT-EXECUTED`（未执行，不假设通过）。

### 5.2 复用的四个前提（缺一不可）

(1) SHA 与输入数据已核实；(2) 验证目标确认未被 R10.1 触碰；
(3) 原证据有明确方法、结果与可追溯性；(4) 该项**不是**必须在新候选上重跑的集成门禁。

### 5.3 本轮强制重跑（不得以任何历史通过替代）

全套 pytest（1 次）、完整浏览器 harness（1 次）、CLI smoke、Ruff check + format、
全量静态依赖图与 SCC、G15–G21 全部、三次匹配计时、独立 SQL 重算。
**全套 pytest 与完整浏览器未并发执行。**

### 5.4 私有 oracle 缺陷的处理纪律

本轮所有复用脚本**先审查后运行**（安全性、路径、候选身份、数据指纹、断言有效性）。
共发现并修正 **28 项私有 oracle 缺陷（D1–D28）**，全部：

- 先**根因定位**（读源码 / 读 schema / 实测），再修改；
- 在**新的私有副本**中以**声明式精确字符串替换**实施，替换次数断言为 1；
- **一律加严，绝不放宽**；多数修正同时**新增**反 vacuity 断言；
- **绝不**修改产品代码或正式 harness，**绝不**静默豁免。

其中最具代表性的两类：

- **D10 / D26 类（错用指标键）**：`GDPC1` 是 FRED **source code**，不是内部 `indicator_id`
  （`source_catalog` 映射 `fred/GDPC1 → gdp_real_level_usa`）。误用会使查询返回 **0 行 / 空列表**，
  令"多重集相等""并发体一致"等断言**空转通过**。修正后不仅换键，还**新增**非空断言、
  与独立 SQL 计数比对、以及"服务端指标必须恰为预期指标"的断言。
- **D24 类（把产品安全属性误当失败）**：`source_catalog.system` 是**封闭 PostgreSQL enum**。
  原探针用未治理的 `r10probe` 作持久化目标，会被数据库拒绝，从而把**产品的正确拒绝**
  误报为门禁失败。修正为使用**已治理**的 `(system, code)`，并把封闭 enum 转为**正向负探针**取证。

### 5.5 独立性与分工

- **Main**：身份 / 环境 / 数据、统一集成调度、全套 pytest / CLI / 完整浏览器、双环境与 DB 演练协调、
  证据整合与 GO/HOLD、状态文件与 checkpoint。
- **Agent A**（`aef6c32082440934c`）：独占 `evidence/R10.2/independent-audit.md`。
- **Agent B**（`afeba9ac1e31f0ffb`）：独占 `evidence/R10.2/reproduction.md`。
- **无嵌套委派**；A/B 独立于 R10.1 实施人员；**Main 未修改 A/B 任何结论**。
- **分歧一律保留并裁决，不磨平**（见 `debt-register.md` §3）。

---

## 6. 历史证据保护（写入前捕获，收尾复核）

本轮任何写入之前捕获的 SHA-256（`R10.2/main/protected-evidence-before.json`）：

| 文件 | 行数 | SHA-256 |
|---|---:|---|
| `evidence/R10/readiness.md` | 834 | `e80b4661dc63af0512b3b7057e916cb386a623bd5e01ba21d14110faaae27a33` |
| `evidence/R10/architecture.md` | 444 | `6a4a22d8a35f63359294916c842bb1133c5f51a2998a62765e93e30c7914e741` |
| `evidence/R10/independent-audit.md` | 1164 | `b41e0699c5dfef1bfadeb65dee28b8cf5d9c96cb77c0a53ea5291d4db5723f98` |
| `evidence/R10/reproduction.md` | 287 | `8946d2d941551fe714420a33da052ee018e40091b3d9195f4a50a88a1d204036` |
| `evidence/R10.1/checks.md` | 58 | `18a6e92c16f868ac0678217a80eec3101e0ebf11578ae555b7d796bc5feb0eb7` |

收尾复核结果见 `checks.md` §6。**R10 首次 HOLD 报告未被重写，失败历史未被删除。**

---

## 7. 本轮产出清单

正式证据（`/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/`）：

| 文件 | 作者 | 内容 |
|---|---|---|
| `readiness.md` | Main | 本文件：身份、范围、环境、方法、复用口径 |
| `independent-audit.md` | **Agent A（独占）** | R10.1 diff 审计、双口径 SCC、AST 测试反向验证、度量与评分、15-ID 架构侧矩阵 |
| `reproduction.md` | **Agent B（独占）** | 独立数值 oracle、反例、P1/P2/P3 复核、21 项台账、双环境 |
| `architecture.md` | Main | Main 独立 SCC 交叉核验、10 维评分、与 A 的口径关系 |
| `remaining-gates.md` | Main | G15–G21 + 额外 A/B 逐项结果与证据路径 |
| `debt-register.md` | Main | 21 项风险台账、15-ID 关闭矩阵、A/B 分歧裁决、本轮新发现 |
| `checks.md` | Main | 集成门禁汇总、A–G 判定、证据保护复核、清理与 checkpoint 结论 |

私有工作区（**不进入 Git**）：`/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.2/`
（`main/` 全部 JSON 与运行日志、`A/`、`B/`、`checkout-cand/`、`browser-env1/`、`browser-env2/`、`wheel/`）。