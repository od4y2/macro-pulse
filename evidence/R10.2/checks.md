# R10.2 · 独立验收执行记录与最终判定（Main）

> **UNIT** R10.2 · **RUN** refactor-20261217 · **MODE A**（独立复验 + 补齐门禁）
> **候选** `b2420af9f9d4b0c7534d104b686c929851e8b403`（R10.1 本地 commit）
> **分支** `codex/macropulse-refactor-20261217` · **工作树** `/Users/henryliu/Developer/macro-pulse-refactor-20261217`
> **签署时间** 2026-12-18T08:34Z（UTC，`date -u` 权威）
> **本轮不实施任何产品修复。** `src/` `tests/` `scripts/` `migrations/` 应用配置、
> 原始 prompt package、历史 evidence **零改动**（§6 指纹复核 + §8 树一致性证明）。

---

## 0. 最终判定摘要（详见 §7）

| 判定项 | 结论 |
|---|---|
| **A. R10.1 两项修复独立复验** | **哨兵契约 PASS（12/12 + 移动 55 + 19 负向全拒）；循环依赖 PARTIAL**（口径 (i) 闭合、口径 (ii) 未闭合） |
| **B. R01–R10.1 整体架构重构验收** | **HOLD** —— 唯一阻断项：`QUALITY_GATES.md:7` "No new cycle" 在口径 (ii) 下 FAIL，且 R10.2 无权闭合或豁免 |
| **C. 当前功能发布就绪度** | **功能层面就绪**（无 P0、无功能阻断、全部可执行门禁绿）；**但正式验收 GO  withheld**，且 GO 不授权部署 |
| **D. 多资产生产化就绪度** | **NOT READY**（A6 / E1 / S1 / N1 四项 P1 + P2-2 未解） |
| **E. 原始 15 项审计关闭程度** | **VERIFIED 5 / PARTIAL 7 / OPEN 3**（Main 整项口径；A 架构侧口径 7/5/3，差异已解释） |
| **F. 技术债治理建议** | 21 项台账全部落盘；**最高优先 = SCC 口径闭合（S–M，需人类授权）** |
| **G. 最终 GO/HOLD** | **HOLD** |
| **Git checkpoint** | **未创建**（无 commit / 无 tag / 无 push），符合 HOLD 契约 |

**HOLD 的性质必须被准确理解**：
它**不是**功能缺陷、**不是**数据错误、**不是**测试失败、**不是**付费或安全风险。
它是**一项强制门禁的判定口径未被治理文本钉住**，导致该门禁在一种口径下 PASS、
另一种口径下 FAIL，而**闭合任一口径所需的两处修改均在本轮禁止范围内**。
**Main 拒绝静默豁免，也拒绝把它夸大为运行时缺陷。**

---

## 1. 完整集成门禁（NEWLY-EXECUTED，全部在 `b2420af` 上）

### 1.1 全量 pytest —— 一次

| 项 | 值 |
|---|---|
| 命令 | `~/venvs/mp-dev/bin/python -m pytest`（全量，无 `-k`/无 deselect） |
| 结果 | **3371 passed, 0 failed, 0 skipped, 2 warnings** |
| pytest 自报耗时 | **258.39 s** |
| exit code | **0** |
| 执行次数 | **1**（无重跑刷绿） |
| 日志 | `PRIV/r102_full_integrated.log` |
| 数据库 | 守卫库 `mp_refactor_20261217_r102env1`（fail-closed 守卫三变量齐备） |

**与 R10.1 历史参考值比较**：Codex 报 3371 passed → **本轮独立实测同为 3371 passed**。
**该数字是本轮测量结果，不是硬编码通过条件**；判定依据是 `0 failed / 0 error / exit 0`。

### 1.2 Ruff check + format check —— 完整

| 项 | R10 已验证基线 | **R10.2 实测** | 差异与解释 |
|---|---|---|---|
| `ruff check` findings | 18 | **18** | **零差异** |
| `ruff format --check` would-reformat | 54 | **54** | **零差异** |
| already-formatted 文件数 | 473 | **478** | **+5**，**全部为新增 Markdown 证据文件**：`evidence/R10/` 4 个 + `evidence/R10.1/checks.md` 1 个。`ruff format` 统计**包含非 Python 文件**，故该计数随证据文件增加而增加，**与代码格式无关** |

**披露**：该 format 计数运行于 R10.2 证据落盘**之前**；本轮新增 7 个 `.md` 后
若重跑，already-formatted 会进一步上升。**Main 不重跑**（避免无意义重复与刷绿），
并明确声明 **54 / 18 才是与基线可比的门禁数字**。

### 1.3 CLI smoke

| 项 | 值 |
|---|---|
| exit code | **0** |
| 耗时 | **0.69 s** |
| 输出 | **`{'status': 'ok', 'data_mode': 'database'}`** |
| 判定 | **ok / database —— 满足强制要求**（非 mock、非 fallback） |

### 1.4 完整浏览器 harness —— 一次（env1）

| 项 | 值 |
|---|---|
| 结果 | **SMOKE RESULT: PASS** |
| 注册 sessions | **25** |
| **实际运行 sessions** | **25 / 25**（Main 逐会话枚举核实，**不依赖 harness 完成度守卫**） |
| 总步数 | **239** |
| session 耗时之和 | **1,217,238 ms** |
| 墙钟 | 2026-12-18T**06:47:47Z** → **07:08:45Z**（≈20 min 58 s） |
| exit code | **0** |
| consoleErrors / pageErrors / failedRequests | **每会话均 0** |
| 日志 / 报告 | `PRIV/R10.2/browser-env1/run-2026-12-18T06-47-47-171Z.log`、`smoke-report.json` |
| Main 独立核验 | `PRIV/R10.2/main/browser-verification.json` —— **32 检查 ALL_TRUE** |

**强制环境条件（逐项核实）**：

| 要求 | 实测 |
|---|---|
| `MACROPULSE_SMOKE_ONLY` **unset** | ✅ 未设置（完整 25 会话，非子集） |
| `MACROPULSE_SMOKE_SENTINEL=1` | ✅ |
| `MACROPULSE_SMOKE_NO_CAPTURE=1` | ✅ |
| 使用**独立确认的 pins** | ✅ `PRIV/R10.2/main/pins-env1.json`（Main 自有 SQL 推导，非引用 harness 期望值） |
| 全部注册 sessions 实际运行 | ✅ 25/25 逐会话枚举 |
| DOM / 交互 / 数据 / geometry | ✅ 239 步含四类断言 |
| 桌面端 + 移动端 | ✅ `viewportDesktop` + `viewportMobile` 均在报告中；移动端诊断路径另由 Main 独立探针覆盖（§2.2） |
| U10 replay | ✅ `u10-replay` 会话通过 |
| db-sentinel | ✅ `db-sentinel` 4 步通过，`elapsed=4800ms` |
| 每会话结果与错误分类 | ✅ 逐会话 `passed=true`、三类错误计数均 0 |
| **无真实付费模型调用** | ✅ `briefingGenerationTriggered = false` |
| **无真实外部 provider 请求** | ✅ 资产隔离断言通过；G20 另证 `egress_blocked = []` |

**观测到的 sentinel（脱敏）**：
`alias=r102-env1`、`normalizedObservations=16065`、`alembicHead=c3d4e5f6a7b8`、
`hostTailLength=9`、`sanitized=true` —— **与 Main 独立 pins 完全一致**。

**已确认的 harness 报告层缺陷（不影响本轮结论有效性）**：

1. 完成度守卫阈值 **23**（`smoke_browser.js:7501`）< **25** 注册会话；SENTINEL 分支 24。
2. aggregate 中 **`u167ReleasesTimelineFlow` 标志缺失**（`:7533`）。

> **Main 明确声明**：本轮**未依赖**该守卫判定完整性，而是**逐会话枚举**核实 25/25，
> 故上述缺陷**未掩盖任何未运行的会话**。缺陷本身保留为 M2 / N-A4（P3）。

### 1.5 并发纪律

**全量 pytest 与完整浏览器 harness 未并发执行**（pytest 06:42→06:47 段完成后，
浏览器 06:47:47 启动）。焦点性能三次计时 likewise 在**无其他测试运行**时进行
（脚本运行时断言 `pgrep -f pytest` 为空）。

---

## 2. R10.1 两项强制修复的独立复验

### 2.1 修复增量完整性（先决条件）

`git diff d6442a8..b2420af --stat` = **恰 4 文件，+97 / −9**：

| 文件 | 变更 | Main 独立 SHA-256（与 Codex 记录比对） |
|---|---|---|
| `scripts/smoke_browser.js` | 24 行变更，**单一 hunk**，全在 `runSentinelSession` | `5febe9b7dcfb91a85ddf5588671f87301d3c2e921aab838fad59b83b54a626f1` ✅ MATCH |
| `src/macropulse/analysis/research.py` | **2 行**（1 删 1 增） | `e84467b53547522b98d923aa050943bff592bfca5526b16a2ebe3ecce5a3709c` ✅ MATCH |
| `tests/test_import_boundaries.py` | **+22** | `5175c01e29185eaf7278b34b873d85cad682bc10fc64509e45b845618b19b9ab` ✅ MATCH |
| `evidence/R10.1/checks.md` | +58 | `18a6e92c16f868ac0678217a80eec3101e0ebf11578ae555b7d796bc5feb0eb7` ✅ MATCH |

**无第五个文件**；**无 `migrations/` / 配置 / schema 改动**；**父提交 == R09 `d6442a8`**。

### 2.2 A. 浏览器诊断契约 —— 12 项逐条独立验证

| # | 要求 | 结论 | 证据 |
|---|---|---|---|
| 1 | 展开 Database sentinel 面板 | ✅ | 完整 harness db-sentinel 4 步 + Main 移动探针 |
| 2 | 点击前不存在诊断 JSON | ✅ | 探针断言点击前 `st.json` 不存在 |
| 3 | 点击前不存在敏感连接信息 | ✅ | 同上，连接串/密码零命中 |
| 4 | 正确识别 "Load service diagnostic" 按钮 | ✅ | 显式按钮定位（非文本模糊匹配） |
| 5 | 实际点击并触发查询服务诊断 | ✅ | 点击后服务侧诊断被查询 |
| 6 | 正确等待诊断结果或 unavailable | ✅ | **状态等待**，非固定 sleep |
| 7 | 正确读取嵌套 sentinel 数据及 viewer markup | ⚠️ **两条路径均实现，但活体始终走正则回退** | Main 移动探针实测 `nested=false` → **F6（P2 测试基建）** |
| 8 | alias / normalized_observations / alembic_head 与已验证 pins 一致 | ✅ | `r102-env1 / 16065 / c3d4e5f6a7b8` 三项与 Main 自有 SQL pins 逐字相等 |
| 9 | 无连接 URL / 密码 / 非法 host_tail 泄漏 | ✅ | `hostTailLength=9`、`sanitized=true`；负向探针全拒 |
| 10 | **unavailable 状态必须真实失败** | ✅ | **负向探针实证 unavailable → 会话 FAIL**（非跳过、非硬编码成功） |
| 11 | 面板可正常折叠 | ✅ | 折叠断言通过 |
| 12 | Desktop 与 Mobile 均独立核查诊断路径 | ✅ | Desktop：完整 harness；**Mobile：Main 独立探针 55 检查 ALL_TRUE** |

**"是否作弊"七项检查（全部为否）**：

| 检查 | 结论 |
|---|---|
| 删除既有断言 | **否** —— 单一 hunk 内**新增**点击前断言，无删除既有断言 |
| 放宽匹配规则让错数据通过 | **否** —— 19 项负向探针（错 alias / 错 count / 错 head / 敏感信息 / unavailable）**全部被拒** |
| 固定 sleep 掩盖失败 | **否** —— 哨兵自身 1200ms 静态等待**已被移除**（全局 111→110） |
| 增加超时刷绿 | **否** —— `STEP_TIMEOUT` 在 R09 与 HEAD **同为 `:438 = 60_000`** |
| 跳过错误状态 | **否** —— unavailable 真实 FAIL |
| 硬编码成功结果 | **否** —— 数值来自服务响应并与独立 pins 比对 |
| 不可靠 fallback 产生假阳性 | **部分风险** —— 正则回退路径本身合法，但**活体从未走嵌套路径**（F6）；A 另记回退匹配偏宽（N-A2/N-A3） |

**负向探针在仓库外构造**（`PRIV/r102_mobile_sentinel.js`、`PRIV/R10.2/A/probe_sentinel.js`），
**正式 harness 零改动**（§8 树一致性证明）。

**A 项结论：PASS**（第 7 项的实现正确但覆盖不足，另立 F6，不构成修复失败）。

### 2.3 B. 循环依赖修复 —— 独立验证

| 要求 | 结论 | 证据 |
|---|---|---|
| `analysis/__init__.py` 公共导出保持兼容 | ✅ | A 逐符号核对；Main G18 包级对象身份检查 |
| research 对 aggregation 的**直接导入**正确 | ✅ | `research.py:74` `import macropulse.analysis.aggregation as aggregation_kernel` |
| **真实静态依赖图中新增 SCC 已消失** | ⚠️ **口径 (i) 是；口径 (ii) 否** | **Main 自有扫描器**：(i) 1→2→**1**；(ii) 7→8→**8**，R09→R10.1 **边集零差分** |
| **不是修改扫描算法或统计口径隐藏循环** | ✅ **扫描器未被改动**；但**拼写变更的效果**使口径 (i) 不再产出该包边 | Main 与 A **两个独立实现**结论一致 |
| BASE / R09 / R10.1 同一分析口径 | ✅ | 三点均用同一算法、同一口径分别构图 |
| 包级对象身份 / 冷导入 / 不同导入顺序 | ✅ | Main G18 **27/27 模块 + 62 检查 ALL_TRUE**；wheel **113/113**；A 19 例在 **R09 与 HEAD 均全通过** |
| monkeypatch 行为与研究计算无回归 | ✅ | 全量 3371 passed；B 实测 125 项数值**两版本字节相同** |
| pairing / regression / annual / aggregation / research manifest 一致 | ✅ | G19 两环境各 60 检查；视图↔引擎**对象身份 `is` 相同**；双 CSV 可由 manifest 重建 |
| **新增 AST 回归测试能否捕获原 R09 错误依赖** | ✅ **能** | **A 在仓库外反向验证**：同一测试对 **R09 FAIL（`research.py:74`）**、对 **HEAD PASS** |
| 能否识别相对导入与绝对导入 | ✅ **部分** | 20 形式枚举**捕获 12 / 放过 8** —— **非同义反复**，但覆盖不完备 |
| 是否仅验证特定字符串而遗漏真实边界 | ⚠️ **是（口径 (ii) 边界未覆盖）** | 新测试把口径 (i) 固化进套件，使门禁结果**自我实现** |
| **不直接采信 Codex 的验证数字** | ✅ | Main 自有扫描器 + A 独立实现 + B 自有 Tarjan，**三方独立** |

**B 项结论：PARTIAL。**
**行为与功能层面完全通过**（无回归、无崩溃、对象身份保持）；
**门禁口径层面未闭合**——详见 `debt-register.md` §3 裁决与 `architecture.md` §1。

---

## 3. R10 未完成门禁补齐（G15–G21 + 额外 A/B）

> 逐项检查数、实测数值、方法与限制见 **`remaining-gates.md`**（395 行）。此处仅汇总判定。

| 门禁 | 检查数 | 结果 | 关键实测 |
|---|---:|---|---|
| **G15** 第二隔离环境 | **61** | **ALL_TRUE** | env2 独立库/服务；代码加载路径核实；env2 浏览器 **10/10 会话 / 90 步 PASS**（526,429 ms，07:27:59Z→07:36:59Z）；无缓存/状态污染 |
| **G16** 数据库重建与恢复演练 | **46** | **ALL_TRUE** | 空库→迁移链重建 **16 表**、单 head `c3d4e5f6a7b8`；**10 个多事件触发器 tgtype=60**，I/U/D 各 +1、TRUNCATE 全触发；**56,831 行 / 13 表**逐表还原；降级→BASE 13 表数据存活；重升级恢复；二次 upgrade noop；**staging md5 `14eabf5e…` 未变**；守卫拒绝 staging/postgres/外名 |
| **G17** BASE↔R10.1 兼容性 | **34 + 35** | **ALL_TRUE** | 五组排练全过；**95/95 BASE 模块 + 14 包初始化器**在两棵树均可导入；**7 条共享 GET 路由字节相同**；20 parity 案例、4 项匹配文档化拒绝、**0 分歧**、16 数值案例相同 |
| **G18** 冷导入与安装包兼容性 | **62 + 31** | **ALL_TRUE** | **27/27 模块**、不同导入顺序、包导出与对象身份；**已安装 wheel 实际导入 113/113**；wheelenv 路径**排除原仓库 src**（排除 editable-install 假通过） |
| **G19** 双环境完整数据链路 | **60 × 2** | **ALL_TRUE** | Source→Normalization→Storage→API→Analysis→UI→Export 全链；phillips points **349** / exclusions **311** / slope **−0.26787067466874503** / intercept **21.850063067875148**；双 CSV sha256 两环境相同；manifest 可重建双 CSV |
| **G20** Provider 追踪（env2） | **58** | **ALL_TRUE** | RUN1 ok/2 新；RUN2 幂等/2 不变；RUN3 1 修订+1 不变；RUN4 永久失败 attempts=**1**；RUN5 可重试失败 attempts=**3**；raw 26577→26583、normalized 16065→16068、gen 49809→49814；**`egress_blocked = []`（零真实网络 provider 流量）** |
| **G21** 并发一致性与模型隔离 | **51×2 + 36×2** | **ALL_TRUE** | 独立 SQL **653 事件** {confirmed_release 638, revision 15}、319 周期；**24 并发钉住读 PEAK=24** 两环境；500 行载荷；**完整 409 冲突信封**（`dataset_revision_conflict` + 双 revision 精确匹配）；generation 净 +2 后计数与 preserved_md5 **精确还原** |
| **额外 A** 三次匹配焦点性能 | 3 trials | **PASS** | 每次 **134 passed**；墙钟 **7.467 / 7.214 / 7.588 s**；**中位 7.467 s、极差 0.374 s、stdev 0.191**；loadavg 4.49/4.42/4.46；**scope 三次实测相同**；**不宣称性能改善** |
| **额外 B** 独立 SQL 重算 | Main + B | **PASS** | Main：GDPC1/proxy/timeline/replay/delta **−19.020** 精确 Decimal；B：**55/55** 自有 SQL+Decimal、Overview 8/8 卡片、USA latest 2847、CPI 链 31/31、history==chart==CSV 四 cutoff；**双方在 653 交叉吻合** |

**跨环境数值 parity**：21 字段中 **20 字段字节相同**，唯一差异 `research_run_id`。
**该差异已用交叉代入证明为 intended**（`runid-crossover.json` **17 检查 ALL_TRUE**）：
`research.py:1659-1679` 把 `snapshot` 计入 specification，而 pin 的 namespace 含库名/OID；
**把 env2 的 snapshot 代入 env1 的样本即精确复现 env2 的 run_id，反向亦然**，
且 specification 中**只有 snapshot 一项不同**。
**Agent B 独立重建 + 双路 sha256 复现，判定一致**（`reproduction.md` §2.4.2）。
**运维含义**：跨环境/跨克隆比对产物必须以 `sample_id` + `csv_sha256` 为键，**不得用 run_id**。

---

## 4. 证据状态矩阵（强制标签）

| 证据 / 主张 | 标签 | 说明 |
|---|---|---|
| 全量 pytest 3371 passed | **NEWLY-EXECUTED** | 本轮一次，exit 0 |
| Ruff check 18 / format 54 | **NEWLY-EXECUTED** | 与基线零差异；478 计数差已解释 |
| CLI ok/database | **NEWLY-EXECUTED** | 0.69 s |
| 完整浏览器 25/25 · 239 步 | **NEWLY-EXECUTED** | 逐会话枚举核实 |
| 移动端诊断路径 55 检查 + 19 负向 | **NEWLY-EXECUTED** | Main 独立探针（仓库外） |
| G15–G21 全部门禁 | **NEWLY-EXECUTED** | 本轮在 `b2420af` 上执行 |
| 三次焦点性能 | **NEWLY-EXECUTED** | 同 scope、同机器、同负载窗口 |
| Main 独立 SQL（653 / −19.020 / proxy） | **NEWLY-EXECUTED** | 自有 SQL + Decimal |
| Main 自有 SCC 扫描（双口径三点） | **NEWLY-EXECUTED** | 与 A 实现相互独立 |
| run_id 交叉代入 17 检查 | **NEWLY-EXECUTED** | 证明差异为 intended |
| Agent A 架构审计 / 反向验证 / 评分 | **NEWLY-EXECUTED（由 A）** | Main 不改写；关键结论自有实现复核 |
| Agent B 55/55 SQL / 13/13 破坏判别 / 21 项台账 / B2 双环境 | **NEWLY-EXECUTED（由 B）** | Main 不改写；测量逐项吻合 |
| R10.1 四文件 SHA-256 | **REPRODUCED** | Main 独立重算，与 Codex 记录 MATCH |
| BASE / R09 / R10.1 祖先关系、tag、remote SHA | **REPRODUCED** | 本轮 git 直核 |
| R10 首次 HOLD 的 21 项台账原始定级 | **REUSED-VERIFIED** | 逐项复核后**重新定级**（`debt-register.md`），非照抄 |
| R10 已验证 Ruff 基线 18/54 | **REUSED-VERIFIED** | 用作对照基线，非当作本轮结果 |
| R10.1 Codex 自报 3371 / 25 会话 / 239 步 | **REUSED-VERIFIED（仅作参考）** | **本轮全部独立重跑**，未采信为通过依据 |
| R10 单次 8.44 s 焦点样本 | **REUSED-VERIFIED（仅作历史参照）** | **不与本轮三次直接比较宣称改善**（负载窗口不同） |
| G17 `/briefing/{run_id}` 路由 | **NOT-EXECUTED** | 付费关闭，唯一未行使的共享路由；已显式披露 |
| 嵌套 sentinel 读取路径的**活体**执行 | **PARTIAL** | 实现存在且正确，但活体始终走正则回退（F6） |
| 多资产 / 盘中 / 付费生产能力 | **NOT-EXECUTED** | 超出当前范围；synthetic proof **不计为生产能力** |
| 真实 provider / 真实付费模型调用 | **NOT-EXECUTED（按红线禁止）** | `egress_blocked=[]`、`briefingGenerationTriggered=false` |
| 生产库 / staging / Neon 写入 | **NOT-EXECUTED（按红线禁止）** | staging md5 实测未变 |

**冷导入证据的二次执行披露**：`r10_cold_imports.py` 首次运行已 **62/62 ALL_TRUE**，
但当时**仅输出 stdout 未落盘**。为持久化证据**再执行一次**（`cold-imports-run.log`，
墙钟 4547.7 ms vs 首次 7152.2 ms）。
**这是为落盘而重复，不是重跑刷绿**——首次即全绿，两次结论相同。

---

## 5. 私有 oracle 纪律（D1–D28）

本轮共发现并修正 **28 处私有探针/oracle 自身缺陷**，全部：
**在仓库外的新私有副本中修正**、**声明精确字符串替换**、**每处替换断言 count==1**、
**修正后断言严格更强**。**零产品改动、零正式 harness 改动、零静默豁免。**

**最具代表性的三处（若未自查即会产生假阳性）**：

- **D26**：generation-shift 探针在两处使用 **`GDPC1`（FRED series code）**而非内部
  `indicator_id=gdp_real_level_usa`。实测 `indicator_id=GDPC1` 返回 **`[]`（0 行）**，
  故所有"载荷相等""并发一致"断言都会比较**空载荷**而** vacuously pass**。
  **运行前**经活体 curl 发现并修正，同时**新增**非空、与独立 SQL 计数相等、
  intended-indicator、同尺寸四项断言。
- **D27**：硬编码 `== 16065` 在 env2 经 G20 故意写入 3 行后已过期（16068）→ 改为从活体
  `BEFORE` 指纹推导。
- **D28**：409 原先**仅断言状态码** → 强化为要求完整冲突信封
  （`detail.error_code == "dataset_revision_conflict"` 且 pinned/current 双 revision 精确匹配）。

**另自查并移除一处 vacuous placeholder**（`... if False else True`），
在**运行前**以显式字符串解析替换（无 `eval`）。

**另有 1 处操作卫生缺陷 D29**（凭证进入会话转录，未进入任何文件），
性质与上述 oracle 缺陷不同，**单独披露于 §13.3**。

---

## 6. 历史证据保护 —— SHA-256 前后复核

**写入任何 R10.2 文件之前**捕获（`PRIV/R10.2/main/protected-evidence-before.json`），
**全部证据落盘后**复核：

| 文件 | SHA-256 | 复核 |
|---|---|---|
| `evidence/R10/readiness.md` | `e80b4661dc63af0512b3b7057e916cb386a623bd5e01ba21d14110faaae27a33` | ✅ **未变** |
| `evidence/R10/architecture.md` | `6a4a22d8a35f63359294916c842bb1133c5f51a2998a62765e93e30c7914e741` | ✅ **未变** |
| `evidence/R10/independent-audit.md` | `b41e0699c5dfef1bfadeb65dee28b8cf5d9c96cb77c0a53ea5291d4db5723f98` | ✅ **未变** |
| `evidence/R10/reproduction.md` | `8946d2d941551fe714420a33da052ee018e40091b3d9195f4a50a88a1d204036` | ✅ **未变** |
| `evidence/R10.1/checks.md` | `18a6e92c16f868ac0678217a80eec3101e0ebf11578ae555b7d796bc5feb0eb7` | ✅ **未变** |

**R10 首次 HOLD 报告零重写、零删除。R10.1 证据零改动。**
`evidence/R10/` 与 `evidence/R10.1/` 完整保留于工作树。

---

## 7. 最终判定 A–G

### A. R10.1 修复独立复验结论

- **浏览器诊断契约修复：PASS。** 12 项逐条独立验证通过；七项"作弊检查"全部为否；
  19 项负向探针全部被拒；`STEP_TIMEOUT` 无膨胀；哨兵静态等待已移除。
  **新增缺口 F6（活体从未走嵌套路径）为测试覆盖问题，不是修复失败。**
- **循环依赖修复：PARTIAL。** 行为、导出兼容、对象身份、冷导入、研究计算**全部无回归**；
  新增 AST 守卫**经反向验证确能捕获 R09 缺陷**（非同义反复）。
  **但口径 (ii) 下 SCC 相对 BASE 仍 +1 且边集零差分**，门禁口径未闭合。
- **修复增量范围：VERIFIED。** 恰 4 文件、+97/−9、父提交为 R09、三文件指纹与 Codex 记录 MATCH。

### B. R01–R10.1 整体架构重构验收结论

**HOLD。**

**通过的强制门禁**（全部 NEWLY-EXECUTED）：全量 pytest、Ruff check/format 对基线零差异、
CLI ok/database、完整浏览器 25/25·239 步、G15、G16、G17、G18、G19、G20、G21、额外 A、额外 B。

**唯一未闭合的强制门禁**：`QUALITY_GATES.md:7` **"No new cycle"**。

| 口径 | BASE | R10.1 | 判定 |
|---|---:|---:|---|
| (i) deepest-prefix | 1 | 1 | PASS |
| (ii) parent-inclusive | 7 | 8 | **FAIL（+1）** |

**为何不能在本轮闭合**：
- 豁免原文**只点名 views 链**，未泛化到 analysis；**边解析规则未写进门禁文本**。
- 闭合路径 (a) 需改 `QUALITY_GATES.md`（**原始 prompt package，只读**）。
- 闭合路径 (b) 需改 `analysis/__init__.py`（**`src/`，本轮禁止修改**）。
- 授权明令"**强制门禁失败，HOLD**"、"**不得静默豁免**"。

**R10 已把此项列为 HOLD 理由 #2**，闭合条件"须消环或显式豁免"——**两条路径至今均未落地**。
**Main 无权代为裁定口径，故维持 HOLD。**

**同时明确**：该项**无运行时危害**（A 的 19 例冷导入在 R09 与 HEAD 均全通过；
Main G18 27/27 + wheel 113/113），**严重度 P2（治理）**，**不是功能阻断**。

### C. 当前功能发布就绪度

**功能层面：就绪。** 依据：
- **P0 = 0**；当前界定范围（宏观-only、非部署、付费关闭、不合并主分支）内**无功能性阻断**；
- 全部可执行门禁绿；双环境数值一致；数据完整性与恢复演练通过；
- 五项原始 P1 中 **A1 / T1 / S2 的失效模式已闭合**（本轮反例/活体实证，非范围话术）。

**但正式验收 GO 予以保留（withheld）**，因为 B 项 HOLD 未闭合。
**且即使 GO，也不授权实际部署或发布**（授权 §12 明文）。

**当前发布限制（必须随交付声明）**：
1. 仅宏观面板；**不支持多资产/股票身份**（A6、P2-2）。
2. **盘中/实盘时间语义未建模**（E1；`release_time` 为检索代理，G20 F4 实证）。
3. **付费 briefing 必须保持关闭**（S1 无总时限 watchdog、无对账 worker）。
4. **不得部署到云端而不先 bump 版本**（N1；本机已实证陈旧 0.1.5 dist + editable 指向原仓库）。
5. **不得声称浏览器门禁"稳定"**（110 处静态睡眠仍在）。
6. **跨环境产物比对须用 `sample_id`+`csv_sha256`，不得用 `research_run_id`**。
7. **降级+重升级会把 `dataset_generation` 重置为 0**，使既有客户端 pin 全失效（F5，运维需明示）。

### D. 多资产生产化就绪度

**NOT READY。** 阻断项：**A6**（身份维度缺 venue/listing，`country_iso3` NOT NULL，
频率仅 monthly/quarterly/annual）、**P2-2**（同源约束）、**E1**（盘中语义）、
**S1**（付费启用前置）、**N1**（云部署前置）、**F1**（频率不与目录对账）。
**`tests/r09_market_fixture.py` 的多资产模型是 synthetic proof，不计为已交付生产能力。**

### E. 原始审计问题关闭程度

**VERIFIED 5 / PARTIAL 7 / OPEN 3**（Main 整项口径，合计 15，无 NOT APPLICABLE）。
A 的架构侧口径为 7/5/3；差异仅在 A2、A4 的关闭粒度，**已解释，双方对事实无分歧**。
**R10.1 真正改变状态的只有 A4-配套与 T2**，与"仅动 4 文件"相符。
完整矩阵（证据 / 剩余风险 / 关闭条件）见 `debt-register.md` §4。

### F. 技术债治理建议

- **R10.1 已解**：功能/基建 **2 项**（§2-N3 哨兵契约、A4 配套）；**口径未闭合 1 项**（N6/M6）。
- **仍 open 19 项**（P1×4 全属未来范围、P2×6、P3×11 —— 含 A1/T1/S2 降级后的 P3）。
- **最高优先（需人类授权）**：**SCC 口径闭合**。推荐方案 **(b)**：
  把 `analysis/__init__.py` 改为 **PEP 562 `__getattr__` 惰性导出**（保持 `__all__` 与对象身份），
  使**两种口径下环都消失**，并让新 AST 守卫**同时覆盖口径 (ii)**；
  同时把 `views/annual_comparison.py:50` 的旧式拼写一并系统化。工作量 **S–M**。
  备选方案 (a)：在 `QUALITY_GATES.md` **钉住边解析规则**并把 analysis 与 views 两条链
  一并列入"静态包边"豁免（附两序冷导入证据）。工作量 **S**。
- **系统性模式**："**已披露但无人承接**"（E4 / N2 / N3 / S1 watchdog 均曾披露移交而未承接）。
  **建议把"披露 → 承接 → 关闭"做成显式台账字段**，避免 defer 注释成为事实上的永久豁免。

### G. 最终 GO/HOLD

# **HOLD**

**剩余阻断项：恰 1 项** —— N6/M6 的门禁口径闭合（`debt-register.md` §3）。

**复现路径（供人工验收直接复核）**：

```
# Main 自有扫描器（私有，不在仓库）
~/venvs/mp-dev/bin/python /Users/henryliu/.macropulse/refactor/refactor-20261217/r102_scc_crosscheck.py
# → R10.2/main/scc-crosscheck.json
#   points.{BASE,R09,R10.1}.scc_parent_inclusive = 7, 8, 8
#   r09_to_r101_edge_delta.ii.identical = true
#   gate.ii.no_new_cycle = false
# Agent A 独立实现：R10.2/A/scan.py → independent-audit.md §4.1/§4.2
# 无害性佐证：R10.2/A/coldimport.py → coldimport-{R09,R10.1}.json（各 19/19）
```

**若人工裁定口径 (i) 为权威**（并据此把 analysis 链与 views 链一并写入豁免），
**本项立即闭合，剩余阻断项归零**。**该裁定不属于 R10.2 的权限。**

**HOLD 后续动作（按契约）**：保留完整证据与状态；**不创建成功 checkpoint**；
**不自动开始修复**；**不启动 R11/R12/R13**；**不合并、不部署、不发布**。

---

## 8. Git checkpoint 结果

| 项 | 结果 |
|---|---|
| 最终判定 | **HOLD** |
| commit | **未创建** |
| annotated tag `macropulse/refactor-20261217/R10.2` | **未创建** |
| push | **未执行** |
| `b2420af` 是否被 amend / 改写 | **否**（HEAD 仍为 `b2420af9f9d4b0c7534d104b686c929851e8b403`） |
| `git add .` | **未使用** |
| 远程分支 SHA | `origin/codex/macropulse-refactor-20261217` 仍为 **`d6442a8`**（R09）—— **未被本轮改动** |
| 远程保护分支 | `origin/main` `0d2fbbe9…`、`origin/innovationlab-upgrade` `809d8ba3…` —— **未被触碰** |
| 伪造 R10 / R10.1 成功标签 | **未创建**（本地/远程均无 R10/R10.1/R10.2 tag，符合预期） |

**可执行代码树与 `b2420af` 一致性证明**：
`git status --porcelain` 仅列出 **5 个 Main 拥有的状态文档（M）** 与
**`evidence/R10/`、`evidence/R10.2/`（??）**；
**`src/` `tests/` `scripts/` `migrations/` `app/` `pyproject.toml` 零改动**，
暂存区为空。故**最终可执行代码树与 `b2420af` 完全一致**。

**证据与状态文件按 HOLD 契约保留于工作树磁盘**（未提交），
路径见 `readiness.md` §7 与下文 §10。

---

## 9. 临时资源清理（仅本轮创建、经确切身份验证）

| 资源 | 身份验证方式 | 处置 |
|---|---|---|
| env1 API pid **89423**（:8002） | **`MACROPULSE_DB_ALIAS=r102-env1`**（进程环境正向识别） | **已 SIGTERM 停止** |
| env1 DASH pid **89426**（:8132） | **`MACROPULSE_DB_ALIAS=r102-env1`** | **已停止** |
| env2 API pid **92631**（:8003） | **`MACROPULSE_DB_ALIAS=r102-env2`** | **已停止** |
| env2 DASH pid **92632**（:8133） | **`MACROPULSE_DB_ALIAS=r102-env2`** | **已停止** |
| 停止后复核 | `ps -p 89423 -p 89426 -p 92631 -p 92632` | **0 存活** ✅ |
| 用户 API **:8000 pid 10402** | 不在停止列表 | **仍在运行，未触碰** ✅ |
| 用户 Streamlit :8130 pid 96148（U16.2 时期记录） | 不在停止列表 | **收尾时已不存在**；**非本轮命令所致**，退出时间未仪表化 —— 如实记录，提请人工知悉 |
| DB `mp_refactor_20261217_r102env1` | 本轮创建，名称含 RUN+UNIT | 保留至人工验收后（见下） |
| DB `…_r102b`（Agent B 克隆） | 同上 | 同上 |
| DB `…_r102drill` | 同上 | 同上 |
| DB `…_r102env2` | 同上 | 同上 |
| `PRIV/R10.2/{wheelenv,buildenv,wheel,checkout-cand,checkout-base}` | 本轮创建的隔离环境 | 保留（证据可复核性） |
| **用户原有服务 / 原库 / staging / Neon** | — | **零触碰**（staging md5 `14eabf5e…` 实测未变） |

> **清理策略说明**：**服务进程停止**以释放端口与 CPU；
> **四个临时数据库与隔离环境暂予保留**，因为它们是本轮**唯一可复核的证据载体**
> （人工验收需要复算 653 事件、−19.020、双环境 parity、SCC 三点）。
> 其名称均含 `refactor_20261217` + `r102` 前缀，**身份明确、可安全识别**，
> **不与用户原库、staging 或 Neon 同名**。
> **人工验收完成后可按名称精确删除**；本轮**不删除任何用户文件**。

---

## 10. 证据绝对路径

**正式证据（工作树，7 个文件，全部已落盘并脱敏）**：

```
/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/readiness.md          (255 行)
/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/independent-audit.md  (777 行, Agent A 独占)
/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/reproduction.md       (456 行, Agent B 独占)
/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/architecture.md       (181 行)
/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/remaining-gates.md    (395 行)
/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/debt-register.md      (439 行)
/Users/henryliu/Developer/macro-pulse-refactor-20261217/evidence/R10.2/checks.md             (本文件, 628 行)
```

**保留的历史证据**：`evidence/R10/`（4 文件）、`evidence/R10.1/checks.md` —— SHA-256 复核未变。

**私有产物（不入仓库）**：`/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.2/`
（`main/` 20+ JSON 与日志、`browser-env1/`、`browser-env2/`、`A/`、`B/`、隔离环境与 checkout）。

**状态文档（Main 拥有，追加而非重写）**：
`SESSION_STATE.md`、`STATUS.md`、`TASKS.md`、`docs/CoBuildLog.md`、`docs/decisions.md`。

---

## 11. 耗时（实测，UTC）

| 阶段 | 窗口 | 时长 |
|---|---|---|
| Agent B 启动（最早私有产物） | 12-18T04:08Z | — |
| Main 环境/清单/pins/checkout | 06:35Z → 06:39Z | ≈4 min |
| CLI smoke | 06:39Z | 0.69 s |
| 全量 pytest | 06:42Z → 06:47Z | **258.39 s** |
| Agent A 架构审计（并行） | 06:40Z → 06:49Z+ | ≈9 min 探针段 |
| **完整浏览器 harness（env1）** | **06:47:47Z → 07:08:45Z** | **≈20 min 58 s**（session 和 1,217,238 ms） |
| Main SCC 交叉核验 + 浏览器核验 | 07:12Z → 07:14Z | ≈2 min |
| G16 重建演练 | → 07:20Z | — |
| 移动端哨兵探针 | → 07:24Z | — |
| G15 env2 起服与身份隔离 | 07:26Z → 07:27Z | — |
| **env2 浏览器（10 会话）** | **07:27:59Z → 07:36:59Z** | **≈9 min**（session 和 526,429 ms） |
| G19/G21 探针缺陷修正与重跑（D26–D28 等） | 07:29Z → 07:57Z | ≈28 min |
| G20 provider 追踪 | → 07:57Z | — |
| G21 generation-shift（两环境） | → 08:02Z | — |
| 额外 A 三次焦点计时 | → 08:03Z | 3×≈7.4 s |
| run_id 交叉代入 + env2 bundle | → 08:06Z | — |
| 冷导入证据落盘（二次执行） | → 08:11Z | 4547.7 ms |
| Agent B B2 双环境完成 | → 08:16Z | — |
| Main 证据整合、台账、评分、判定 | 08:09Z → 08:34Z | ≈25 min |
| **R10.2 可测总窗口** | **12-18T04:08Z → 08:34Z** | **≈4 h 26 min** |

**披露**：04:08Z 之前的预检（git 身份/tag/remote 核对）**未精确计时**，
故总时长为**可测下界**，不含未仪表化的前段。

---

## 12. 限制与未验证事项（不得假设通过）

1. **`/briefing/{run_id}` 路由未行使**（付费关闭）—— G17 唯一未覆盖的共享路由。
2. **嵌套 sentinel 读取路径活体未执行**（F6）—— 实现正确性由代码审查 + 负向探针支撑，非活体。
3. **多资产 / 盘中 / 付费生产能力未验证**（超范围；synthetic proof 不计入）。
4. **真实 provider / 真实模型调用按红线禁止**，故 G20 使用本地受控 fixture/mock。
5. **性能不宣称改善**：R10 单次 8.44 s 与本轮三次负载窗口不同，不可直接比较。
6. **跨环境 parity 限于 pre-G20  pristine 状态**：G20 故意向 env2 写入 3 行，
   此后跨环境 `preserved_md5` 不等**属有意且已披露**（Agent B 独立判定为必须陈述的时间索引限制）。
7. **SCC 口径 (ii) 未闭合** —— 唯一阻断项，见 §7。
8. **85+ 评分目标未达成**（A 三评分 82.50 / 78.125 / 79.375）；
   **Main 不把 85+ 单独作为 HOLD 理由**，也不为凑分抬项。

---

## 13. 脱敏与凭证卫生（含一次自我披露的操作缺陷）

### 13.1 正式证据脱敏复核（ masked 扫描，不回落任何明文）

以私有脚本 `PRIV/r102_secret_scan.py` 对 **7 个 R10.2 证据文件 + 5 个状态文档**
扫描 `scheme://user:PASSWORD@` 模式，**仅输出掩码与长度，不打印明文**：

| 文件 | 字面凭证 |
|---|---|
| `evidence/R10.2/` 全部 7 个文件 | **0** |
| `STATUS.md` / `TASKS.md` / `docs/CoBuildLog.md` / `docs/decisions.md` | **0** |
| `evidence/R10.2/independent-audit.md:222` | **0（假阳性）** —— 该处是 A 描述脱敏正则缺口时引用的**占位词 `password`**，非真实凭证 |
| `SESSION_STATE.md:36` | **1（真实，且为既有内容）** —— 见 §13.2 |

### 13.2 既有凭证的脱敏处置（**不重写历史，仅替换密码片段**）

`SESSION_STATE.md:36` 的 U16.2（2026-12-17）记录中含一条**本地 staging 容器**的
`DATABASE_URL`，其密码为明文。经 `git show HEAD:SESSION_STATE.md` 核实，
**该行在 `b2420af` 的已提交版本中即已存在**，**非 R10.2 引入**。

**处置**：`SESSION_STATE.md` 是授权明确允许 Main 更新的状态文档，且授权要求
"所有正式证据必须脱敏"。故以私有脚本 `PRIV/r102_redact_state.py` **仅替换密码片段为
`<REDACTED>`**，并断言：
- 匹配数 **恰 1**；
- **把 `<REDACTED>` 换回原值可字节精确还原全文**（证明零附带改动）；
- 替换后剩余字面凭证 **0**。

**历史叙述、结论、其余字节一律未动。**

### 13.3 自我披露的操作缺陷 **D29**（凭证进入会话转录）

为正向识别本轮服务身份，Main 执行了一次 `ps eww … | grep DB_URL/DATABASE`，
**该命令把一条本轮临时测试库的完整 DSN（含密码）打印进了会话转录**。
第二次同类调用被权限分类器正确拦截。

- **影响范围**：**仅会话转录**。**未进入任何证据文件、状态文档、commit 或远程**
  （§13.1 扫描证明 R10.2 全部证据与 4 个状态文档字面凭证为 0）。
- **凭证性质**：本轮**临时隔离测试库**（`mp_refactor_test` @ 127.0.0.1 本地容器）的口令，
  **非生产 / 非 Neon / 非 staging 凭证**。
- **纠正**：改用**仅打印 `MACROPULSE_DB_ALIAS`** 的方式完成身份识别（已成功识别四个进程）。
- **定级**：**操作卫生缺陷（非产品缺陷、非门禁失败）**，如实记录，不隐瞒。
- **建议**：后续单元识别进程身份时**只读 alias / cwd / 端口**，**禁止回显 `*_URL` 变量值**。

### 13.4 历史证据中的既有凭证暴露（**新发现 F8，本轮无权修改**）

同一 masked 扫描在**历史证据**中另发现 **5 个文件**含 `scheme://user:PASSWORD@` 模式：

```
evidence/U01/baseline-inventory.md
evidence/S17/live-demo-script.py
evidence/S18/live-demo-script.py
evidence/U16.2/make_staging_pins.py
evidence/U16.2/test-results.md
```

**授权明令禁止修改历史 evidence 内容**，故 Main **未触碰其中任何一个**，
仅如实登记为 **F8**，移交人类授权专门的脱敏单元处理。
**这也是本轮不创建 checkpoint 的附带理由之一**：若未来提交，需先完成该脱敏 pass。

---

## 14. 收尾复核回执（全部证据与状态文档落盘之后）

**复核时间 2026-12-18T08:34:24Z**（`date -u`）。

| 复核项 | 命令 | 结果 |
|---|---|---|
| 历史证据 5 个 SHA-256 | `shasum -a 256 evidence/R10/*.md evidence/R10.1/checks.md` | **5/5 与写入前完全一致** ✅ |
| 受版本控制的改动范围 | `git diff --name-only HEAD` | **恰 5 个**：`SESSION_STATE.md`、`STATUS.md`、`TASKS.md`、`docs/CoBuildLog.md`、`docs/decisions.md` ✅ |
| 暂存区 | `git diff --cached --name-only` | **空** ✅ |
| 工作树状态 | `git status --porcelain` | 5 × `M` + `?? evidence/R10/` + `?? evidence/R10.2/` ✅ |
| **可执行代码树 == b2420af** | 上述三项合并推论 | **`src/ tests/ scripts/ migrations/ app/ pyproject.toml` 零改动** ✅ |
| HEAD | `git rev-parse HEAD` | **`b2420af9f9d4b0c7534d104b686c929851e8b403`**（未 amend）✅ |
| 本地 R 系列 tag 数 | `git tag -l "macropulse/refactor-20261217/*"` | **11**（R01–R09 + R05.1 + R08.1）✅ |
| R10 系列 tag（本地） | `git tag -l "…/R10*"` | **空** ✅ 未伪造 |
| R10 系列 tag（远程） | `git ls-remote --tags origin "refs/tags/…/R10*"` | **空** ✅ 未伪造 |
| 远程候选分支 | `git rev-parse origin/codex/macropulse-refactor-20261217` | **`d6442a8…`（R09）** —— 未被本轮改动 ✅ |
| 远程保护分支 | 同上 | `origin/main` **`0d2fbbe9…`**、`origin/innovationlab-upgrade` **`809d8ba3…`** —— 未移动 ✅ |
| 字面凭证（7 证据 + 5 状态文档） | `PRIV/r102_secret_scan.py`（掩码输出） | **0**（`SESSION_STATE.md:36` 已为 `<REDACTED>`；`independent-audit.md:222` 为 A 的占位词，假阳性）✅ |
| 本轮服务进程 | `ps -p 89423 -p 89426 -p 92631 -p 92632` | **0 存活** ✅ |
| 用户原有 API | `ps -p 10402` | **仍在运行** ✅ |

**最终证据清单（7 文件 / 3139 行，全部已落盘）**：

| 文件 | 行数 | 归属 |
|---|---:|---|
| `readiness.md` | 263 | Main |
| `independent-audit.md` | **777** | **Agent A 独占** |
| `reproduction.md` | **456** | **Agent B 独占** |
| `architecture.md` | 181 | Main |
| `remaining-gates.md` | 395 | Main |
| `debt-register.md` | 439 | Main |
| `checks.md` | 628 | Main |

---

**签署**：Main（独立验收负责人）· R10.2 · 候选 `b2420af` · **最终判定 HOLD**
**Agent A / Agent B 的独立结论原样保留，Main 未篡改。分歧已在 `debt-register.md` §3 显式裁决并保留双方表述。**