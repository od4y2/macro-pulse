# R10.2 · 技术债重新分级台账与审计关闭矩阵（Main）

> 候选 `b2420af9f9d4b0c7534d104b686c929851e8b403`
> 原始基线：R10 首次报告 **P0×0 / P1×5 / P2×7 / P3×9 = 21 项**
> **本文件不重写 R10 报告，不修改 Agent A / Agent B 的独立结论。**
> 分歧一律保留并裁决（§3），**不为提高评分而降级**。

**字段口径（每项 13 字段）**：
① 原始 ID ② 原始严重程度 ③ 文件及具体位置 ④ 可复现条件 ⑤ 影响范围
⑥ **独立核查结果（本轮）** ⑦ **当前严重程度** ⑧ 是否已由 R10.1 解决
⑨ 是否阻断**当前功能发布** ⑩ 是否阻断**未来多资产生产化**
⑪ 推荐修复方式 ⑫ 预估工作量 S/M/L ⑬ 推荐优先级及后续责任阶段

**风险分类标签**：`功能` / `数据` / `付费安全` / `架构` / `测试基建` / `未来扩展` / `治理`

---

## 0. 汇总

| 项 | R10 首次 | **R10.2 复核后** |
|---|---|---|
| P0 | 0 | **0** |
| P1 | 5 | **4**（A6 / E1 / S1 / N1，**全部属未来范围**） |
| P2 | 7 | **6**（T3 / A2 / N2 / N4 / P2-2 / **N6-M6 治理**） |
| P3 | 9 | **11**（原 9 项 + A1、T1、S2 三项失效模式已闭合后降级） |
| **R10.1 真正解决** | — | **2 项功能/基建**（§2-N3 哨兵契约、A4 配套）**+ 1 项部分**（N6/M6，见 §3 裁决） |
| **仍 open** | 21 | **19**（含 N6/M6 的口径未闭合部分） |

> **计数口径说明**：B 记"已解 3 / open 18"（把 N6/M6 计为已解）；
> Main 记"**功能与基建已解 2 / 口径未闭合 1 / open 19**"。
> **差异的唯一来源是 N6/M6**，已在 §3 显式裁决，**两个结论都保留**。

**当前界定范围**（宏观-only、非部署、付费关闭、不合并主分支）内：
**无 P0、无功能性阻断**。**但存在一项强制门禁口径未闭合**，它不构成功能风险，
却使 R 系列最终验收无法给出无条件 GO（见 §3 与 `checks.md` §7）。

---

## 1. 五项原始 P1 的独立再判（不继承范围性非阻断结论）

> 授权明令："**重点复核全部五项 P1。不得仅凭之前报告中的范围限定自动判定为非阻断。**"
> 下列每项均由**本轮反例或源码直读**定级；Main 直读证据在下表"Main 直核"列。

| 原 ID | 原级 | B 的独立定级 | A 的架构侧状态 | **Main 直核** | **Main 现级** | 降级/维持理由 |
|---|---|---|---|---|---|---|
| **A1** 分页静默截断 | P1 | **P3**（21 项 MockTransport 反例全过） | VERIFIED | `views/client.py:205-228` 直读：总数由首页 `X-Total-Count` 钉住，每页校验，早空页/超量/溢出/非 list 全部 raise，**累加器整体丢弃**；G17-b 8 指标全页 200；G19 两环境全分页行数 == 库内行数 | **P3** | **原始失效模式（静默截断）已被反例证明消除**。降级依据是**失效模式已消**，不是范围话术 |
| **E1** 发布 vs 可交易时间 | P1 | **P1（盘中）** | OPEN | `views/replay.py:33-37` 直读：cutoff 明写 **UTC DATE（DAY precision, INCLUSIVE）**；G21 实测 2024-04-24 排除 / 04-25 可用；**G20 F4 实证**每行 `release_time == retrieval_time` | **P1（盘中/生产）** | **失效模式仍在**，不降级。阻断未来盘中/实盘；不阻断当前宏观-only |
| **T1** 测试库靶向/抖动 | P1 | **P3**（partial config → 连接前 fail-closed；三守卫全缺 → skip） | VERIFIED（守卫设计侧） | 本轮全套 pytest 在守卫库上运行：**3371 passed / 0 failed / 0 skipped**；A 独立实测三变量全缺时 **5 skipped 且原因明文**（非静默通过） | **P3** | 原始失效模式（误靶向/抖动）由 fail-closed 守卫消除；残留 `create_all` 归 N2、惰性 URL 归 N7 |
| **S1** 付费边界/超时预算 | P1 | **P1（付费启用）** | VERIFIED（架构侧）/ PARTIAL（总时限） | **直读 `briefing/llm.py:424-425`**："a total-deadline watchdog is **deferred R08 debt**" 注释仍在；**`grep -rn pending_reconcile src/macropulse/ops/ scripts/ app/` = 0** —— 该状态仅存在于 `guard.py` / `db/models.py` / 一个测试，**无对账 worker**。G20 实测四等待有界、名义 worst-case **275 < 300** | **P1（付费启用）** | 两项 defer **从未落地**，不降级。当前付费关闭故不阻断；付费一旦生产启用即阻断 |
| **S2** 上游详情泄漏 | P1 | **P3**（递归脱敏全红act；闭合错误面） | VERIFIED | **G20 本轮实测**：transport / HTTP 状态 / malformed JSON / 空 prose **四类全部脱敏**，响应仅 `{error_code, correlation_id}`；日志脱敏器对配置密钥与含密钥模式值整值屏蔽 | **P3** | 主泄漏面已闭合（本轮活体实证，非继承）。残留 `client.py:188-189` 错误文本含 `base_url + response.text[:200]`（base_url 为回环非密） |

**Main 结论**：五项原始 P1 中，**A1 / T1 / S2 的原始失效模式确已闭合**（降 P3），
**E1 / S1 的失效模式仍在**（维持 P1，仅阻断未来范围）。
**此结论与 Agent B 完全一致，且 Main 以直读与活体探针独立支撑，未继承范围性话术。**

---

## 2. 完整 21 项台账

### P1 族（原 5 项）

---

**#1 · A6 · 观察值身份仅限宏观面板** `未来扩展` `数据`

① A6 ② **P1** ③ `db/models.py:206 uq_observation_identity`；`catalog.py:20 FREQUENCIES`
④ 同 symbol 双 venue / 同国同日双证券 → 身份碰撞；`country_iso3` NOT NULL + FK；无 daily/intraday 频率
⑤ 多资产 / 股票身份**不可存储**
⑥ **B 反例实测**：持久化身份列恰为 `[indicator_id, country_iso3, period, vintage, source_id]`，无 venue/listing；`country_iso3` nullable=False；FREQUENCIES 仅 monthly/quarterly/annual。**A 实测**：`src/` 零 instrument/issuer/listing/venue，合成模型仅在 `tests/r09_market_fixture.py`。**Main 直核**：G19 两环境 `pg_get_constraintdef` 返回 `UNIQUE (indicator_id, country_iso3, period, vintage, source_id)`，与 B 一致
⑦ **P1（多资产）** ⑧ **否** ⑨ **否**（宏观身份按 source 唯一，当前无损坏） ⑩ **是**
⑪ 身份维度扩展（venue/listing 或独立 instrument 表）+ 频率扩展 + 专门多资产单元（需 schema 授权）
⑫ **L** ⑬ **P1 · 多资产生产化单元**。**synthetic proof 不计为已交付能力**

---

**#2 · E1 · 生产盘中时间语义** `数据` `未来扩展`

① E1 ② **P1** ③ `views/replay.py:306 replay_at_cutoff`（UTC 日）；`features/releases_timeline.py:1058 align_publication_to_session`
④ 同一 UTC 日 00:30Z 与 23:30Z 两次发布，在该日 cutoff **均 available**
⑤ 盘中 / 实盘决策不可表达
⑥ **B 探针**证实同日不同时刻均可用；**Main 直读** `replay.py:33-37` 明写 DAY precision INCLUSIVE；**Main G20 F4 实证** `release_time == retrieval_time`（检索代理，非发布时点）；`_as_utc` 截断至 UTC 午夜
⑦ **P1（盘中）** ⑧ **否** ⑨ **否** ⑩ **是**
⑪ 真实交易所日历 + 时段对齐 + 盘中语义 + 来源可信度分级
⑫ **L** ⑬ **P1 · 多资产/盘中单元**

---

**#3 · S1 · 总时限 watchdog + pending_reconcile 对账 worker** `付费安全`

① S1 ② **P1** ③ `briefing/llm.py:424-425`（defer 注释）、`:81 LLM_TIMEOUT_MAX=250`；`views/client.py:38 BRIEFING_TIMEOUT=300`；`ops/scheduler.py`
④ slow-drip 服务器逐 chunk 重置 read timeout → 拉伸总墙钟；未知超时留 `pending_reconcile` 但**无 worker 对账**
⑤ 付费生产启用
⑥ **Main 直核（本轮）**：defer 注释仍在；`ops/ scripts/ app/` 中 `pending_reconcile` **零引用**（仅 `guard.py`/`db/models.py`/`test_r03_paid_boundary.py`）。**G20 实测**四等待有界、名义 275 < 300、key 仅走 header。**B**：竞态测试仅 5 线程非多进程
⑦ **P1（付费启用）** ⑧ **否** ⑨ **否**（付费关闭，`briefingGenerationTriggered=false`） ⑩ **是（付费生产）**
⑪ 落地总时限 watchdog + 对账 worker + 多进程竞态测试
⑫ **M** ⑬ **P1 · 付费启用前置单元**
> **安全侧积极事实**：`pending_reconcile` 是**持有**状态，**绝不盲目重发**（`guard.py:62,490`），故当前不构成重复扣费风险；缺的是**自动对账**。

---

**#4 · N1 · 版本未 bump（云端 stale-wheel）** `未来扩展` `功能`

① N1 ② **P1** ③ `pyproject.toml:7 version="0.1.6"`；`app/dashboard.py:64-76` 无保护导入 15 个新模块
④ 云端安装旧 wheel → 新模块 ImportError
⑤ 云端部署
⑥ **B 实测**版本仍 0.1.6，dashboard 顶部裸导入 renderer。**Main 本轮独立佐证**：本机已安装 dist 为 **0.1.5**（陈旧），且 `__editable__.macropulse-0.1.5.pth` 指向**原仓库** `src` —— **该风险类别在本机真实存在**；G18-b 正是为排除此假通过而用独立 wheelenv 证明 **113/113 模块可从 0.1.6 wheel 导入**
⑦ **P1（云部署）** ⑧ **否** ⑨ **否**（本轮非部署） ⑩ **是（云部署）**
⑪ bump 版本 + wheel-proof 纳入 CI + 保护性导入
⑫ **S** ⑬ **P1 · 部署前置**

---

**#5 · N6/M6 · 新增 analysis SCC** `架构` `治理` —— **见 §3 裁决**

① N6/M6 ② **P1**（R10 定级，HOLD 理由 #2） ③ `analysis/research.py:74`；`analysis/__init__.py` facade；`analysis/aggregation.py:48`
④ R09 引入 research ↔ facade 静态包环
⑤ 强制门禁 `QUALITY_GATES.md:7` "No new cycle"
⑥ **三方结论不一致**：**B** 自有 Tarjan 复现 1→2→1，判"环已消"；**A** 双口径实测，口径 (ii) **7→8→8 且边集零差分**，判 PARTIAL；**Main 自有扫描器独立复现 A 的全部关键数字**（§architecture.md §1）
⑦ **P2（治理/验收口径）** —— **无运行时危害**（A 的 19 例冷导入在 R09 与 HEAD 均全通过；Main G18 27/27 + wheel 113/113）
⑧ **部分**：口径 (i) 已闭合，口径 (ii) **未闭合**
⑨ **否**（不构成功能风险） —— **但阻断 R 系列最终验收 GO**（强制门禁口径未闭合，R10.2 无权修改 `src/` 或 prompt package 以闭合）
⑩ 否
⑪ 二选一：**(a)** 在 `QUALITY_GATES.md` 显式钉住边解析规则并把 analysis 与 views 两条链一并列入"静态包边"豁免（附两序冷导入证据）；**(b)** 把 `analysis/__init__.py` 改为 PEP 562 `__getattr__` 惰性导出（保持 `__all__` 与对象身份），**两种口径下环都消失**，新测试同时覆盖口径 (ii)。**A 与 Main 均推荐 (b)**
⑫ **S**（(a) 文档）/ **S–M**（(b) 惰性化 + 测试）
⑬ **最高优先 · 需人类授权的独立小单元**（R10.2 不得自行实施）

---

### P2 族（原 7 项）

---

**#6 · §2/N3 · 哨兵 harness 契约漂移** `测试基建`

① N3/§2 ② P2 ③ `scripts/smoke_browser.js:7256 runSentinelSession`；`ui/renderers/provenance.py:758`
④ R09 harness 不点击 "Load service diagnostic" → `st.json` 永不出现 → 哨兵会话必败
⑤ 哨兵浏览器回归面
⑥ **A 逐行核实 + 39 例负向探针**（P11/P12/P13/P14/P15 全 REJECT）；**Main 完整 harness** db-sentinel 4 步通过；**Main 移动端独立探针 55 检查 ALL_TRUE + 19/19 负向探针被拒**
⑦ **已解** ⑧ **是** ⑨ 否 ⑩ 否 ⑪ 无需（残留缺口另立 N-A2/N-A3/N-A5） ⑫ — ⑬ **已关闭 · R10.1**

---

**#7 · T3 · 111 处静态等待** `测试基建`

① T3 ② P2 ③ `scripts/smoke_browser.js`（`waitForTimeout`）
④ 固定睡眠致 flake / 拉长墙钟；`clickTab:542` 的 2500ms 仍被哨兵会话调用
⑤ 浏览器门禁稳定性
⑥ **A 实测** R09 **111** → HEAD **110**（哨兵自身 1200ms 已移除）；**B 独立 grep 亦得 110**；`STEP_TIMEOUT` 两点同为 `:438 = 60_000`，**无超时膨胀**
⑦ **P2** ⑧ 否 ⑨ 否 ⑩ 否（但**不得声称"浏览器门禁稳定"**）
⑪ 以事件驱动状态等待替换全部静态睡眠 ⑫ **M** ⑬ P2 · harness 维护

---

**#8 · A2 · renderer 复杂度门禁文档缺失** `架构`

① A2 ② P2 ③ 六个 `ui/renderers/*.py`；`docs/`
④ new >15 / depth >5 需逐项理由 + 直接测试，未见文档
⑤ 可维护性
⑥ **B grep docs/** 仅泛提 complexity；**A 实测** `render_overview` 753 行 / M109、`render_comparison` depth 8
⑦ **P2** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 补逐项复杂度理由 + 直接测试对应表 ⑫ **S** ⑬ P2 · 文档/维护

---

**#9 · A4 · 哨兵回归面失效（配套项）** `测试基建`

① A4 ② P2 ③ 同 §2/N3
④ 哨兵面静默失效 ⑤ 回归覆盖
⑥ 与 N3 同源；点击门控修复后回归面恢复可达（A 探针 + Main 完整 harness + Main 移动端探针三方证实）
⑦ **已解（配套项）** ⑧ **是** ⑨ 否 ⑩ 否 ⑪ 无需 ⑫ — ⑬ **已关闭 · R10.1**
> **注意**：A4 **主项**（缓存粒度 / 快照）仍 PARTIAL —— `views/fetch.py:73 CACHE_TTL=60` 仍在，见 §4 矩阵。

---

**#10 · N2 · 模型 / 迁移列类型分歧** `数据` `测试基建`

① N2 ② P2 ③ `db/models.py:294-296 BriefingClaim.briefing_run_id`（无显式类型 → 推断 Integer）vs `alembic/versions/bcc78be651f0_initial_schema.py:49 sa.BigInteger`；`tests/conftest.py:86-95 create_all`
④ 测试库（create_all）与迁移库对同表发布不同列类型
⑤ schema parity
⑥ **B 实测**：模型该列无显式类型、迁移为 BigInteger、`test_db_models.py` 中 BigInteger 断言 **0**；`BriefingPaidLedger.briefing_run_id` 显式 BigInteger（作者知问题但仅修新表）
⑦ **P2** ⑧ 否 ⑨ 否（当前量级 Integer 未溢出） ⑩ 否（但**须补 parity 测试否则永不被门禁发现**）
⑪ 显式列类型 + 列类型 parity 测试 ⑫ **S** ⑬ P2 · db/models 维护

---

**#11 · N4 · numpy / pandas 未声明测试依赖** `测试基建`

① N4 ② P2 ③ `pyproject.toml:12 dev=["pytest>=8","ruff>=0.6"]`
④ 全套依赖契约外使用 numpy / pandas
⑤ "可从声明依赖复现全套"
⑥ **B grep** pyproject 无二者；**A 独立复核**：`tests/test_regression.py:34 import numpy as np`、`tests/test_briefing_lab.py:43 import pandas as pd`；runtime 9 项与 dev 2 项**均不含**；`src/`/`app/` 中仅出现在"禁止导入"的 docstring 里
⑦ **P2**（A 记 P3，B 记 P2；**Main 采 B 的 P2**，因它直接证伪"可从声明依赖复现全套"这一验收主张）
⑧ 否 ⑨ 否 ⑩ 否 ⑪ 声明测试依赖 ⑫ **S** ⑬ P2 · 构建/依赖

---

**#12 · P2-2 · 身份约束缺 venue** `未来扩展`

① P2-2 ② P2 ③ `db/models.py:206`（同 A6）
④ ZZTEST 同 symbol 双 venue 碰撞 ⑤ 多资产身份
⑥ 与 A6 同源，B 反例证实；Main G19 约束定义直核一致
⑦ **P2** ⑧ 否 ⑨ 否 ⑩ **是**（与 A6 同） ⑪ 同 A6 ⑫ **L** ⑬ P2（多资产阻断归 A6）· 多资产单元

---

### P3 族（原 9 项）

---

**#13 · E4/M5 · assembly 显示标记无 parity 测试** `架构` `数据`

① E4(M5) ② P3 ③ `views/assembly.py:74-104 provenance_rows`（A 定位 `:82-92 newest_by_period`）；`tests/test_views.py:283-311`
④ 显示标记与 `resolve_latest` 无 parity 测试
⑤ 可维护性 / 语义混淆风险
⑥ **B 实测**：`is_latest_vintage` 仅 DISPLAY FLAG，按周期 max-vintage 计算，**与行序无关**（洗牌不变，319 标记 == 319 周期），**绝不**喂 resolve/replay；**A 直读** `:82-92` 确认较弱策略循环仍在；`test_views.py` 不 import `resolve_latest`
⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否
⑪ 补"显示标记 vs 选择器"语义文档 + 边界测试（**注意二者在 eligibility 过滤下应当分歧，非字面 parity**）
⑫ **S** ⑬ P3 · views 维护

---

**#14 · T2 · 子串断言未全量迁移** `测试基建`

① T2 ② P3 ③ `tests/test_u16_7_releases_timeline.py:2074-2078` 等
④ 源串式断言脆弱、可被注释误判、漏 from 导入
⑤ 测试可维护性
⑥ **口径差异已解释**：R10 记 48 行 / 约 19 文件；**A 更宽模式得 64 行 / 19 文件**；B 实测该处仍在。中央 AST 检查器已 RESOLVED，**全量迁移 partial**；**新守卫只覆盖口径 (i)**
⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 迁移残留子串到中央 AST；新守卫补口径 (ii) ⑫ **M** ⑬ P3 · 测试维护

---

**#15 · M1 · load_rows 零覆盖** `测试基建` `未来扩展`

① M1 ② P3 ③ `tests/r09_market_fixture.py:266 load_rows`
④ ISO 字符串输入静默失败 / 未捕获异常
⑤ 扩展接缝证明
⑥ **B 新反例**：`grep -c load_rows tests/test_r09_point_in_time.py = 0`（**零覆盖**）；ISO-string day → **静默 unavailable**；ISO-string event → **AttributeError**（非 ValueError）；string value `"10"` → 边界未验证接受，下游 `quote()` TypeError
⑦ **P3** ⑧ 否 ⑨ 否 ⑩ **是（削弱扩展性证明）** ⑪ 类型硬化 + 接缝测试 ⑫ **S** ⑬ P3 · 多资产前置接缝

---

**#16 · M2 · harness 报告层缺陷** `测试基建`

① M2 ② P3 ③ `scripts/smoke_browser.js:7501`（`results.length < 23`）、`:7502`（SENTINEL `< 24`）、`:7533` flow 标志缺 u167
④ 完成度守卫阈值过期；flow 标志遗漏
⑤ **报告完整性**（非功能）
⑥ **Main 完整 harness 实测**：**25 个注册会话全部实际运行**（239 步），但守卫阈值仍为 **23**；`u167ReleasesTimelineFlow` 在 aggregate 中**零命中**。**A/B 独立复核一致**（A 更正 R10 的行号为 `:7501-7502`）
⑦ **P3**（A 记 P2；**Main 采 P3**，因本轮已**逐会话核实 25/25 实际运行**，缺陷仅影响"少跑时能否被发现"，不影响本轮结论有效性）
⑧ 否 ⑨ 否 ⑩ 否 ⑪ 修阈值 + 补 u167 flow 标志 ⑫ **S** ⑬ P3 · harness 维护
> **本轮未被该缺陷掩盖**：Main 不依赖守卫阈值，而是**逐会话枚举**核实 25/25。

---

**#17 · M3/P3-1 · R03 mock-ledger 缺失 / R09 探针无 artifact** `治理`

① M3/P3-1 ② P3 ③ `evidence/R03/`（无 `mock-ledger.md`）
④ 指名强制 artifact 缺失 ⑤ 证据完整性
⑥ **B `ls evidence/R03/`** 实测无该文件（实质内容在 checks/contract）
⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 记录缺口（**不得回填他单元证据**） ⑫ **S** ⑬ P3 · 证据治理

---

**#18 · P3-2 · fixture 输入硬化** `测试基建`

① P3-2 ② P3 ③ `tests/r09_market_fixture.py`（eligible/adjusted/quote/select_vintage/load_rows）
④ zero/neg/NaN/错类型价格、malformed event
⑤ **测试助手**（非产品）
⑥ **B 重跑反例**：equity zero/neg/NaN eligible **accepted**；fx zero/neg → ValueError、NaN → InvalidOperation；negative/string revision 单候选 accepted；mixed revision types → TypeError；naive published_at → False
⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否（测试助手） ⑪ fixture 输入校验 ⑫ **S** ⑬ P3 · 测试助手

---

**#19 · N5 · PROFILE_REGISTRY 死赋值** `架构`

① N5 ② P3 ③ `app/dashboard.py:120`
④ 赋值后无使用 ⑤ 死代码
⑥ **B grep app/+ui/** 无其他使用；**A 全仓实测恰 1 次**
⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 删除或使用 ⑫ **S** ⑬ P3 · 清理

---

**#20 · N7 · 遗留测试 URL 夹具（inert）** `测试基建`

① N7 ② P3 ③ `tests/test_u14_alfred_history.py:763`（硬编码 `macropulse_test` URL）
④ 惰性（import 被 monkeypatch，不建连接） ⑤ 测试卫生
⑥ **B 实测**该行仍在；惰性不构成连接风险
⑦ **P3** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 移除遗留 URL ⑫ **S** ⑬ P3 · 测试卫生

---

**#21 · N8/§0.2 · 授权溯源未落盘** `治理`

① N8 ② P3 ③ `docs/decisions.md:163`；`evidence/R10/readiness.md §0.2`
④ 授权溯源记录缺口 ⑤ 记录完整性
⑥ **本轮 Main 已在 `evidence/R10.2/readiness.md §0.2` 显式落盘**（不追溯改写他人文件）
⑦ **P3（本轮进一步缓解）** ⑧ 否 ⑨ 否 ⑩ 否 ⑪ 记录治理 ⑫ **S** ⑬ P3 · 证据治理

---

## 3. A / B 分歧裁决 —— N6/M6（**保留双方结论，不磨平**）

### 3.1 分歧陈述

| 方 | 结论 | 依据 |
|---|---|---|
| **Agent B** | **已解（closed）**，**且自行限定口径** | 自有 Tarjan 复现 SCC **1 → 2 → 1**（`reproduction.md` §2.2）。**B 在同节明文注记**："静态模块名边消环 **≠** 运行时父包初始化边消失 —— `import macropulse.analysis.aggregation` 运行时仍先执行 `analysis/__init__.py`"，并把结论限定为"门禁按**静态模块名边**口径已满足"。台账第 5 项亦写"保留运行时父包初始化注记" |
| **Agent A** | **PARTIAL** | 口径 (ii) **7 → 8 → 8**，R09→R10.1 **边集零差分**；运行时父包初始化边未变；豁免文本只点名 views；新测试把口径 (i) 固化，门禁**自我实现** |
| **Main（自有扫描器）** | **确认 A** | 独立实现复现：(i) 1→2→1、(ii) 7→8→8、(ii) `identical=true`；`gate.ii.no_new_cycle = false` |

**两个独立实现在关键数字上完全一致**，因此这不是测量争议，而是**口径争议**。

### 3.2 Main 裁决

1. **B 的测量正确，且 B 已自行披露运行时父包边未消。** 因此分歧**比表面更小**：
   **双方对事实无争议**，争议仅在于"**口径 (i) 单独是否足以满足强制门禁**"。
   B 未构造口径 (ii) 的图，故其"已解"台账项**不能覆盖**运行时父包边；
   Main 认为在门禁未钉住解析规则前，**不能仅凭口径 (i) 结案**。
2. **A 的分类正确且更完整**：该环**不是运行时危害**（19/19 冷导入在 R09 与 HEAD 均通过；
   Main G18 27/27、wheel 113/113 独立佐证），**但是真实的门禁口径歧义**。
3. **Main 拒绝仅凭口径 (i) 宣布胜利**，因为：
   - 授权明令"**不是修改扫描算法或统计口径隐藏循环**"——本轮虽未改扫描器，
     但产品拼写变更的**效果**正是让口径 (i) 不再产出该包边，而运行时边仍在；
   - `QUALITY_GATES.md:7` 的豁免**点名 views**，未泛化到 analysis；
   - **边解析规则未被写进门禁文本**，故"通过"与否取决于一条**未获授权的约定**。
4. **Main 同样拒绝把它渲染成功能缺陷**：无任何证据支持运行时风险。
   因此**严重度定 P2（治理）**，而非维持 R10 的 P1。
   **这不是为抬分降级**——功能风险确实不存在，且 Main 同时**上调了它的阻断性**：
   它**阻断 R 系列最终验收 GO**（见下）。

### 3.3 为什么它阻断最终 GO 而不阻断功能发布

- 授权 §12：**"强制门禁失败，HOLD"**、**"强制门禁缺失，HOLD"**、**"不得静默豁免"**。
- `QUALITY_GATES.md:7` 的 "No new cycle" 是**强制门禁**；在口径 (ii) 下**判定为 FAIL**。
- R10 已把它列为 **HOLD 理由 #2**，闭合条件为"**须消环或显式豁免**"。
- **两条闭合路径在 R10.2 均不可用**：
  (a) 需修改 `QUALITY_GATES.md`（**原始 prompt package，只读**）；
  (b) 需修改 `analysis/__init__.py`（**`src/`，本轮禁止修改**）。
- 故 R10.2 **无权闭合**，也**无权豁免**。→ **最终 GO 必须保留（HOLD）**，
  并把它作为**唯一剩余阻断项**移交人类裁决。

### 3.4 复现路径（供人类/后续单元直接复核）

```
# Main 自有扫描器（私有，不在仓库）
python PRIV/r102_scc_crosscheck.py
# → PRIV/R10.2/main/scc-crosscheck.json
#   points.{BASE,R09,R10.1}.scc_parent_inclusive = 7, 8, 8
#   r09_to_r101_edge_delta.ii.identical = true
#   gate.ii.no_new_cycle = false
# Agent A 独立实现
PRIV/R10.2/A/scan.py  → independent-audit.md §4.1/§4.2
# 冷导入无害性（R09 与 HEAD 均 19/19）
PRIV/R10.2/A/coldimport.py → coldimport-{R09,R10.1}.json
```

**若人类裁定口径 (i) 为权威**（并据此把 analysis 链与 views 链一并写入豁免），
则本项立即闭合，**剩余阻断项归零**；该裁定**不属于 R10.2 的权限**。

---

## 4. 原始 15 项审计关闭矩阵（A1–A6 / E1–E4 / T1–T3 / S1–S2）

> 状态词表：**VERIFIED / PARTIAL / OPEN / NOT APPLICABLE**。
> Main 状态综合 A 的架构侧判定、B 的功能/经济侧反例与 Main 本轮活体门禁；
> **凡 A 与 B 不一致者已在备注中标明**。

| ID | 问题 | **Main 状态** | 证据（本轮） | 剩余风险 | 关闭条件 |
|---|---|---|---|---|---|
| **A1** | 分页静默截断 | **VERIFIED** | `views/client.py:205-228` 直读；B 21 项反例；G17-b 全页 200；G19 两环境全分页行数 == 库内 | 同总数内容替换依赖 R04 revision pin（G21 已实证 409 保护） | 已闭合；混批并发回归已由 G21 覆盖 |
| **A2** | 页面编排集中 | **PARTIAL**（结构侧 VERIFIED） | 入口 4072→425 行、metric 和 121→4、深度 5→1、扇出 29→18；G17-b 导航六标签逐字一致 | 负担迁移进 renderer（M109 / depth 8）；无逐项复杂度理由 | 补 renderer 复杂度理由 + 直接测试对应表；tab 注册表 |
| **A3** | 重复计算 / 弱功能契约 | **PARTIAL** | 唯一 `compute_pair_research`；G19 两环境视图↔引擎**对象身份 `is` 相同**、21 字段逐点相等 | `features/research_cases.py:56-66` 仍依赖 9 个 views 子模块；容器仍 list/dict | 一次计算多视图消费的契约测试 + 容器类型级冻结 |
| **A4** | 缓存粒度 / 快照 + 诊断绕过 | **PARTIAL**（配套子项 **VERIFIED**） | **配套已闭合**：点击门控 + harness 可达 fail-closed（A 39 探针 / Main 完整 harness / Main 移动端 55 检查 + 19 负向探针）。**主项仍在**：`views/fetch.py:73 CACHE_TTL=60` | G1–G5 脱敏/回退缺口；G4 默认 null pin 不校验 count/head；G7 移动端零覆盖（**Main 已补活体覆盖，但 harness 仍缺**） | 修 G1/G2/G3/G4/G7；批次号显式进入分页与缓存键 |
| **A5** | 供应商双处分派 | **VERIFIED** | G20：`PROVIDER_BINDINGS` 恰 4 个、未知 system 拒绝、注册仅可加、生产绑定未动；**封闭 enum 拒绝未治理 provider** | 仅位置参数；`register_binding` 无不可变护栏 | kwargs 分派 + 不可变注册表护栏 |
| **A6** | 观察值身份仅宏观 | **OPEN** | G19 约束定义直核；B 反例；`src/` 零 instrument/venue | **仅测试设计，持久化未批准**；不计为生产能力 | 生产 schema + 迁移（需授权） |
| **E1** | 发布 vs 可交易时间 | **OPEN（日内）** | `replay.py:33-37` 直读 DAY precision；G21 边界实测；**G20 F4 实证 release == retrieval** | 盘前截止复用日终规则会看到同日稍晚发布 | 来源 + 可信度 + UTC 时点截止 |
| **E2** | 年度均值口径 | **VERIFIED** | 双政策具名 `aggregation.py:52-54`；B 反例 S9（complete_12 该年不产 vs partial_observed mean 15.0）；G19 年度内核唯一 | `annual_comparison.py:50` 仍旧式拼写（修复未系统化）；两政策不可无标签互换 | 改为直接子模块导入或惰性化 facade |
| **E3** | 导出无法可靠关联 | **PARTIAL** | G19 两环境 manifest **可重建双 CSV**；`sample_identity` / `csv_sha256` 分离 code/snapshot | pairs CSV **仍无 indicator_id**，关联只经 manifest | CSV 内嵌样本标识或强制 manifest 同行交付 |
| **E4** | 同版本冲突依赖顺序 | **PARTIAL** | 唯一 `resolve_latest` + `VintageConflictError` 闭合词表；B 反例 S8（20 次洗牌全 raise conflicting_values） | `views/assembly.py:82-92` 较弱展示策略并存（**已证为仅显示标记，不参与选择**） | 展示层委托 `resolve_latest`，或明写"仅展示标记" |
| **T1** | 测试库靶向 / 抖动 | **VERIFIED** | 本轮全套 **3371 passed / 0 skipped** 在守卫库上；A 实测三变量全缺 → **5 skipped 且原因明文**；B partial config → 连接前 fail-closed | `create_all` 掩盖列类型分歧（归 N2） | 补列类型 parity 测试 |
| **T2** | 源码字符串断言 | **PARTIAL** | 中央 AST 检查器 + **新守卫经反向验证**（R09 FAIL / HEAD PASS，20 形式枚举捕获 12） | 残留 **64 行 / 19 文件**；新守卫**只覆盖口径 (i)** | 全量迁移；新守卫补口径 (ii) |
| **T3** | 浏览器静态等待 | **OPEN** | A/B 独立 grep 均得 **110**（R09 111）；`STEP_TIMEOUT` 两点同值**无膨胀** | 固定延迟掩盖失败 / 拉长墙钟 | 全部改状态等待 |
| **S1** | 付费边界 / 超时预算 | **PARTIAL** | G20 四等待有界、275 < 300、key 仅 header；**Main 直核 watchdog defer 注释仍在、对账 worker 零引用** | 无总时限 watchdog、无对账 worker、竞态仅 5 线程 | 统一截止时间 + 对账 worker + 多进程竞态 |
| **S2** | 上游详情进入响应 | **VERIFIED** | **G20 活体四类脱敏全通过**，响应仅 `{error_code, correlation_id}`；日志脱敏器整值屏蔽 | `client.py:188-189` 条件性残留（base_url 为回环）；外部日志平台不在范围 | 错误回显标记在日志/API/UI/持久化四处为零的集成回归 |

### 4.1 Main 计数（每 ID 唯一状态，合计 15）

| 状态 | 数量 | ID |
|---|---:|---|
| **VERIFIED** | **5** | A1、A5、E2、T1、S2 |
| **PARTIAL** | **7** | A2、A3、A4、E3、E4、T2、S1 |
| **OPEN** | **3** | A6、E1、T3 |
| NOT APPLICABLE | 0 | — |

**与 Agent A 的 7 VERIFIED / 5 PARTIAL / 3 OPEN 的差异（已解释，不改写 A）**：
A 从**架构侧**把 **A2**（编排已解耦）与 **A4**（哨兵回归面已恢复）判为 VERIFIED；
Main 采**整项口径**——A2 的"逐项复杂度理由 + 直接测试"仍缺、A4 的**主项**
（`views/fetch.py:73 CACHE_TTL=60` 缓存粒度/快照键）仍在，故各降为 PARTIAL。
**两者对事实无分歧，仅关闭粒度不同。Main 取更严口径，且不为提高关闭率而上调。**

**R10.1 真正改变状态的只有 A4-配套与 T2**（+1 个经反向验证有效的 AST 守卫）。
**其余 13 项状态与 R10 首次一致**——这与 R10.1 仅动 4 文件的事实相符。

---

## 5. 本轮新发现（不在原 21 项内）

| ID | 发现 | 严重度 | 阻断当前发布 | 阻断多资产 | 证据 | 建议 |
|---|---|---|---|---|---|---|
| **F1** | `normalize_series` 由 payload **推断**频率，**从不**与目录声明对账；实测年度指标存下 `quarterly` | **P2（数据）** | 否（当前 payload 均形状正确） | **是**（新 provider 形状错误会静默污染频率） | **G20 实测** `frequency_mismatch=true`；`pipeline/normalize.py:140-141` | 归一化时对账目录频率，不一致则拒绝并具名报错 |
| **F2** | `source_catalog.system` 为**封闭 enum**，未治理 provider 被数据库拒绝（`DataError`），目录零增长 | **正向安全属性**（非缺陷） | — | — | G20 `closed_enum_refuses_ungoverned_provider` | 保留；建议在文档中明示为治理边界 |
| **F4** | 每一探针行 `release_time == retrieval_time` | 并入 **E1** | 否 | 是 | G20 F4 | 见 E1 |
| **F5** | **降级 + 重升级把 `dataset_generation` 重置为 0**，既有客户端 pin 全部失效 | **P3（运维）** | 否 | 否 | G17-a `generation_roundtrip` | 运维手册明示；或降级保留世代种子 |
| **F6** | harness **始终走正则回退路径**（viewer-markup，`nested=false`），嵌套 sentinel 读取路径在活体中**从未被真正执行** | **P2（测试基建）** | 否 | 否 | **Main 移动端探针 55 检查**；A 的 N-A2 | 补嵌套路径的活体覆盖；收紧回退匹配 |
| **F7** | harness `overviewFeedReference()` 用 **`vintage_mode=latest`** 作 URL 查询参数，但 API 只认 **`latest_vintage`** → FastAPI **静默忽略** → 实际分页**全部 3197 行**再客户端取组内最大，**从未行使服务端 latest 路径** | **P3（测试基建）** | 否 | 否 | **B §1.9 首报**；**Main 直核确认**：`smoke_browser.js:6852` 发送 `vintage_mode`；`api/routes.py:199` 参数名为 `latest_vintage`；`views/fetch.py:139-143` **产品侧映射正确**（`vintage_mode=="latest"` → `latest_vintage=True`）⇒ **纯 harness 缺陷，非产品缺陷** | harness 改用 `latest_vintage=true`；并加"未知查询参数即失败"的契约断言 |
| **F8** | **历史证据中既有明文凭证暴露**：5 个历史文件含 `scheme://user:PASSWORD@`（`evidence/U01/baseline-inventory.md`、`evidence/S17/live-demo-script.py`、`evidence/S18/live-demo-script.py`、`evidence/U16.2/make_staging_pins.py`、`evidence/U16.2/test-results.md`）；另 `SESSION_STATE.md:36` 一条（**已在本轮脱敏**） | **P2（安全/治理）** | 否（本地容器口令，非生产/Neon） | 否 | **Main masked 扫描**（`PRIV/r102_secret_scan.py`，只输出掩码）；`git show HEAD:SESSION_STATE.md` 证明**既有、非本轮引入** | **需人类授权的专门脱敏 pass**；本轮**禁止修改历史 evidence**故未触碰。**未来提交前必须先完成** |
| **N-A1…N-A13** | Agent A 的 13 项新发现（详见 `independent-audit.md` §9.3） | **无 P0/P1**；N-A1…N-A5 为 P2，其余 P3 | 否 | 部分 | A §9.3 | 见 A 报告逐项建议 |

> **A 明确声明未发现任何 P0/P1 级新缺陷**，且**未发现**被删除的既有断言、
> 被放宽以让错数据通过的匹配规则、超时膨胀、硬编码成功或被跳过的错误态。
> **Main 的完整 harness 逐会话核实与 19 项移动端负向探针独立支持该结论。**

---

## 6. 治理建议（下一阶段修复范围与优先级）

| 优先级 | 范围 | 项 | 工作量 | 说明 |
|---|---|---|---|---|
| **P0-治理（最高，需人类授权）** | **SCC 口径闭合** | N6/M6 · N-A1 | **S–M** | **唯一剩余验收阻断项**。推荐 A/Main 的方案 (b)：facade 惰性化 + 新测试覆盖口径 (ii) |
| **P1-前置（按启用顺序）** | 云部署前置 | N1 版本 bump + wheel-proof + 保护导入 | S | 部署前必须 |
| | 付费启用前置 | S1 watchdog + 对账 worker + 多进程竞态 | M | 付费开启前必须 |
| | 多资产前置 | A6 / P2-2 身份维度 + 频率扩展；E1 盘中语义 | L | 需 schema 授权与专门单元 |
| **P2-质量** | 数据正确性 | **F1 频率对账**；N2 列类型 parity | S | F1 是本轮新实测的数据风险 |
| | 测试基建 | T3 静态睡眠；F6 嵌套路径覆盖；N-A2/N-A3 哨兵回退与 null pin；M2 阈值 | M | |
| | 架构文档 | A2 renderer 复杂度逐项理由；A3 契约测试 | S–M | |
| | 依赖 | N4 声明 numpy/pandas | S | |
| **P3-清理** | T2 子串迁移、M1/M3/P3-2/N5/N7/N8、E4 语义文档、F5 运维说明 | | S–M | 可与上述并行 |

**系统性模式（A、B 独立复核一致，Main 确认）**：
"**已披露但无人承接**" —— E4 / N2 / N3 / S1 watchdog 均曾披露移交但后续未承接。
**R10.1 终于承接了 N3 与 N6 两项**，其中 N3 完全闭合、N6 仅闭合口径 (i)。
**建议：把"披露 → 承接 → 关闭"做成显式台账字段，避免 defer 注释成为事实上的永久豁免。**