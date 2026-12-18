# R10 · 独立复现验证报告（Agent B）

## 0. 头部 / 角色 / 环境指纹

- **角色**：Agent B — 独立复现验证者（Independent Reproduction Verifier），单元 R10（Final Independent Validation）。
- **未实现声明**：本人**未实现任何受验收的代码**。本报告的全部数值期望均由本人独立手工 / Decimal 推导，全部失败反例均由本人独立构造。**不采纳实现方的声明、既有测试数字、评分或 PASS 陈述作为证据**；既有套件仅作为"在 HEAD 上可复现通过"的旁证，本人另以 457 项独立探针重新推导 oracle。
- **报告生成 UTC 时间**：`date -u` → **Fri Dec 18 05:11:48 UTC 2026**（写入时刻；探针执行跨 04:37–05:11 UTC）。
- **精确 SHA**：
  - 当前 worktree HEAD（= R10 的 PREV = R09 提交）：`d6442a8469857ad7512720be4a4b0ceb2b410ac8`（`git rev-parse HEAD` 实测）。
  - 分支：`codex/macropulse-refactor-20261217`；`git status --porcelain` 实测**干净**（唯一新增为本报告文件）。
  - BASE（任务给定）：`809d8ba369dbc51396affc506c9e72c962c2954a`。
  - 原始审计点 U16.6（任务给定）：`a15316cbdecbfdf3a305ef935ab80180ccd804df`。
  - R09 文档回滚基线 `a806178f356df9c1070bf16b25cf371e36523233`：实测为 HEAD 的**祖先**（`git merge-base --is-ancestor` 通过）。R09 文档中 "PREV a806178" 指 R09 之前的基线，与本报告 "PREV = d6442a8（R09 已应用）" 是不同语义，二者一致，无代码矛盾。
- **环境指纹**（实测）：Python **3.13.14**（`~/venvs/mp-dev/bin/python`，非 anaconda）；streamlit **1.68.0**；sqlalchemy **2.1.10**；httpx **0.29.0**；pytest **9.2.0**；plotly **7.2.0**；平台 darwin 24.6.0。
- **可写范围**：仅本文件 `evidence/R10/reproduction.md`。全部草稿脚本 / 探针 / 日志位于仓库之外：`/Users/henryliu/.macropulse/refactor/refactor-20261217/R10/B/`。只读 git 查询；无数据库创建 / 修改；无服务启动；无浏览器运行；无完整 pytest；无网络请求；无付费调用；无依赖安装；无 git 状态变更。
- **验证范围与局限（NOT VERIFIED 绝不记为 passed）**：
  - 已验证：经济语义引擎层（E1–E4、A1、A3）、R09 合成证明契约、时间语义、分页 / 缓存失败语义、恢复路径、U16.7 回归契约（89 域 + 14 AppTest + U16.3 11 + R09 20 + import_boundaries 8 + R02 61 在 HEAD 上无活库通过）。
  - **NOT VERIFIED**：活体 staging 快照计数（Overview 8 行、GDPC1 653 事件、proxy growth 66 stored updates）。`data/` 实测仅含 `fixtures/sample_observation.json`，**无 staging 快照**，无法独立重算这些计数。仅能就**已提交 pin**（`evidence/U16.2/staging-pins.json` u14）独立重算 delta 与 before_cutoff 日期。
  - **NOT VERIFIED / 不可执行**：浏览器内 rerun 竞态的实际触发（禁止浏览器运行）；生产多资产 / 多 venue 能力（R09 为合成证明，生产实现延期）；真实日历 / 真实交易所 intraday replay。
  - 跨 compaction 续接：PM1–PM5、PE1–PE4 于上一段撰写并执行（其 `*.results.json` 持久化于草稿目录），本段修复 PE5 并新增 PE6/PE7/PA1/PA2/PR1。各阶段耗时见 §8。

---

## 1. 独立推导 oracle 表（输入 → 手工期望 → 实测 → 判定）

容差约定：价格 / delta 用**精确 Decimal，无价格容差**；OLS 统计量 tol 1e-12；t 临界值对照**公开 Student-t 表** tol 5e-5；指数化非基期 tol 1e-9（基期**精确** 100.0）。

| # | 输入 | 手工期望（推导） | 实测 | 判定 | 单位 / 容差 / 理由 |
|---|---|---|---|---|---|
| O1 | 月度 lag1，Y 缺 2 月：X{Jan5.0,Feb5.25,Mar5.5} Y{Jan4.0,Mar4.4} | 恰 1 对 (X Feb5.25, Y Mar4.4)；排除 x_no_record@Jan、y_no_record@Feb | 同 | ✅ | 精确日历键；缺失二月必须移除三月对 |
| O2 | 同上，朴素位置移位 `zip(x[1:],y)`（破坏版） | 与日历 oracle **不同**（Feb X↔Jan Y, Mar X↔Mar Y） | 不同 | ✅ | 反例判别原始 lag bug |
| O3 | 季频 lag1 / 年频 lag1 | 3 个月 / 12 个月移位 | 同 | ✅ | FREQUENCY_STEP_MONTHS |
| O4 | `_shift_months(2024-03-31,-1)` | 2024-02-29（闰年夹取） | 同 | ✅ | 日夹取 |
| O5 | yoy：2024 各月 4.0，2025-01=5.0 | (5/4−1)×100 = **25.0** | 25.0 | ✅ | 精确 Decimal；先变换后配对 |
| O6 | partial_observed 2025（缺 2 月，值=月号） | 均值 **76/11**，observed=11，missing=(2,) | 76/11 | ✅ | Decimal(76)/Decimal(11)，tol 1e-12 |
| O7 | partial 2024 完整 1..12 | 均值 **6.5**，observed=12 | 6.5 | ✅ | 精确 |
| O8 | complete_12 同输入 | 仅 emits 2024；2025 命名 incomplete(USA,2025,11,(2,)) | 同 | ✅ | 严格 12 月策略 |
| O9 | 一成员 release=None | availability=None + reason `unknown_release_time` | 同 | ✅ | 不可证明则不捏造 |
| O10 | 一成员 release==retrieval | availability=None + reason `retrieval_proxy` | 同 | ✅ | 摄取代理非发布 |
| O11 | OLS 噪声样本 x=1..5, y=2.1,3.9,6.2,7.8,10.1 | ȳ=**6.02**, Sxx=10, Sxy=19.9, Syy=**39.708**, slope=**1.99**, intercept=**0.05**, SSE=**0.107**, df=3, SE=√(SSE/df)/√Sxx | 同 | ✅ | 精确 Decimal；tol 1e-12（本人曾误用 ȳ=6，已纠正） |
| O12 | t_0.975(df) df∈{1,2,3,4,5,10,20,30} | 公开表 {12.70620,4.30265,3.18245,2.77645,2.57058,2.22814,2.08596,2.04227} | 同 | ✅ | tol 5e-5，独立于实现的连分式 |
| O13 | n=2 拟合 | status insufficient_df，r=±1，R²=1，SE/CI=**None** | 同 | ✅ | 自由度守卫，不捏造区间 |
| O14 | 指数化 USA base 20000 / CHN base 0.464 | 基期两国均**精确 100.0** | 100.0 / 100.0 | ✅ | IEEE754  hostile 0.464 基期特例 |
| O15 | CHN 2021 = 0.47328/0.464×100 | ≈102（非基期无特例） | 101.99999999999999 | ✅ | tol 1e-9 |
| O16 | 同 vintage 冲突值 2.1 vs 2.9（全排列） |  raised reason `conflicting_values`（与序无关） | 同 | ✅ | 闭合 reason |
| O17 | 同 vintage 不同 source（全排列） | reason `ambiguous_source`；显式 source 过滤可解 | 同 | ✅ | 闭合 reason |
| O18 | first-wins 破坏版选择器 | 逆序下 2.4 vs 2.1（**序依赖**）；引擎两序均 2.4 | 同 | ✅ | 反例判别原始 E4 bug |
| O19 | as_of=2026-03-15，release 2026-03-15T23:59:59Z | **含**（UTC 日末包含） | 含 | ✅ | 包含式 UTC 日 cutoff |
| O20 | release 2026-03-16T01:00+02:00 | =2026-03-15T23:00Z → as_of 03-15 **含** | 含 | ✅ | 偏移归一 UTC 日 |
| O21 | 自有链 100.125/99.875/99.875/101.5 | before_cutoff=**2025-03-09**；revision_cutoff=**2025-04-15**（同值再发布跳过）；delta=**−0.250** | 同 | ✅ | Decimal(99.875)−Decimal(100.125)=−0.250 |
| O22 | GDPC1 pin 22768.866→22749.846 | delta=**−19.020**；before_cutoff=2024-04-25−1=**2024-04-24** | −19.020 / 2024-04-24 | ✅ | 精确 Decimal；朴素浮点=−19.020000000000437（伪影被引擎避免） |
| O23 | release==retrieval（含跨偏移等瞬时） | confirmed index **absent**；archive unavailable | 同 | ✅ | 摄取代理永非发布 |
| O24 | 单确认发布 | revision_cutoff=None，delta=None，verified=False，row2 cutoff "unavailable" | 同 | ✅ | 不捏造修订点 |
| O25 | 显式 close_time 17:00Z，pub 16:30Z | ok（覆盖虚构 16:00Z）；默认 16:00Z 下 16:30Z=after_close | 同 | ✅ | 显式收盘覆盖约定 |
| O26 | pub==close / +1µs | ok / after_close（包含边界） | 同 | ✅ | 收盘边界包含 |
| O27 | pub 18:00Z（默认 close 16:00Z，release 21:05Z） | after_close（release_time **永非** close） | 同 | ✅ | 收盘≠发布戳 |
| O28 | 未知 cutoff precision | status unknown_precision（拒绝，不猜） | 同 | ✅ | KNOWN_CUTOFF_PRECISIONS={date,instant} |
| O29 | NY 2026-03-07/03-08 12:00 wall | EST−5 / EDT−4（DST 始于 3/8 第二个周日） | 同 | ✅ | zoneinfo 独立事实 |
| O30 | London 2026-03-28/03-29 12:00 wall | GMT+0 / BST+1（BST 始于 3/29 最后周日） | 同 | ✅ | zoneinfo 独立事实 |
| O31 | 分页 announce 101 serve 100 then empty | **raise**（非 100 行偏表）；破坏版 legacy 返回 100 | raise / 100 | ✅ | 反例判别原始 A1 截断 |
| O32 | 1000 行 / 2 页（page_size 500） | 首末行保留 + sha256(canonical) 全序一致 | 同 | ✅ | 完整性校验和 |
| O33 | retries=1 首次 ConnectError | 2 次尝试后成功；retries=0 → 1 次即 raise | 同 | ✅ | 有界 GET 重试 |
| O34 | 请求 pin ns:1 应答 409 / 应答 ns:2 | DatasetRevisionConflict（行前拒绝） | 同 | ✅ | R04 同总数内容swap 检测 |
| O35 | 缓存：失败→失败→成功→成功 | 失败重执行（计数增），成功命中（计数冻结） | 1→2→3→3 | ✅ | st.cache_data 不存异常 |
| O36 | 市场阻断 fallback | 纯 str == text_summary（无富组件），含 SYNTHETIC TEST DATA | 同 | ✅ | 组件无关降级 |
| O37 | economy 过滤无匹配 | 0 事件 + 命名被滤组（非静默截断） | 同 | ✅ | filter-to-empty 诚实 |
| O38 | R09 27 组合（pub/known/effective × −1/0/+1µs @20:00Z，东京戳） | 三者均 ≤close → 8 True / 19 False | 同 | ✅ | 包含式手工 oracle，无价格容差 |

**oracle 失配数：0**（全部 38 项手工 oracle 与引擎一致；详见 §2 探针）。

---

## 2. 探针清单（ID / 攻击 / 期望 vs 实测 / 草稿路径）

草稿根目录：`/Users/henryliu/.macropulse/refactor/refactor-20261217/R10/B/`。每个探针写 `{PID}.results.json`。汇总器 `_tally.py`。

| PID | 攻击 / 覆盖 | 期望 vs 实测 | 通过/失败 | 草稿文件 |
|---|---|---|---|---|
| PM1 | 日历 DST / 早收 / 假日 / 下一 session（3 venue × 5 日，固定偏移手工 oracle + zoneinfo 交叉） | 全部一致 | 73 / 0 | `pm1_calendar_dst.py` |
| PM2 | **P3-1 复现**：27 组合矩阵（东京戳，retrieved+3 日仅 provenance，未来 effective 阻断，naive 四字段 fail-closed，不可信 origin） | 8 True/19 False 等全一致 | 37 / 0 | `pm2_matrix27.py` |
| PM3 | 身份碰撞字段 / registry 隔离 / split ±1µs / FX 有序对·逆·零·不支持 / 不可变性 | 全一致（修正本人 oracle 后） | 38 / 0 | `pm3_identity_split_fx.py` |
| PM4 | vintage tie 全 120 排列精确 pin / dup 折叠 / 无 carry-forward / loader 拒绝 / **P3-2 硬化缺口** | 契约一致；缺口如实断言 | 19 / 0 | `pm4_vintage_loader_hardening.py` |
| PM5 | **P3-1 复现**：re-export 对象同一性 / 冷导入两序（fresh subprocess，无 streamlit/plotly 泄漏，defaults 仅 macro） | 全一致 | 7 / 0 | `pm5_registry_cold.py` |
| PE1 | lag 配对精确日历键 + 朴素移位破坏版 + 季/年/日夹取 + yoy + NULL 命名 | 全一致 | 13 / 0 | `pe1_lag_pairing.py` |
| PE2 | 双命名年策略 partial/complete_12 + 贡献计数 + 元数据继承 + 可证明可用时间 + NULL 取代 + 冲突月守卫 + ONE-fit | 全一致 | 35 / 0 | `pe2_annual_policies.py` |
| PE3 | OLS 手工 Decimal + 公开 t 表 + 守卫 + fsum 抵消 + 无因果措辞 | 全一致（修正本人 ȳ 后） | 47 / 0 | `pe3_ols_fit.py` |
| PE4 | 共同基期指数化（0.464 hostile）+ 严格正基期 + 缺失非零 + 跨币种规模拒绝 | 全一致（修正本人 oracle 后） | 19 / 0 | `pe4_index_units.py` |
| PE5 | resolve_latest 全排列 max vintage + 闭合 reason 序无关 + first-wins 破坏版 + as_of 包含/偏移/缺失排除 | 全一致（修正本人 3 处后） | 17 / 0 | `pe5_vintage_conflict.py` |
| PE6 | replay/three_timepoints/cutoff 边界/代理/单发布/缺失端点/同值跳过/revision chains/marks/timeline 四日期/GDPC1 pin | 全一致（修正本人 3 处后） | 63 / 0 | `pe6_replay_cutoff.py` |
| PE7 | session 对齐显式收盘覆盖/包含边界/未知 precision/非交易/naive=UTC 生产约定 vs fixture fail-closed/confirmed reasons/DST 事实 | 全一致 | 38 / 0 | `pe7_time_semantics.py` |
| PA1 | **自有 fake transport** A1 反例：100/101-then-empty/dup/drift/oversize/overrun/refuse-not-truncate/1000 行校验和/重试计数/revision pin + legacy 破坏版 | 全一致 | 23 / 0 | `pa1_pagination.py` |
| PA2 | 缓存失败不缓存（headless AppTest）+ revision 键维度 + scoped .clear() + vintage_mode ValueError + 付费永不缓存/重试 | 全一致 | 14 / 0 | `pa2_cache_failure.py` |
| PR1 | 恢复路径：市场 fallback 组件无关 / filter-to-empty 命名 / 空样本诚实 empty fit / 代理 archive unavailable | 全一致（修正本人 2 处后） | 14 / 0 | `pr1_recovery.py` |
| **合计** | | | **457 / 0** | |

**焦点 pytest（HEAD，无活库，实测计数与耗时）**：

| 文件 | 结果 | 耗时 |
|---|---|---|
| `tests/test_r09_point_in_time.py` | 20 passed | 0.15s（合并批） |
| `tests/test_u16_3_market_adapter.py` | 11 passed | （合并批） |
| `tests/test_import_boundaries.py` | **8** passed（T2 AST 后继，含 evasion + positive control） | （合并批） |
| `tests/test_u16_2_union_reconcile.py` | **10 skipped**（全部 "guarded disposable cluster not configured (R01)"，DDL 前 fail-closed） | 0.04s |
| `tests/test_u16_7_releases_timeline.py` | **89 passed** | 0.42s |
| `tests/test_u16_7_timeline_ui.py` | **14 passed** | 7.80s |
| `tests/test_r02_pagination.py` | 61 passed | 0.21s |
| `tests/test_replay_lab.py`（3 节点：toggle-back / default-latest / history==chart==CSV） | 3 passed | 4.08s |

合并批（R09+U16.3+import_boundaries+union_reconcile）：**39 passed, 10 skipped, 0.20s**。隐藏 skip 扫描：上述焦点文件**无** `pytest.skip/importorskip/xfail/skipif`（grep 实测为空）；唯一 skip 为 union_reconcile 的守卫式跳过（`-rs` 确认理由）。

---

## 3. 逐 ID 发现（E1–E4 + A1/A3/A6）

> 字段：原始问题 / BASE 状态 / R09(HEAD) 状态 / 独立方法 / 期望 vs 实测 / 证据 path:line / 判定 / 残余风险 / 优先级 / owner / 是否阻断当前发布。
> BASE 状态以原始审计 U16.6 的问题框架描述；本人独立验证均在 HEAD `d6442a8` 上以自有 oracle 完成，不采纳实现方陈述。

### E1 — 发布 / vintage / 修订 / cutoff（point-in-time 可用性）
- **原始问题**：look-ahead；以摄取时间冒充发布；捏造发布日期；carry-forward / 回填。
- **BASE 状态**：审计框架指认存在以 retrieval 推断发布、cutoff 边界不严的风险。
- **R09(HEAD) 状态**：`confirmed_publication` 要求 release≠retrieval（按 UTC 瞬时，跨偏移相等仍为代理）；`confirmed_release_index` 仅收录确认发布；`replay_at_cutoff` 包含式 UTC 日 cutoff，状态闭合（empty/no_confirmed_release/after_cutoff/ok）；`three_timepoints` before_cutoff=first_release−1，revision_cutoff=首个**异值**后续确认发布（同值再发布跳过）；缺失 release 在 as_of 下**排除**，绝不以 retrieval 替代。
- **独立方法**：PE5（as_of/冲突）、PE6（replay/three_timepoints/边界/代理/单发布/缺失端点）、PE7（confirmed reasons）、PM2/PM4（fixture）。
- **期望 vs 实测**：全部一致（O19–O24、O27、O38）。
- **证据**：`src/macropulse/analysis/publication.py:19-29`；`src/macropulse/views/replay.py:173-198,306-381`；`src/macropulse/views/vintage_archive.py:474-589`；`src/macropulse/analysis/vintage.py:229-333`。
- **判定**：**VERIFIED**（引擎层，合成）。活体快照计数 **NOT VERIFIED**（无快照）。
- **残余风险**：生产 intraday replay / 真实日历验证延期（fixture-proof.md:19 自述 A6/E1 open）。
- **优先级**：P1（核心正确性）。**owner**：analysis/views 引擎。**阻断当前发布**：**否**（引擎契约已验证；生产数据接线属延期 A6/E1，非回归）。

### E2 — 聚合（年策略）
- **原始问题**：partial 与 strict-12 混用；缺失月零填；不可证明可用时间被捏造。
- **R09(HEAD) 状态**：双命名策略 `partial_observed`（观测成员均值，全组 emits 含零观测，evidence 全真才 real 否则 excluded，quality ungraded）与 `complete_12`（先 resolve_monthly 含 NULL 取代，仅 12 观测年 emits）；`_verified_availability`=全确认时 max release 否则 None+reason；共享 kernel。
- **独立方法**：PE2（35 项，手工 Decimal 76/11、6.5，策略对比经 ONE `compute_pair_research`）。
- **期望 vs 实测**：一致（O6–O10）。
- **证据**：`src/macropulse/analysis/aggregation.py:52-352`。
- **判定**：**VERIFIED**。**残余风险**：引擎层无重大。**优先级**：P1。**owner**：analysis/aggregation。**阻断**：**否**。

### E3 — 拟合 / OLS 精度
- **原始问题**：delta/slope 浮点伪影；n=2 捏造 CI；因果措辞。
- **R09(HEAD) 状态**：`fit_ols` 用 `math.fsum`；状态优先级 empty/insufficient_n/constant_x/constant_y/insufficient_df/ok；n=2 无 SE/CI；`student_t_ppf_975`（Lentz 连分式）匹配公开 t 表；描述性非因果；ONE fit 供 chart+summary+export；manifest 可重算。
- **独立方法**：PE3（47 项，手工 Decimal 噪声样本 + 公开 t 表）、PE6（delta Decimal）、A3 接线读。
- **期望 vs 实测**：一致（O11–O13、O22）；本人曾误用 ȳ=6（应 6.02），引擎正确，已纠正。
- **证据**：`src/macropulse/analysis/research.py:1023-1109`；`src/macropulse/ui/renderers/research.py:347-609`。
- **判定**：**VERIFIED**。**优先级**：P1。**owner**：analysis/research。**阻断**：**否**。

### E4 — 同 vintage 冲突序无关
- **原始问题**：first-wins 序依赖；歧义 source 被静默选取。
- **R09(HEAD) 状态**：`resolve_latest` max vintage；精确 dup 折叠；`VintageConflictError(reason, detail)` 闭合 reason（ambiguous_source/conflicting_values/mixed_units/malformed_row）全排列序无关；显式 source 过滤；按 indicator 分区；`_sort_key` 洗牌不变。
- **独立方法**：PE5（17 项，全排列 + first-wins 破坏版判别）、PM4（fixture tie 全 120 排列）。
- **期望 vs 实测**：一致（O16–O18）。
- **证据**：`src/macropulse/analysis/vintage.py:75-92,229-333`。
- **判定**：**VERIFIED**。**优先级**：P1。**owner**：analysis/vintage。**阻断**：**否**。

### A1 — 分页完整性
- **原始问题**：legacy break-on-empty 截断（announce 101 serve 100 → 静默 100 行偏表）。
- **R09(HEAD) 状态**：`_get_all` 自页一 pin `X-Total-Count`，逐页校验，early-empty/drift/oversize/overrun/duplicate-identity 均 raise 并丢弃累加器；`X-Dataset-Revision` 响应 pin + `X-Dataset-Revision-Pin` 请求 pin（409 DatasetRevisionConflict）；有界 GET 重试；失败永不缓存。
- **独立方法**：PA1（23 项，自有 fake transport + legacy 破坏版判别）、PA2（14 项，失败不缓存）、R02 套件 61 passed。
- **期望 vs 实测**：一致（O31–O35）。
- **证据**：`src/macropulse/views/client.py:205-395`；`src/macropulse/views/fetch.py:83-148`。
- **判定**：**VERIFIED**。**优先级**：P1。**owner**：views/client + fetch。**阻断**：**否**。

### A3 — ONE fit 供 chart+summary+export；manifest 可重算
- **原始问题**：多处拟合在 chart/summary/export 间分歧。
- **R09(HEAD) 状态**：`compute_pair_research` 单一入口（validate→complete_12 预滤→sample 一次→fit 一次）；renderer:347 单一 `comp` 供 sample/fit 至 summary、scatter+add_fit_line、fit_rows、pair/regression export CSV、manifest（含精确 CSV 文本）。`sample_id`=sha256(canonical_json({parameters,rows}))；`csv_sha256` 与 code_sha 分离；`research_run_id`=规格子集 sha256。
- **独立方法**：接线读（research.py:347-609）、PE2 one-fit n 校验、PE3 拟合精度。
- **期望 vs 实测**：一致（接线层）；manifest 结构可重算性已核。
- **证据**：`src/macropulse/ui/renderers/research.py:347,348,356,372-381,399,406,463,579,597-609`；`src/macropulse/analysis/research.py:1582,1594-1680`。
- **判定**：**VERIFIED**（接线）。**优先级**：P1。**owner**：ui/renderers/research。**阻断**：**否**。

### A6 — 多资产 / 多 venue 生产能力
- **原始问题**：身份约束缺 venue 维度；R09 内存证明 ≠ 生产多资产能力。
- **R09(HEAD) 状态**：`uq_observation_identity` = (indicator_id, country_iso3, period, vintage, source_id)，**无 instrument/venue/symbol** 维度。R09 合成证明通过其契约；生产多资产延期。
- **独立方法**：P2-2 读 `models.py:199-207`；PM3 身份碰撞（fixture）；PM5 registry 隔离。
- **期望 vs 实测**：约束列确认缺 venue 维度；fixture 身份区分已验证。
- **证据**：`src/macropulse/db/models.py:199-207`；`tests/r09_market_fixture.py`。
- **判定**：**OPEN**（未来 multi-venue 设计阻力；**非当前 macro 缺陷**）。R09 证明作为合成 **VERIFIED**；生产多资产 **NOT APPLICABLE / 延期**。
- **残余风险**：未来同 symbol 多 venue 上市将违反 `uq_observation_identity`；生产多资产前需 schema 设计（instrument/venue 维度）。
- **优先级**：P2（未来设计）。**owner**：db schema / 未来 market feature。**阻断当前发布**：**否**（macro-only 生产；fixture-proof.md:19 自述延期）。

---

## 4. 四项 R09 carry-forward 独立判定

### P2-1 — `scripts/smoke_browser.js` setReplayMode rerun 竞态
- **机制评估（无浏览器运行，纯代码机理）**：`setReplayMode`（:4170）点击 radio（:4177）后，`waitForFunction`（:4178–4182）确认的是**客户端 DOM `input[type="radio"]:checked` 状态**，**并非服务端 rerun 完成**；随后固定 `waitForTimeout(1500)`（:4183）是启发式等待；:4184 一次性 `stException.count()`、:4384 一次性 `.st-key-replay-cutoff.count()`。若 rerun+重渲染慢于 1500ms（冷缓存 / 慢主机），一次性 count 可能观测到**rerun 前的陈旧 DOM**（cutoff 控件仍在）→ 假失败 "cutoff date_input persists in latest mode"。
- **产品行为独立验证**：headless AppTest 确定性 pin —— `tests/test_replay_lab.py:314/324`（toggle-back 移除 cutoff）、`:476/486`（default latest 无 replay-cutoff）、history==chart==CSV —— **3 passed**。
- **历史单次失败**（`evidence/R09/checks.md:7`）与机制**一致但未证实**（禁止浏览器运行，无法复现触发）。R09 作者已自述 "plausible but unproven… Retain U10 timing risk"，无脚本/产品改动。
- **判定**：**测试 harness 同步弱点（T3 族）**。**不**自动归类为 flaky；**不**自动升级为当前发布阻断。
- **严重度 / 范围**：**P2**（测试 harness 可靠性）；仅 `scripts/smoke_browser.js`。**阻断当前发布：否**。
- **建议（未实施，只读）**：以条件轮询 `waitForFunction`（cutoff 控件消失 / 无 stException 的稳定后 rerun 条件）替代固定等待 + 一次性 count。

### P2-2 — `models.py` uq_observation_identity 实际列
- **实测列**：`UniqueConstraint("indicator_id","country_iso3","period","vintage","source_id")`（`src/macropulse/db/models.py:199-207`），**无 instrument/venue** 维度。
- **判定**：未来同 symbol 多 venue 碰撞属 **A6 设计阻力**，**非当前 macro 数据损坏**（macro 身份按 source 唯一）。**未做任何 schema 变更**（只读）。
- **严重度 / 范围**：**P2**（未来设计）；`db/models.py:199-207`。**阻断当前发布：否**。

### P3-1 — `fixture-proof.md:15`（27-case）/ `:17`（冷导入两序）是否有已提交 artifact
- **实测**：`evidence/R09/` 仅含 `checks.md` + `fixture-proof.md`（散文声明），**无任何已提交的 27-case 探针或冷导入脚本 artifact**。
- **本人独立复现（HEAD d6442a8）**：PM2 27 组合矩阵（37 项：三者均 ≤close → 8 True/19 False，东京戳，retrieved+3 日仅 provenance，未来 effective 阻断，naive 四字段 fail-closed，不可信 origin）+ PM5 冷导入两序（7 项：fresh subprocess，无 streamlit/plotly 泄漏，defaults 仅 macro）。**契约成立**。
- **判定**：缺口在于"声明的 artifact 未提交"，而非契约失败。**严重度 P3**（文档/证据完整性）。**阻断当前发布：否**。
- **注**：fixture-proof.md:3 引 PREV a806178（HEAD 祖先）；本人复现在 HEAD d6442a8。

### P3-2 — 零/非法价格、 malformed event 输入硬化
- **PM4 确认的 fixture-only 缺口**：零价 "0" 被 load 接受；负价 "-5" 被接受；缺失 event key → **TypeError**（非 ValueError）；多余 event key → **TypeError**；字符串时间戳 → **AttributeError 崩溃**（`except ValueError` 未覆盖，**非 fail-closed**）；None 值 → 渲染为字符串 "None"。
- **判定**：这些是**超出 R09 证明契约**的输入硬化边缘（契约本身——可用性/身份/vintage/split/FX——通过）。生产 loader（`views/client.py`）有自身身份校验；R09 fixture `load()` 是测试助手。**延期生产实现非缺陷，除非证明违反其契约——并未违反**。
- **严重度 / 范围**：**P3**（fixture 硬化）；`tests/r09_market_fixture.py` load()。**阻断当前发布：否**。
- **建议（未实施）**：fixture loader 可拒绝非正价格、校验 event keys、捕获 AttributeError/TypeError 以 fail-closed 解析——属测试助手硬化，非产品修复。

---

## 5. 测试质量评估

### 5.1 破坏版判别（断言在原始 buggy 行为下会 FAIL）
| 原始 bug 族 | 破坏版（仅草稿） | 判别结果 | 探针 |
|---|---|---|---|
| lag 位置移位 | `zip(x[lag:],y)` | 与日历 oracle 不同（错配 Feb X↔Jan Y） | PE1 |
| E4 first-wins 序依赖 | `setdefault` 首见优先 | 逆序 2.4 vs 2.1；引擎两序均 2.4 | PE5 |
| A1 break-on-empty 截断 | legacy `if not page: break` | 返回 100 行偏表；引擎 raise | PA1 |
| delta 浮点伪影 | 朴素 `a-b` | −19.020000000000437 vs Decimal −19.020 | PE6 |

结论：最高风险项的 oracle **能判别**原始缺陷；非"恒真"断言。

### 5.2 子串 / 源串断言弱点
- `tests/test_import_boundaries.py`（8 项）已用 **AST walk**（T2 **RESOLVED**）：处理 alias / from-import / 嵌套 / 相对导入；注释与字符串不可见；含 evasion 用例 + positive control。
- **残余**：`tests/test_u16_7_releases_timeline.py:2074-2078` 纯度检查仍为子串（`"import streamlit" not in src` 等），**可被注释假阳性 / `from streamlit import x` 规避**；但**由 fresh subprocess 探针兜底**（:2081-2090，`PYTHONPATH=repo_src` 实导入并断言 returncode 0 + "PURE"），且本人 PM5 冷导入两序独立佐证。整体稳健，子串弱点不构成实际漏检。

### 5.3 隐藏 skip
- 焦点文件（R09 / U16.3 / U16.7 域 / U16.7 UI / import_boundaries / R02 / replay_lab）**无**隐藏 skip（grep 实测为空，全部 passed）。
- 唯一 skip：`test_u16_2_union_reconcile.py` 10 项，理由 "guarded disposable cluster not configured (R01)"，**DDL 前 fail-closed**（`_engines` fixture 在所有守卫环境变量缺失时先 skip；部分存在则 raise）。`create_all` + `ALTER TABLE … DROP NOT NULL` 仅在受守卫的一次性库执行。本人运行**未触发任何 DDL**。

### 5.4 风险 → fixture → 独立 oracle → 断言 映射（最高风险项）
| 风险 | fixture | 独立 oracle | 断言 |
|---|---|---|---|
| E1 look-ahead / 代理冒充发布 | 自有链 100.125/99.875/…+ 代理行 | release≠retrieval UTC 瞬时；before=first−1；包含日 cutoff | PE6 O21/O23/O24；PE7 O27 |
| E4 同 vintage 序依赖 | 2.1/2.9 同 vintage 全排列 | 闭合 reason 序无关；first-wins 判别 | PE5 O16/O17/O18 |
| A1 截断 | 自有 fake transport 101/100 | pin 总数逐页校验；legacy 判别 | PA1 O31/O32 |
| E3 精度 / 捏造 CI | 噪声样本 + n=2 | 手工 Decimal + 公开 t 表 | PE3 O11/O12/O13 |
| E2 缺失月零填 | 缺 2 月 2025 | 76/11 均值 + missing=(2,) | PE2 O6/O8 |
| 缓存失败被存 | counting fake + AppTest | 失败重执行 / 成功命中 | PA2 O35 |

---

## 6. 与无依据先前声明的明确分歧

1. **不采纳** `checks.md:4` 的 "3,370 passed in 293.03s" 作为本人验证证据。本人以**自有焦点选择 + 457 项独立探针**重新推导；先前整合计数仅为声明，非本人证据。
2. **不采纳** `fixture-proof.md:15/:17` 的 27-case / 冷导入散文为"已由 artifact 验证"。**无已提交 artifact**；本人 PM2/PM5 独立复现。
3. 任务 pin 的**活体计数**（Overview 8 行 / GDPC1 653 事件 / proxy growth 66 stored updates）**NOT VERIFIED**（无 staging 快照）。本人仅就**已提交 pin** 独立重算 delta（−19.020）与 before_cutoff（2024-04-24），二者匹配；原始值取自 committed pin，**未从活体快照独立重推**。`archiveBefore 2023-04-26` 为 committed pin（archive 可见性概念，区别于 first-release before_cutoff 2024-04-24），本人未独立重算（依赖活体链最早 vintage）。
4. **P2-1 历史失败**：本人**不**将其归类为已证实 flaky，**不**升级为产品发布阻断；机制合理但未证实，产品行为已 headless 验证。
5. **R09 内存证明 ≠ 生产多资产能力**：本人明确区分；A6 生产多资产 OPEN/延期，非当前缺陷。

---

## 7. 本人手工 oracle 纠错记录（诚实披露）

以下均为**本人探针/oracle 设计错误**，**非引擎缺陷**；引擎在每一例中均正确。修正后全绿。
- **PM3**：仅加载 2 equity 行时期望排除 `[]`；loader 正确命名未提供腿 → 改为 `["fix:unavailable","macro:unavailable"]`。
- **PE3**：误用 ȳ=6（Σy=30.1 → ȳ=**6.02**），致 6 项失败；引擎正确（intercept 0.05、SSE 0.107、Syy 39.708）→ 改为动态 Decimal 均值。
- **PE4**：误期望仅 2020 为合格共同基期；2020+2021 两国均严格正 → 二者皆合格。
- **PE5**（本段修复）：(a) first-wins 破坏版在同序下与引擎相等 → 改为比较**两序**（2.4 vs 2.1）证序依赖；(b,c) 误用 `str(e.args[0])`（完整 "reason: detail"）→ 改用 `e.reason`。
- **PE6**（本段）：(a) "四日期值互异"过强（vintage==release 日期为数据巧合，GDPC1 pin 亦然）→ 改为 obs/pub/retrieval 三异 + 独立字段正控；(b) 代理行加入**同组**改变 chain latest（5.0−100.125=−95.125 正确）→ 改用独立 period；(c) miss_first 为 confirmed 非 stored → 修正过滤。
- **PR1**（本段）：(a) 市场 session 缺 "close" 字段 → 改用模块自有工厂；(b) 空输入 incompatible frequencies 正确 raise → 改用兼容指标并新增守卫正控。

**最终：457 项独立检查全通过，0 失配；焦点套件全通过（唯一 skip 为守卫式 union_reconcile）。**

---

## 8. 阶段耗时（实测，跨 compaction 续接）

- 会话起点（上一段）：**04:37:51 UTC**；发现/契约推导结束：**04:47:11 UTC**（≈9.3 min）。
- PM1–PM5 + PE1–PE4 撰写/执行：上一段（04:47:11 起）。
- 本段（PE5 修复 + PE6/PE7/PA1/PA2/PR1 撰写/执行 + 焦点 pytest + carry-forward 核验）：至 **05:11:48 UTC**（本段≈12 min；焦点 pytest 计算合计≈15s）。
- 报告撰写：05:11:48 UTC 起。
- 说明：PM/PE 早期探针的确切逐阶段墙钟跨越 compaction 边界，以上为可测时间戳；总跨度起点至报告≈34+ min。无单一运行超 60s（最长焦点批 U16.7 UI 7.80s）。

---

## 9. 独立签名

本人 Agent B 以**自有手工/Decimal oracle** 与**自有失败反例**独立完成上述复现；未实现受验收代码；未采纳实现方声明/既有数字/评分/PASS 作为证据；全部草稿位于仓库外私有目录；唯一仓库写入为本文件。所有 NOT VERIFIED 项均如实标注，未记为 passed。

- 验证 HEAD：`d6442a8469857ad7512720be4a4b0ceb2b410ac8`（clean）。
- 独立探针：**15 个，457 检查，457 通过 / 0 失败 / 0 oracle 失配**。
- 焦点回归：R09 20 + U16.3 11 + import_boundaries 8 + U16.7 域 89 + U16.7 UI 14 + R02 61 + replay_lab 3 全通过；union_reconcile 10 守卫式跳过（无 DDL）。
- 四项 carry-forward：P2-1 harness 同步弱点（P2，产品已 headless 验证）；P2-2 约束缺 venue（P2 未来设计）；P3-1 无已提交 artifact，本人已复现（P3）；P3-2 fixture 硬化缺口（P3）。
- **P0：无。P1：无新增阻断**（E1–E4/A1/A3 引擎契约 VERIFIED）。**当前发布阻断：无**。
- 残余开放项：A6 生产多资产/多 venue（延期，P2）；活体快照计数 NOT VERIFIED；P2-1 浏览器竞态实际触发不可执行（禁止浏览器）。

— Agent B（独立复现验证者），2026-12-18 UTC
