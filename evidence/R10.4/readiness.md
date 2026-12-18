# R10.4 · Readiness — 身份、环境、资源与增量完整性

**UNIT R10.4 · MODE A 增量独立复验与收口 · RUN refactor-20261217**
**开工 2026-12-18T09:42:50Z**

---

## 1. 工作目录与 Git 身份（执行前核实，NEWLY-EXECUTED）

| 项 | 实测 | 判定 |
|---|---|---|
| pwd | `/Users/henryliu/Developer/macro-pulse-refactor-20261217` | ✅ 独立重构工作树 |
| worktree 列表 | 原项目 `…/macro-pulse` @ `809d8ba [innovationlab-upgrade]`；本工作树 @ `abf0234 [codex/macropulse-refactor-20261217]` | ✅ 未在原项目执行 |
| branch | `codex/macropulse-refactor-20261217` | ✅ |
| HEAD | **`abf0234d99b80f9d78e82e501faad758ba366822`** | ✅ = R10.3 候选 |
| 祖先链 | BASE `809d8ba` → R09 `d6442a8` → R10.1 `b2420af` → R10.3 `abf0234`，`merge-base --is-ancestor` 三段全部成立 | ✅ |
| R10.3 父提交 | `b2420af…`（= R10.1） | ✅ 单父 |
| R09 annotated tag | 本地对象 `085bf9b730c3d2a34e1200a9193da944a3908536`，类型 `tag`，peeled `d6442a8469857ad7512720be4a4b0ceb2b410ac8` | ✅ |
| R09 远程 tag | 对象 `085bf9b7…`、peeled `d6442a8…` | ✅ 与本地一致 |
| 远程候选分支 | `origin/codex/macropulse-refactor-20261217` = **`d6442a8`（R09）** | ✅ 最后已验证远程锚点 |
| 远程保护分支 | `origin/main` `0d2fbbe9ec3394231bb990376dfd5d8136d10adb`；`origin/innovationlab-upgrade` `809d8ba369dbc51396affc506c9e72c962c2954a` | ✅ 未移动 |
| 本地 R 系列 tag | **11 个**（R01–R09 + R05.1 + R08.1） | ✅ |
| R10 系列 tag | 本地 **0**、远程 **0**（R10 / R10.1 / R10.2 / R10.3 / R10.4 均不存在） | ✅ 与预期交接状态一致，**未伪造历史成功标签** |
| 已存在 R10.4 成功 checkpoint | **否**（`evidence/R10.4/` 开工时不存在） | ✅ 非重复执行 |

**预期交接状态确认**：R10 / R10.2 为 HOLD 未建 checkpoint；R10.1 / R10.3 为已提交本地修复、无远程成功标签。开工时工作树改动 = **恰 5 个 Main 拥有的状态文档**（`SESSION_STATE.md`、`STATUS.md`、`TASKS.md`、`docs/CoBuildLog.md`、`docs/decisions.md`）+ 未跟踪 `evidence/R10/`、`evidence/R10.2/`。**暂存区为空。无预期范围之外的修改。**

---

## 2. R10.3 增量完整性（NEWLY-EXECUTED）

`git diff --name-status b2420af abf0234`：

```
A  evidence/R10.3/checks.md
M  src/macropulse/analysis/__init__.py
A  src/macropulse/analysis/__init__.pyi
A  tests/test_analysis_imports.py
4 files changed, 230 insertions(+), 49 deletions(-)
```

与 Codex 报告的预期文件与行数**逐项一致**。

**Main 独立重算 SHA-256（未采信实施方数字）**：

| 文件 | SHA-256 | 与 R10.3 报告 |
|---|---|---|
| `src/macropulse/analysis/__init__.py` | `7cf0c7e576ce09c617f53e39f992e91c8c047e473965afef40c73133e718db7c` | **MATCH** |
| `src/macropulse/analysis/__init__.pyi` | `1f735b4d758b0f899dd0f3fa3601fe82e4b5a93f5675be7d99a86c32da01de46` | **MATCH** |
| `tests/test_analysis_imports.py` | `b2f6e3df8ed59fbf880fe4197c987222b0c5db7171457ec5de0aba1e10c0a1e2` | **MATCH** |

**禁止项逐条核实（全部为「无」）**：

| 检查 | 命令/依据 | 结果 |
|---|---|---|
| 其他产品代码修改 | `git diff --name-only b2420af abf0234` 全量 | **无**（仅上述 4 文件） |
| schema / 迁移修改 | `git diff --stat … -- migrations/` | **空** |
| 配置修改 | `… -- pyproject.toml app/` | **空** |
| **浏览器 harness 修改** | `… -- scripts/` | **空** |
| **既有测试删除或削弱** | `git diff --name-status … -- tests/` = **仅 `A tests/test_analysis_imports.py`**；`tests/test_import_boundaries.py` 差分空 | **无删除、无削弱** |
| 历史 evidence 篡改 | `git diff --name-only … -- evidence/` = **仅 `evidence/R10.3/checks.md`** | **无** |
| 依赖扫描器 / 质量门禁修改 | 扫描器为私有脚本（不在仓库）；`QUALITY_GATES.md` SHA-256 `91356c7ef9469020e9c51be4946665b4d5cde64b7bbf3d36686dd9ca1800f01e`，内容未变（豁免文本仍只点名 views 链） | **无** |
| 隐藏启动副作用 | 初始化器模块级仅 `from importlib import import_module`；服务环境实测包导入后子模块数 **0** | **无** |
| 生产数据 / 敏感信息写入 | 增量仅代码/测试/证据；掩码扫描见 checks.md | **无** |

**历史证据完整性（SHA-256 与 R10.2 记录逐字节比对，全部 UNCHANGED）**：

```
evidence/R10/readiness.md          e80b4661dc63af0512b3b7057e916cb386a623bd5e01ba21d14110faaae27a33
evidence/R10/architecture.md       6a4a22d8a35f63359294916c842bb1133c5f51a2998a62765e93e30c7914e741
evidence/R10/independent-audit.md  b41e0699c5dfef1bfadeb65dee28b8cf5d9c96cb77c0a53ea5291d4db5723f98
evidence/R10/reproduction.md       8946d2d941551fe714420a33da052ee018e40091b3d9195f4a50a88a1d204036
evidence/R10.1/checks.md           18a6e92c16f868ac0678217a80eec3101e0ebf11578ae555b7d796bc5feb0eb7
```

`evidence/R10.2/` 七文件亦未被 R10.3 触碰（其 SHA-256 见 checks.md §受保护证据）。

**可执行代码树 == abf0234**：`git diff --name-only HEAD -- src/ tests/ scripts/ migrations/ app/ pyproject.toml` → **空**。

---

## 3. 环境、数据与资源

### 3.1 既有服务与 R10.2 遗留（执行前检查，NEWLY-EXECUTED）

| 端口 | pid | 归属 | 处置 |
|---|---|---|---|
| :8000 | 10402 | **用户原有 API**（etime 2d00h） | **未触碰** |
| :8001 | 88335 | **用户原有 API**（etime 1d15h） | **未触碰** |
| :5432 / :5435 | 55802 | Docker PostgreSQL 容器 | 只读使用；staging 未写 |

**R10.2 遗留的本轮服务（8002/8132/8003/8133）开工时已全部不存在** —— 与 R10.2 收尾记录一致，无需清理，**未对任何未确证身份的资源执行停止或删除**。R10.2 的四个 disposable 数据库与隔离环境仍在磁盘上，**未被本轮复用、停止或删除**（身份属 R10.2，非本轮资源）。

### 3.2 本轮创建的资源（ledger：`PRIV/R10.4/main/resource-ledger.json`）

| 资源 | 标识 |
|---|---|
| disposable 数据库 | **`mp_refactor_20261217_r104env1`** |
| API 服务 | pid **7052** :8004 |
| Dashboard 服务 | pid **7053** :8134 |
| alias | **`r104-env1`** |
| 身份识别规则 | `MACROPULSE_DB_ALIAS == r104-env1` **且** cwd == 本工作树 |

克隆过程（`r10_clone_staging.py`，复用前已逐行审查）：guarded cluster 身份 13 项全过 → 建库 → `alembic upgrade head` → head **`c3d4e5f6a7b8`** → 按 FK 拓扑序从 staging **只读**复制 **13 表 / 56,831 行** → 逐表 count 三方相等 → generation **49809**。

**独立派生哨兵（SQL 得出，非读取应用输出）**：
`normalizedObservations=16065`、`alembicHead=c3d4e5f6a7b8`、`preserved_md5=4e1bbcfd2207cd05b682cbd60c06cd41`。

Pin 文件 `PRIV/R10.4/main/pins-env1.json` 由 `r104_pins.py` 生成：受保护的 `evidence/U16.2/staging-pins.json` **从未修改**；断言**仅** `diagnosticsUrl` / `sentinel.alias` / `sentinel.alembicHead` 三字段变化，其余 **13 个顶层键逐字保留**，`normalizedObservations` 必须等于独立数出的 staging 值。

**付费与外部流量隔离**：服务与测试子环境剥离全部 `LLM_*` / `MACROPULSE_PAID_*` / `NEON_*` / `FRED_API_KEY`。**零真实付费调用、零真实 provider 请求、staging/原库/Neon 零写入。**

### 3.3 运行任务

Main 顺序执行集成门禁（全量 pytest 与完整浏览器**不并发**）。Agent A / Agent B 并行执行各自独立的静态与兼容性验证，**不运行全量套件、不运行浏览器、不操作共享数据库**。

---

## 4. 契约阅读

已读：`00_START.md` 系列中的 `R10_Independent_Validation.md`、`QUALITY_GATES.md`、`TEST_STRATEGY.md`、`GIT_CHECKPOINT.md`；R10.2 全部七份证据与 `evidence/R10.3/checks.md`。
**关键契约事实**：`QUALITY_GATES.md:7` 的豁免文本**仍只点名 views 链**，未钉住边解析规则 —— 这正是 R10.2 的阻断根源。本轮以**成员集合比对 + TYPE_CHECKING 剔除变体 + 真实初始化行为**三重证据给出裁定，见 `dependency-closure.md`。
`QUALITY_GATES.md:8`：85+ 为 **goals only**，非强制门禁。

---

## 5. 自查缺陷披露

**D1（Main oracle 缺陷，非产品缺陷）**：首版服务环境惰性探针断言「对**已存在**导出执行 `hasattr` 后也不得加载子模块」。PEP 562 下 `hasattr` 必须解析属性，必然加载其所有者；R10.1 同样如此（彼时子模块在导入期即已加载）。该断言**强于契约要求**，属我的期望值错误。已改为「缺失名不加载 / 已存在名按需加载」，重跑 **23 检查 ALL_TRUE**。原始失败输出已保留在本节与 `dependency-closure.md` §9，**未静默丢弃**。

## 6. 中断续接与最终判定

**GO，仅限既定宏观功能、付费关闭、非部署的架构重构验收。** R10.3 修复及现有公共接口通过。生产多资产、盘中交易、付费启用与云部署均未获放行。

原执行方在双环境比对后中断。参与过实施的 Codex 接手续验及归档，没有代替 A/B 作独立签署。A §11 与 B §12–13 的签署内容保持原样。两套 SCC 均消除 analysis 新环，剔除 TYPE_CHECKING 后两种口径的成员均与基线相同。含类型边时 features.registry 自 R05 起加入既有组，独立审查确认无运行时初始化环。无需豁免。真实导入行为、作用域和反例见 [依赖裁定](dependency-closure.md)、[A](independent-audit.md) 和 [B](reproduction.md)。

[实测结果](checks.md) · [门禁复用](gate-reuse-matrix.md) · [剩余风险](debt-register.md)。仅归档记录，代码固定为 abf0234。远程发布凭据以提交外的 Git 核验回执为准。
