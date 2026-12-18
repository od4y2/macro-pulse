# R10.4 — Agent B 兼容性与复现独立验收报告

- 单元: R10.4（对 R10.3 候选的独立最终验收）
- 角色: Agent B — Compatibility & Reproduction Verifier（未参与实现；所有期望值均由本 agent 自行推导，不以 Codex 声明为证据）
- 候选 HEAD: `abf0234d99b80f9d78e82e501faad758ba366822`
- R10.1 精确基线: `b2420af9f9d4b0c7534d104b686c929851e8b403`
- 工作目录: `/Users/henryliu/Developer/macro-pulse-refactor-20261217`
- 私有脚本/结果根目录（scratch，唯一可写区之一）: `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.4/agentB/`
- 本文件是 Agent B 在正式仓库内的唯一写入；其余全部产物位于 scratch。
- 日期: 2026-12-18

## 0. 结论速览（explicit verdicts）

| 维度 | 结论 | 标签 |
|---|---|---|
| 公共 API 兼容性（16 项 vs R10.1 精确基线） | **PASS** — 常规/公共用法完全兼容；3 处 P3 行为分歧仅限于 exotic introspection / monkeypatch / reload / del 场景，非产品缺陷 | NEWLY-EXECUTED |
| 冷导入与惰性加载真实性 | **PASS** — 12 cold cases × 2 trees = 24/24；包导入零子模块；按需加载；无递归/死锁/半初始化；错误不被吞；dir()/hasattr() 不触发加载；`__getattr__` 限定于闭合映射 | NEWLY-EXECUTED |
| Wheel 离线构建 + 隔离安装 | **PASS** — 离线构建 0.1.6，含 `.pyi`（字节一致），安装解析到隔离 site-packages，原仓库/worktree 均不在 sys.path，无 .pth/editable 拐杖；23 探针与 head 字节相等 | NEWLY-EXECUTED |
| 破坏性反向验证（sabotage） | 13 变体 + V0 对照（17/17）：**9 caught / 3 missed**；疑点 (a) 被驳斥、(b) 部分成立、(c) 确认 | NEWLY-EXECUTED |
| 数值/产品回归（自行推导） | **PASS** — b2 125 + views 88 + db 27 检查 × {head, r101, wheel} 三环境，结果 blob 逐字节相等；全部 phillips/timeline/q1 pin 复现；run_id crossover 在无服务条件下由 clone 复现 | NEWLY-EXECUTED / REPRODUCED |
| 聚焦 pytest（真实 worktree） | **299 passed**, exit 0；identity_guard 证明解析到 worktree src（压过 editable .pth） | NEWLY-EXECUTED |
| R10.2 证据复用影响 | 逐结果给出复用条件与实际核验；冷/wheel 直接失效已重跑取代；数值核心已复现；其余按模块字节不变 + 数据指纹一致条件 REUSED-VERIFIED；全量 pytest/ruff/CLI/browser 由 Main 持有，B 未执行 | 见 §10 |

**总体兼容性裁定: PASS（兼容）。** 公共 API 的 22 个导出、`__all__` 内容与顺序、star/from-import、对象同一性、签名、stub 一致性、序列化全部与 R10.1 基线一致；数值/产品行为逐字节不变。存在的分歧均为 P3 级、限于非常规内省/补丁/reload 语义，已逐一记录（§12），不构成产品缺陷，不阻断验收。

## 1. 方法论与环境

### 1.1 解释器与 editable 安装中和

- 解释器: `/Users/henryliu/venvs/mp-dev/bin/python`（3.13.14）。裸 `python` 为 anaconda，全程未用。
- 已知隐患: dev venv 的 editable 安装 `__editable__.macropulse-0.1.5.pth` 指向**原仓库** `/Users/henryliu/Developer/macro-pulse/src`，且 dist 版本陈旧（0.1.5 vs 候选 0.1.6）。
- 中和手段（cold/compat 探针）: `python -S -E -B` 跳过 site 处理 → .pth 永不被执行；再 `sys.path.insert(0, <tree_src>)`。dev site-packages 仅以**普通路径条目** append（`-S` 下其内部 .pth 不被处理），故 editable 钩子永不激活。每个子进程都断言 `macropulse.__file__.startswith(SRC)` 且原仓库 src 与 worktree src 均不在 sys.path（`cold_child.py:69-71`）。
- wheel 环境: 使用正常 site（`-E -B`，不加 `-S`），依赖由 rsync 复制并**排除 editable/.pth**；`wheel_identity.py` 证明解析到 wheelenv site-packages。
- 每次均打印/断言 `module.__file__`；wheel 环境额外证明 dist version=0.1.6、唯一 dist、无 .pth。

### 1.2 两棵源码树（git archive，只读快照）

- `headsrc/` = `abf0234` 归档（候选）
- `r101src/` = `b2420af` 归档（R10.1 精确基线）
- 所有 cold/compat 探针对两棵树各跑一遍，逐字段对比；sabotage 在隔离临时目录的副本上进行，绝不触碰正式 worktree。

### 1.3 边界遵守

- 未 cd 进原仓库；未修改 src/tests/scripts/migrations/app config/pyproject.toml/只读 prompt 包/任何既有 evidence。
- 未跑全量 pytest 或 browser harness（Main 持有）；仅跑聚焦测试文件。
- 未修改 `~/venvs/mp-dev`（只读，无 pip install 进入）；wheel 装入 scratch 下自建 fresh venv。
- 未触碰共享/用户数据库或服务；用户 API :8000（pid 10402）未发任何信号；未写 staging/原库/Neon。
- DB 核验仅 SELECT 访问既有只读 clone `mp_refactor_20261217_r102b`，`application_name=r104b_agentB`；不打印任何 URL/DSN/凭据。
- 无真实付费模型调用、无外部 provider/网络请求；wheel 离线构建（本地 setuptools + R10.2 本地 wheel，`--no-build-isolation`），无 PyPI。
- 无 git commit/tag/push、无 HEAD 移动、无 git stash；无嵌套委派；未读 Agent A 报告即形成自有结论。
- 沙箱拒绝 heredoc/多行 `python -c`：全部以 Write 工具落 `.py` 脚本，再经简单 Bash 运行。

## 2. 差异范围复核（NEWLY-EXECUTED）

`git diff --stat b2420af..abf0234` 精确为 4 文件 +230/−49：

| 文件 | 变更 |
|---|---|
| `evidence/R10.3/checks.md` | +65 |
| `src/macropulse/analysis/__init__.py` | 93 changed（重写为 PEP 562 惰性门面） |
| `src/macropulse/analysis/__init__.pyi` | +47（新增 stub） |
| `tests/test_analysis_imports.py` | +74（新增测试） |

- **无 pyproject 变更**（0.1.6 早于 b2420af）。
- `tests/` 差异为**纯新增**，无删除/弱化既有测试。
- 候选 `__init__.py` 结构（`src/macropulse/analysis/__init__.py`）：
  - `:21` `from importlib import import_module`
  - `:25-48` `_EXPORTS` 闭合映射（22 名 → owner 子模块）
  - `:49` `__all__ = list(_EXPORTS)`
  - `:50` `_SUBMODULES = frozenset((*_EXPORTS.values(), "publication"))`
  - `:53-61` `__getattr__`：`:54` 子模块分支、`:56-57` 闭合 AttributeError、`:58` 惰性 import、`:60` `globals()[name] = value` 记忆化
  - `:64-65` `__dir__`：`sorted(set(globals()) | _SUBMODULES | _EXPORTS.keys())`
- SCC 相关导入图事实（仅供 Agent A/Main 裁定，B 不做 SCC 结论）：
  - `src/macropulse/analysis/research.py:75` `from macropulse.analysis.aggregation import (...)`（绝对子模块导入）
  - `src/macropulse/analysis/research.py:80` `from macropulse.analysis.vintage import resolve_latest`
  - `src/macropulse/views/annual_comparison.py:50` `from macropulse.analysis import aggregation`（经门面 `__getattr__` 惰性取 aggregation）
  - `__init__.py` 内**零静态子模块导入**（AST 仅见 `from importlib import import_module`；sabotage V6 进一步证明字符串型 eager 会被冷测试捕获）。

## 3. 冷导入与惰性加载真实性（NEWLY-EXECUTED）

探针: `cold_child.py`（fresh `-S -E -B` 子进程，单 JSON 输出），驱动 `probe_cold.py`，汇总 `analyze_cold.py` → `results/cold.json` / `results/cold_summary.json`。12 cases × {head, r101} = 24 次冷运行；wheel 另证（§5）。

### 3.1 冷证明表（head = 候选；r101 = 基线）

| case | head 关键观测 | r101 关键观测 | 判定 |
|---|---|---|---|
| `pkg_first` | `cold_children=[]`, `cold_heavy=[]`；`dir_loads=false`；`hasattr(missing)=false` 且无加载；unknown-attr 消息与 r101 逐字相同；首个真实名 `hasattr(ALGORITHM_VERSION)` 加载全 4 子模块（research 链），其后 21 名零加载；22 名全部记忆化；`identity_bad=[]`；`initializing=[]` | `cold_children=`全 4（eager）；其余 dir/hasattr/unknown-attr 行为相同；`identity_bad=[]` | PASS（head 真惰性） |
| `agg_first` | 首导入 aggregation → `{aggregation, publication}`（publication 系 aggregation 自身静态导入所致，非门面）；`identity_bad=[]` | 全 4 | PASS |
| `vin_first` | `{vintage}` | 全 4 | PASS |
| `pub_first` | `{publication}` | 全 4 | PASS |
| `res_first` | 全 4（research 自身导入 aggregation/vintage） | 全 4 | SAME |
| `views_pairing_first` | 全 4 + heavy `[httpx, pydantic, sqlalchemy]`；`views_reexport_identity` 全 true | 全 4 + 同 heavy | SAME（heavy 来自 views 链，非 analysis 门面） |
| `lazy_access` | `cold_children=[]`；`p.ResearchRequest` 按需加载 research 链，`__module__=macropulse.analysis.research`，identity true；`resolve_latest`/`EXPECTED_MONTHS` 后续零新增 | `cold_children=`全 4；其余同 | PASS |
| `star` | star 前 `cold_children=[]`；`star_names==sorted(22)`，`star_equals_all=true`，`star_identity_bad=[]`；star 后全 4（`import *` 遍历 `__all__` 逐名 getattr，固有语义） | star 前全 4；其余同 | PASS |
| `from_each` | 每名 from-import 前 `cold_children=[]`；22 名 `from_identity` 全 true | 全 4；22 名全 true | PASS |
| `repeat_cache` | `same_module=true`, `repeat_identity=true`, `memoized_after_access=true`；reload 后仅保留已访问的记忆化名（1: ResearchRequest）；`after_reload_all` 22 名一致；`after_reload_identity_bad=[]` | 同，但 reload 重绑全 22 | PASS（reload 分歧见 D3） |
| `threads` | 22 线程并发 getattr：`thread_errors=[]`, `alive_threads=[]`, `thread_identity_bad=[]`, `initializing=[]` | 同 | SAME（无死锁/半初始化） |
| `bounded` | 8 个越界探针（json/os/sys/research_fake/aggregation_fake/missing_export/`__version__`/compute_pair_research_fake）全部 AttributeError，消息与 r101 逐字相同，`final_children=[]`（零加载） | 同消息，但 `final_children=`全 4（eager） | PASS（`__getattr__` 限定闭合映射） |

### 3.2 冷/惰性裁定

**PASS，24/24。** 包导入不加载任何子模块；aggregation/vintage/publication 单独导入不拉 research；research 按需加载；无递归/死锁/半初始化模块；错误不被吞（越界名抛 AttributeError 而非静默返回）；dir()/hasattr(missing) 不触发加载；`__getattr__` 严格限定于 `_EXPORTS`/`_SUBMODULES` 闭合映射。记忆化（`globals()[name]=value`）相对 R10.1 的 eager 绑定为新增优化，重复访问对象同一性保持。

## 4. 16 项公共 API 兼容性（vs R10.1 精确基线 b2420af）（NEWLY-EXECUTED）

探针: `compat_child.py` + `probe_compat.py` + `analyze_compat.py` → `results/compat.json`；冷相关项复用 `cold_child.py`。每项对两棵树各跑并逐字段对比。

| # | 项目 | 证据 | head vs r101 | 判定 |
|---|---|---|---|---|
| 1 | 22 导出（内容+值） | `pkg_first.all`（22 名同序）；`signatures` 记录 type/module/qualname/非 callable 的 value repr | 完全一致 | PASS |
| 2 | `__all__` 内容+顺序 | `pkg_first.all`；stub `stub_all_eq_runtime_all=true` 且顺序相等 | 一致 | PASS |
| 3 | star import | `star.star_names==sorted(22)`, `star_equals_all=true`, `star_identity_bad=[]` | 一致（head star 前冷、star 后全 4，固有语义） | PASS |
| 4 | 逐名 from-import | `from_each.from_identity` 22 名全 true | 一致 | PASS |
| 5 | 包 vs 子模块属性访问 | `identity_check` 含 `getattr(package, child) is import_module(child)`；`identity_bad=[]` 全 case | 一致 | PASS |
| 6 | 对象同一性（`is`） | 所有 case `identity_bad=[]`；from/star identity 全 true；`repeat_identity=true` | 一致 | PASS |
| 7 | dir() | `dir_loads=false` 两树；head `dir_cold` 41 名 vs r101 36 名（head 多 5 内部名 `_EXPORTS,_SUBMODULES,__dir__,__getattr__,import_module`）；22 导出 + 4 子模块名两树均在；`dir_warm==dir_cold` | 导出面一致；内部名分歧 D3（P3） | PASS（含 D3） |
| 8 | hasattr() | `hasattr_missing=false` 且无加载（两树）；22 名 `has=true`；head 首个真实名触发 research 链按需加载，其后零加载 | 行为一致（head 按需） | PASS |
| 9 | 缺失属性异常 | `unknown_attr` 消息两树逐字相同；`bounded` 8 探针全 AttributeError 同消息 | 一致 | PASS |
| 10 | 直接子模块导入 | `agg_first/vin_first/pub_first/res_first`：head 仅加载所求子模块（+其自身静态依赖）；`identity_bad=[]`, `initializing=[]` | 一致（head 更省） | PASS |
| 11 | 冷顺序（≥6） | 12 cold cases × 2 trees = 24 次（pkg/agg/vin/pub/res/views_pairing/lazy/star/from_each/repeat/threads/bounded） | 覆盖 ≥6 | PASS |
| 12 | 重复导入/缓存/reload | `repeat_cache.same_module/repeat_identity/memoized_after_access=true`；reload 后 head 仅留已访问记忆化名（1）vs r101 重绑全 22；`after_reload_all` 22 一致，`after_reload_identity_bad=[]` | 常规一致；reload 记忆化分歧 D3（P3） | PASS（含 D3） |
| 13 | monkeypatch（包 & owner，before/after/first；views；del） | `mp_pkg_before`/`mp_pkg_after` SAME；`mp_owner_after` SAME；`mp_views` SAME；`mp_owner_before` 分歧 D2；`mp_owner_first` 分歧；`mp_del` 分歧 D1 | 常规补丁一致；exotic 分歧 D1/D2（P3） | PASS（含 D1/D2） |
| 14 | `inspect.signature` 全部 callable | `signatures` 22 条记录（signature/params kind+default/dataclass fields+frozen） | `equal_to_r101=true` | PASS |
| 15 | stub vs runtime 一致性 | `stub`：declared set==runtime `__all__` set；`stub_all` 顺序==runtime；asnames 全同；`owner_mismatches=[]`（level=1 相对、owner 正确、runtime identity 成立）；`phantom=[]`, `missing=[]`；`stub_node_types` 仅 ImportFrom/Assign（无新依赖） | head 有 stub 且一致；r101 无 stub | PASS |
| 16 | 序列化/pickle 往返 + 跨树 | `serialize`：6 dataclass 往返 equal、`pickle_bytes_sha` 两树相同；4 类按引用 pickle `loads_is_same=true` 且 sha 相同；跨树 `pickle_load` 双向 10 个 pkl 全部以正确 type/module 加载 | 一致（VintageConflictError 实例 pickle 两树均 TypeError，既存非回归） | PASS（含既存注记） |

### 4.1 monkeypatch 细节（item 13）

- `mp_pkg_before`（首次访问前 patch 包属性）: 两树 `from_import_is_sentinel=true`, `pkg_attr_is_sentinel=true` — SAME。
- `mp_pkg_after`（首次访问后 patch 包属性）: 两树 `from_import_is_sentinel=true`, `owner_untouched=true` — SAME。
- `mp_owner_after`（首次访问后 patch owner）: 两树 `pkg_attr_is_real=true`, `pkg_attr_is_sentinel=false`（head 已记忆化，r101 eager 快照）— SAME。
- `mp_owner_before`（首次访问前 patch owner）: **D2** — head `pkg_attr_is_sentinel=true`（惰性 read-through 取到 owner 补丁），r101 `pkg_attr_is_real=true`（eager 快照保留原值）。
- `mp_owner_first`（owner 先导入+patch，再首次导入包）: head `pkg_attr_is_sentinel=true`；r101 `pkg_attr_is_real=false` 且 `pkg_attr_is_sentinel=false`（r101 重新创建类）。两树均非 original，但语义不同。
- `mp_views`: 两树 SAME — `views_build_unaffected_by_pkg_patch=true`, `views_build_unaffected_by_owner_patch_pre_reload=true`, `views_reload_picks_owner_patch=true`。
- `mp_del`（del 后再访问）: **D1** — head `resurrected`（identity 保持），r101 `AttributeError`。

### 4.2 序列化细节（item 16）

6 dataclass（AnnualMean/PairResearch/PairSample/PairedPoint/RegressionFit/ResearchRequest）`pickle_roundtrip_equal=true` 且 `pickle_bytes_sha` 两树逐字相同；4 类（ResearchRequest/PairResearch/AnnualMean/VintageConflictError）按引用 pickle `loads_is_same=true`、sha 相同。`VintageConflictError` **实例** pickle 在两树均抛 `TypeError: __init__() missing 1 required positional argument: 'detail'` — 既存行为，两树一致，**非回归**。跨树 `pickle_load` 双向均成功（10 pkl，type/module 正确）。

## 5. `__init__.pyi` stub 审计 + Wheel 离线构建与隔离证明（NEWLY-EXECUTED）

### 5.1 stub 审计

`compat_child.py` 的 `stub` case（AST 解析 `.pyi`）：`stub_present=true`（仅 head；r101 无 stub）；declared 名集合 == runtime `__all__` 集合；`stub_all` 顺序 == runtime `__all__`；所有 asname 与名相同；`owner_mismatches=[]`（每条 ImportFrom level=1 相对、module 为真实 owner、且 `getattr(package,n) is getattr(true_owner,n)`）；`phantom=[]`, `missing=[]`；`stub_node_types` 仅 `{Assign, Constant, ImportFrom, List, Load, Module, Name, Store, alias}` — stub 不引入任何新依赖。

### 5.2 wheel 离线构建

- 构建环境 `buildenv/`（scratch 下 fresh venv），setuptools 取自 R10.2 本地 wheel，`--no-build-isolation`，**无 PyPI/网络**。
- 产物: `wheelhouse/macropulse-0.1.6-py3-none-any.whl`
  - sha256 `7684ecc85ed81ec61e40ded02d6cf99fd6ffdcd1137d70d7cbc65a885a1fcfb9`
  - 118 entries
  - `analysis_entries` 含 `__init__.py`, `__init__.pyi`, `aggregation.py`, `publication.py`, `research.py`, `vintage.py`
  - `pyi_entries=["macropulse/analysis/__init__.pyi"]`，`stub_in_wheel=true`，`stub_bytes_match_source=true`，`init_bytes_match_source=true`
  - dist-info `macropulse-0.1.6`，METADATA `Version: 0.1.6`
  - **`py_typed_entries=[]`** → 无 `py.typed` 标记（P3 打包可发现性缺口，见 F5；非回归，r101 本无 stub）

### 5.3 隔离安装证明（`wheel_identity.py` → `results/wheel_identity.json`）

- 安装入 `wheelenv/`（scratch 下 fresh venv，依赖 rsync 排除 editable/.pth）。
- `macropulse_file` / `analysis_file` 均位于 **wheelenv site-packages**。
- `dist_version=0.1.6`，`n_macropulse_dists=1`（唯一 dist）。
- `orig_or_wt_on_sys_path=[]`（原仓库 src 与 worktree src 均不在 sys.path）。
- `pth_files_in_wheelenv=[]`，`editable_module_present=false`（无 .pth/editable 拐杖）。
- `stub_installed=true`，`stub_bytes_equal_source=true`。
- `cold_children=[]`，`all_len=22`（wheel 内包导入同样零子模块、22 导出）。

### 5.4 wheel vs head 行为等价（`compare_wheel_head.py` → `results/wheel_vs_head.json`）

`diffs=[]`，`pickle_errors={}` — 23 个探针逐字节相等；wheel 成功加载 head 产出的 10 个 pickle。

**Wheel 裁定: PASS。** 离线构建、含 `.pyi`（字节一致）、安装解析到隔离 site-packages、版本 0.1.6、非 worktree/原仓库、无 PYTHONPATH/.pth 拐杖、冷导入与 22 导出保持、行为与 head 等价。唯一观察: 缺 `py.typed`（F5，P3）。

## 6. 破坏性反向验证 sabotage（隔离临时目录 ONLY）（NEWLY-EXECUTED）

脚本: `sabotage_setup.py`（13 变体 + V0 对照，基于 `sabotage/base_min` 最小副本）、`sabotage_run.py`（对每变体跑 `tests/test_analysis_imports.py` + `test_import_boundaries.py` 聚焦子集）、`sabotage_micro.py`（针对疑点的微复现）。结果: `results/sabotage_matrix.json`, `results/sabotage_micro.json`, `results/sab_V*.log`。所有变体仅在 scratch 隔离副本上构造，正式 worktree 未触碰。

### 6.1 矩阵（V0 对照 17/17 pass）

| 变体 | 破坏内容 | exit | passed/failed | 捕获? | 分类 / 严重度 |
|---|---|---|---|---|---|
| V0_control | 无（对照） | 0 | 17/0 | 基线 | — |
| V1_eager_r101 | 恢复 R10.1 eager init | 1 | 12/5 | **CAUGHT** | 冷测试 + 静态测试 |
| V2_eager_research | eager 导入 research | 1 | 12/5 | **CAUGHT** | 冷测试 + 静态测试 |
| V3_relative_import | 相对子模块导入 | 1 | 15/2 | **CAUGHT** | 冷[] + 静态（`assert not node.level`，test:69） |
| V4_drop_export | 删除一个导出 | 1 | 11/6 | **CAUGHT** | 冷 + stub 测试 |
| V5_stub_wrong_owner | stub 误标 AnnualMean owner=research | 0 | 17/0 | **MISSED** | 测试加固缺口 F1（P3） |
| V6_importlib_string_eager | 模块级 `import_module(".research")` | 1 | 13/4 | **CAUGHT**（冷）；静态 PASS | 静态测试盲点 F3（P3），整体仍捕获 |
| V7_dir_no_union | `__dir__` 不并 `_EXPORTS` | 1 | 12/5 | **CAUGHT** | 冷测试 |
| V8_getattr_swallow | `__getattr__` 吞错返回 None | 1 | 12/5 | **CAUGHT** | 冷测试 |
| V9_getattr_broken | `__getattr__` 抛错/不解析 | 1 | 10/7 | **CAUGHT** | 冷 + stub + import_boundaries |
| V10_no_memoization | 去掉 `globals()[name]=value` | 0 | 17/0 | **MISSED** | 信息性 F4（P4）；记忆化非正确性契约 |
| V11_drop_publication | `_SUBMODULES` 去掉 publication | 0 | 17/0 | **MISSED** | 测试加固缺口 F2（P3） |
| V12_dir_loads | `__dir__` eager 加载子模块 | 1 | 13/4 | **CAUGHT** | 冷测试快照差断言（test:34） |

**计数: 9 caught（V1,V2,V3,V4,V6,V7,V8,V9,V12）/ 3 missed（V5,V10,V11）+ V0 对照 17/17。**

### 6.2 三个疑点的裁定

- **疑点 (a)** — `assert loaded == {m for m in sys.modules if m.startswith(prefix + ".")}`（`tests/test_analysis_imports.py:34`）是否恒真（tautological）？
  **驳斥（REFUTED）。** `loaded` 在 `:27` 于 dir()/hasattr() **之前**捕获；`:34` 将其与 dir()/hasattr() **之后**的活快照比较。V12（dir 触发加载）使活快照增大 → 断言失败。微复现 `micro_a_V12_child_fail_line=19`（微脚本自身的快照差行，对应正式测试 `:34`）确认失败点即快照差断言，非恒真。

- **疑点 (b)** — `set(__all__) <= set(dir())`（`:32`）是否由构造满足（vacuous）？
  **部分成立（PARTIAL）。** `__dir__`（`__init__.py:65`）并 `_EXPORTS.keys()`（==`__all__`），故该断言对 `__getattr__` 正确性确为构造性恒真。微复现 `micro_b_V9: LINE32_STYLE_PASSES` 证实 V9 下此行仍 pass。**但套件整体并非盲区**：V9 经 star import 触发 `AttributeError: ... no attribute 'ALGORITHM_VERSION'`（`STAR_FAILS`）而被冷测试捕获。即 dir 断言单独弱，套件级覆盖存在。

- **疑点 (c)** — AST 静态测试是否漏掉模块级 `importlib.import_module("...research")`？
  **确认（CONFIRMED）。** `test_analysis_initializer_has_no_static_child_imports`（`:63-74`）仅遍历 `ast.ImportFrom`/`ast.Import`；`import_module(...)` 为 `ast.Call`，不可见。V6 静态测试 PASS，但冷行为测试捕获（4 fail）。静态测试存在盲点 F3（P3），整体套件仍捕获。

### 6.3 missed 变体的微复现定性

- **V5（F1）**: `sabotage_micro.py` 证实两变体输出逐字相同 — `AnnualMean_defined_in=macropulse.analysis.aggregation`、`research_has_AnnualMean=true`、`identity_research_vs_aggregation=true`、`stub_claim_research_identity_holds=true`。产品测试 `test_analysis_exports_match_type_stub`（`:58-60`）按 **stub 声明的 owner** 导入并验 identity；因 `research.py:75` 从 aggregation 重导入 AnnualMean，`research.AnnualMean is aggregation.AnnualMean is package.AnnualMean`，故即便 stub 误标 owner=research，identity 仍成立 → 漏检。真实 owner 经 `__module__` 判定为 aggregation。**B 的独立 stub 审计更严**（`compat_child.py` 同时校验 stub 声明 module == 真实 owner），故 B 审计 `owner_mismatches=[]` 是对真实候选的更强保证。分类: 测试加固缺口，P3，非产品缺陷（真实候选 stub owner 正确）。
- **V11（F2）**: 微复现 `V0: PUB_OK macropulse.analysis.publication` vs `V11: PUB_ATTRERROR module 'macropulse.analysis' has no attribute 'publication'`（隔离条件下）。但套件中 aggregation 先被导入，其自身静态导入 publication，import 机制自动把 `macropulse.analysis.publication` 绑定为父包属性 → 冷/dir 检查时 `p.publication` 已是真实模块属性，`__getattr__` 不被调用 → 套件 pass。分类: 测试加固缺口，P3（publication 子模块声明未被套件钉住，被传递绑定掩盖）。
- **V10（F4）**: 去记忆化后套件 17/17 pass。记忆化是性能优化，非正确性契约（重复访问仍返回同一面对象，因子模块级单例）。无测试钉住记忆化。分类: 信息性，P4，非缺陷。

## 7. 数值/产品回归（自行推导）（NEWLY-EXECUTED / REPRODUCED）

### 7.1 三环境逐字节 parity

驱动 `probe_numeric.py`，包装器 `run_numeric.py`（argv `<script> <root> <out> <mode> [devsp]`；offline 模式装 socket 出口护栏仅允许 loopback；`runpy.run_path`）。三脚本 × 三环境 {head, r101, wheel}，结果 blob 逐字节比较 → `results/numeric_parity.json`：

| 脚本 | 检查数 | head | r101 | wheel | blob bytes | blob_equal |
|---|---|---|---|---|---|---|
| `b2_numeric.py`（R10.2 B1 数值电池，已审计） | 125/125 | PASS | PASS | PASS | 3035 | **true** |
| `views_numeric.py`（B 自有 oracle） | 88/88 | PASS | PASS | PASS | 3189 | **true** |
| `db_crosscheck.py`（SELECT-only clone） | 27/27 | PASS | PASS | PASS | 4624 | **true** |

三环境结果 blob 逐字节相等 → 候选数值/产品行为与 R10.1 基线及 wheel 完全一致。

### 7.2 自有 oracle（`views_numeric.py`，88 检查）

不依赖产品内部函数自证，独立重算：
- 重导出 identity（vp/vr/ac/facade）。
- USA+BRA 月度 fixture（7 个手算 PairedPoint，BRA-first 排序，1 个 y_missing 排除）。
- 组合 fit vs **精确 Fraction OLS**（对二进制浮点做精确有理运算，repr 级与产品一致）。
- `pair_export_csv` **字节 oracle**（自有 `csv.writer` + 硬编码 21 列头 + repr 单元格 + csv 默认 `\r\n`/QUOTE_MINIMAL）。
- `regression_export_csv` 字节 oracle（15 列，"full" 行 + 每 window 一行）。
- manifest 重建（`PairedPoint(**row)`/`PairExclusion(**e)`/`RegressionFit(**fit)`/`WindowFit(**w)` 重建 → CSV 字节相同）。
- 独立 sample_id / run_id 重算；namespace/code_sha/csv-hash 绑定检查。
- annual bridge + windows（空子集 + latest-resolved）；annual_comparison 手算均值（USA 2024=6.5 / 2023=1.0；BRA 2024=13.0；BRA 2023 不完整 11 个月缺 (12,)；零观测年不列出）+ 精确消息串。
- FeatureRegistry smoke（register 拒绝重复 id/空 id/不支持 capability；ids() 注册序；ordered() 声明序；get→KeyError）。
- 关键定参: `x_unit/y_unit="percent_per_annum"`（**catalog 事实**）；`pair.units_catalog_vs_row` 钉住 sample 级 catalog 单位 vs point/CSV 行单位 "percent"；`pair.exclusion_x_period_not_applicable` 钉住 y_missing 时 `x_period is None`（契约 "None when not applicable"，Y 腿先失败 → X seek 不适用）。

### 7.3 DB 交叉核验（`db_crosscheck.py`，27 检查，SELECT-only clone）

clone `mp_refactor_20261217_r102b`，`application_name=r104b_agentB`，不打印 URL。指纹: `normobs=16065 gen=49809 md5=4e1bbcfd2207cd05b682cbd60c06cd41 head=c3d4e5f6a7b8 raw=26577`。

**phillips（internal indicator_id，非 FRED 码）:**
- all-vintage: unemp 660 / cpi 941；latest: unemp 660 / cpi 660。
- **自有 latest 推导**（Python 按 (indicator_id,country_iso3,period,source_id) 取 max vintage）== SQL `LATEST_SQL` 多重集（1320 行）。
- preset 参数一致；**349 points / 311 exclusions** `{y_missing:49, x_missing:262}`；countries `[BRA,CHN,DEU,GBR,IND,JPN,KOR,MEX,USA,ZAF]`。
- fit `status=ok n=349`，**slope −0.26787067466874503 / intercept 21.850063067875148**（精确 pin）。
- **自有 pairing 推导**（逐国 union 网格、y_missing/x_missing 计数）== 产品；**自有 Fraction OLS** repr 级 == 产品。
- **sample_id** `2abb883df0afdd28ae2ba6402f7ce0a58ca71a47040f377f204981ad327efc74`（精确 pin）。
- **pairs_csv_sha256** `7da233a525cb5ea2c32f17a29c46aeab93cf230ebe68bf8bdedffbb533ead928`（精确 pin）。
- **regression_csv_sha256** `b8dacd6a355374b9823df42f73515829a5acd6f2704df064dca319dc392a53a9`（精确 pin）。

**gdpc1 timeline（FRED 码 GDPC1 → internal `gdp_real_level_usa`）:**
- shape: rows 638 / deduped 638 / confirmed 638 / periods 319 / multi 15。
- **自有事件推导**: 638 行事件 + 15 revision 事件 = **653** == 产品 kinds `{confirmed_release:638, revision:15}`。
- **GDPC1 vacuous trap**: 以 FRED 码 `GDPC1` 作 internal indicator_id 查询 → 0 行 / 0 事件 / 命名排除 `USA/gdp_real_level_usa: filtered out by the economy/indicator filter request.`（避免空过陷阱）。

**q1 2024 revision story（原始 Decimal 自行推导）:**
- first **22768.866 @2024-04-25** → rev **22749.846 @2024-05-30**，**delta −19.020**，chain 347.109，n_vintages 31。
- `three_timepoints` 产品: before=2024-04-24, first=2024-04-25/22768.866, rev=2024-05-30/22749.846, delta −19.02, `verified=True`。
- `build_revision_chains`: n_vintages 31, delta 347.109 — 与自有推导一致。

### 7.4 run_id crossover（无服务复现）（REPRODUCED）

**跨环境比较纪律: 以 sample_id + csv_sha256 比较，绝不用 research_run_id**（run_id 绑定 snapshot namespace `dbname.OID` + code_sha）。

- 以 clone sample + **env1 pin** `mp_refactor_20261217_r102env1.1613075:49809` + **CAND_R101 code_sha**（`b2420af…`）→ run_id `b67a8c386056b35bdd61f23d67b4298a0c69c6b84b0058fca08b6ddc069c0c7e`（与 R10.2 记录**精确相等**）。
- 以 clone sample + **env2 pin** `mp_refactor_20261217_r102env2.1691648:49809` + CAND_R101 → run_id `b68e556fda2dd1006f0144c3d3ab46261977c0f6269ff860ffeeb402046bed87`（**精确相等**）。
- 自有 spec hash 复算一致；namespace 区分检查通过。
- clone-namespace run_id（pin namespace `mp_refactor_20261217_r102b`）: `3b269eaf774c50256d7b5fc9e95c3287cfdef316810ecae2a1b41f12a4154ebc`。
- **R10.4 自身 code_sha**（`abf0234…`）下 run_id `b6761387f349e213b998090f00ae2e8fa94e997f79928286be1d9aea6bad87cf`（与 R10.1 不同，**仅因 code_sha 变化**），而 **sample_id 与两个 CSV sha 完全不变** → 产品数值行为未变。
- 结论: run_id 推导正确，R10.2 记录的 run_id 可在**无服务**条件下由 clone 复现；code_sha 绑定检查通过。`b2_runid.py`（需停服务）未运行 — crossover 已由 clone 路径完成。

## 8. 聚焦 pytest（真实 worktree）（NEWLY-EXECUTED）

`run_focused.py` + `identity_guard.py`（scratch 插件，`PYTHONPATH=scratch`，`-p identity_guard -p no:cacheprovider`，剥离 DB guard 变量，`PYTHONDONTWRITEBYTECODE=1`）。日志 `results/focused_pytest.log`。

- **299 passed**, exit 0（3.21s）。
- 分布: `test_analysis_imports` 7、`test_import_boundaries` 9、`test_regression` 64、`test_regression_views` 29、`test_r05_research_parity` 190。
- `identity_guard` 打印 `macropulse.__file__` / `analysis.__file__` 均以 `/Users/henryliu/Developer/macro-pulse-refactor-20261217/src` 开头 → 证明 worktree src 压过 editable .pth（pytest ini `pythonpath=["src"]` 前置）。
- `test_regression_lab.py` 排除（含 1 个 DB/network match）。DB guard 变量剥离 → 任何意外 DB 测试只会 skip，绝不触库。

## 9. R10.2 证据复用影响分析（逐结果）

依据 `evidence/R10.2/reproduction.md`、`remaining-gates.md`、`checks.md`（已全读）。R10.2 Main 裁定 HOLD，唯一阻断为 SCC caliber (ii) parent-inclusive 7→8；R10.3 实现推荐选项 (b) PEP 562 惰性门面。**复用绝不以"仅改 4 文件"为由**；逐结果给出条件与实际核验：

| R10.2 结果 | 复用条件 | 实际核验 | 标签 |
|---|---|---|---|
| G18 冷导入/wheel（113/113） | `__init__` 重写**直接失效**该机制证据 | B 重跑 cold 24/24 + wheel 隔离 + 23 探针字节相等 → **取代** | NEWLY-EXECUTED（supersedes） |
| G19 phillips + run_id crossover（60×2 + 17） | 数值核心须在新 HEAD 复现 | B 由 clone 复现 349/311/slope/intercept/sample_id/CSV shas + crossover 精确 | REPRODUCED |
| extra-B SQL 核心（55/55） | latest 选择器 + pairing 核心 | B 自有 latest 推导 == SQL 多重集；自有 pairing/Fraction OLS == 产品 | REPRODUCED（核心子集） |
| extra-B 其余（proxy/overview/replay cutoffs） | `views/*` 在 4 文件 diff 中**字节不变** + clone 指纹一致 | 静态 diff 确认 views 未改；clone 指纹 md5/gen/normobs 一致 | REUSED-VERIFIED |
| 全量 pytest（3371） | 导入机制变更 → 不可原样复用 | B 未执行（Main 持有）；聚焦 299 passed 为 B 侧证据 | NOT-EXECUTED（B） |
| ruff（18/54） | 新增 `__init__`/stub/测试须重 lint | B 未执行（Main 持有） | NOT-EXECUTED（B） |
| CLI ok/database | 导入路径变更可能影响 CLI 启动 | B 未执行（Main 持有） | NOT-EXECUTED（B） |
| browser 25/25（239 步）/ mobile 55 | 前端经 views 链；views 字节不变 | B 未执行 live（Main 持有）；views 静态不变 + 数值 parity 支持机制层无回归 | NOT-EXECUTED（B，live） |
| G16/G20/G21（机制演练） | 机制代码未改（静态 diff）+ 数据指纹一致 | 静态 diff 确认相关模块未改；clone 指纹一致；live 演练未重跑 | REUSED-VERIFIED（静态+指纹） |
| mobile sentinel `scripts/smoke_browser.js` | 脚本字节不变 | 静态确认未改；live 未重跑 | REUSED-VERIFIED（静态） |
| extra-A timing（3 trials） | 惰性导入改变首次访问时延特征 | 机制变更 → 旧 timing 不可原样复用；B 未重测 | NOT-EXECUTED（B） |
| SCC gate（caliber (ii) 7→8） | 导入图事实 | B 提供事实: `__init__` 零静态子模块导入（AST+sabotage）、零冷子模块、`research.py:75/80` 仍绝对导入 aggregation/vintage、`annual_comparison.py:50` 仍经门面取 aggregation | 事实提供；**裁定属 Agent A/Main**，B 不做 SCC 结论 |

## 10. 新发现（IDs / 严重度 / path:line / 复现）

| ID | 严重度 | 类型 | 位置 | 描述 | 复现 |
|---|---|---|---|---|---|
| F1 | P3 | 测试加固缺口 | `tests/test_analysis_imports.py:58-60` | stub owner 校验按 stub 声明 owner 验 identity；当误标 owner 也重导出该名（AnnualMean: aggregation→research）时漏检 | sabotage V5 + `sabotage_micro.py`（两变体输出逐字相同） |
| F2 | P3 | 测试加固缺口 | `tests/test_analysis_imports.py:32,38-39` | `_SUBMODULES` 去掉 publication 未被套件钉住；aggregation 传递导入 publication 并自动绑定父属性，掩盖缺失 | sabotage V11 + micro（V0 PUB_OK vs V11 PUB_ATTRERROR） |
| F3 | P3 | 测试加固缺口 | `tests/test_analysis_imports.py:63-74` | 静态 AST 测试仅查 Import/ImportFrom，漏模块级 `importlib.import_module("...")` 字符串 eager | sabotage V6（静态 PASS，冷 4 fail） |
| F4 | P4 | 信息性 | `src/macropulse/analysis/__init__.py:60` | 记忆化无测试钉住；去记忆化套件仍 17/17（非正确性契约） | sabotage V10 |
| F5 | P3 | 打包可发现性 | wheel / `pyproject.toml`（打包配置） | wheel 含 `.pyi` 但无 `py.typed` 标记 → PEP 561 类型可发现性缺口（非回归，r101 本无 stub） | `wheel_inspect.py`: `py_typed_entries=[]` |
| D1 | P3 | 行为分歧 | `src/macropulse/analysis/__init__.py:53-61` | del 后再 getattr：head `resurrected`（identity 保持）vs r101 `AttributeError` | `compat_child.py` mp_del / `cold_child.py` repeat_cache |
| D2 | P3 | 行为分歧 | `src/macropulse/analysis/__init__.py:58-59` | 首次访问前 patch owner：head read-through 取到 sentinel vs r101 eager 快照保留原值 | `compat_child.py` mp_owner_before / mp_owner_first |
| D3 | P3 | 内省/reload 分歧 | `src/macropulse/analysis/__init__.py:60,65` | dir() head 多 5 内部名；reload head 仅留已访问记忆化名（1）vs r101 重绑全 22 | `cold_child.py` pkg_first / repeat_cache |
| PRE | 既存（非回归） | 序列化 | `vintage.py` `VintageConflictError.__init__` | 实例 pickle 两树均 `TypeError: missing 'detail'`；类按引用 pickle 正常 | `compat_child.py` serialize（两树一致） |

**定性纪律**: F1/F2/F3 为**测试加固缺口**（产品候选本身正确：stub owner 正确、publication 声明存在、无字符串 eager），不夸大为产品缺陷。F4 信息性。F5 打包观察。D1/D2/D3 为 exotic 场景 P3 行为分歧，常规公共用法不受影响。PRE 既存非回归。

## 11. 兼容性裁定（explicit）

**PASS — 兼容。**

- 16 项公共 API 兼容检查全部 PASS（item 7/12/13 含已记录 P3 分歧 D1/D2/D3，仅限 exotic introspection/monkeypatch/reload/del）。
- 冷/惰性 24/24 PASS；wheel 隔离 PASS（含 `.pyi`，0.1.6，site-packages 解析，无拐杖）；数值/产品三环境逐字节 parity，全部 pin 复现，crossover 无服务复现。
- sabotage 9 caught / 3 missed（V5/V11 测试加固 P3、V10 信息性 P4），V0 对照 17/17；疑点 (a) 驳斥、(b) 部分、(c) 确认。
- 聚焦 pytest 299 passed（identity guard 证明 worktree 解析）。
- 无产品缺陷阻断验收；新发现均为测试加固/打包/ exotic 行为分歧，已逐一记录严重度与复现路径。
- SCC 裁定不在 B 职权内；B 仅提供导入图事实（§2/§9），供 Agent A/Main 裁定。

## 12. 脚本与资源清单（绝对路径，sanitized）

scratch 根: `/Users/henryliu/.macropulse/refactor/refactor-20261217/R10.4/agentB/`

- 冷/惰性: `cold_child.py`, `probe_cold.py`, `analyze_cold.py` → `results/cold.json`, `results/cold_summary.json`
- 兼容: `compat_child.py`, `probe_compat.py`, `analyze_compat.py` → `results/compat.json`, `results/pkl_head/`, `results/pkl_r101/`, `results/pkl_wheel/`
- wheel: `wheel_inspect.py`, `wheel_identity.py`, `probe_wheel.py`, `compare_wheel_head.py` → `results/wheel_inspect.json`, `results/wheel_identity.json`, `results/wheel_probes.json`, `results/wheel_vs_head.json`；`buildenv/`, `wheelenv/`, `wheelhouse/macropulse-0.1.6-py3-none-any.whl`
- sabotage: `sabotage_setup.py`, `sabotage_run.py`, `sabotage_micro.py` → `results/sabotage_matrix.json`, `results/sabotage_micro.json`, `results/sab_V*.log`；`sabotage/{base_min,V0…V12}`
- 数值: `run_numeric.py`, `views_numeric.py`, `db_crosscheck.py`, `probe_numeric.py`, `b2_numeric.py`（自 R10.2/B 复制并审计）, `debug_params.py`（诊断）, `clone_check.py` → `results/numeric_parity.json`, `results/num_*.json`, `results/num_*.log`；`b2_runid.py`（未运行，需停服务）
- 聚焦 pytest: `run_focused.py`, `identity_guard.py` → `results/focused_pytest.log`
- 源码树: `headsrc/`（abf0234 archive）, `r101src/`（b2420af archive）
- 报告提取助手: `extract_summaries.py`, `extract_rest.py`, `extract_cold_all.py`, `extract_pkgfirst.py`
- 台账: `ledger.md`

DB 资源: 只读 clone `mp_refactor_20261217_r102b`（SELECT-only，`application_name=r104b_agentB`）；未触碰任何服务/共享库；用户 API :8000（pid 10402）未发信号。无 URL/DSN/凭据值出现在本报告或脚本输出中。

## 13. 标签汇总

- NEWLY-EXECUTED: §2 差异复核、§3 冷/惰性、§4 16 项兼容、§5 stub+wheel、§6 sabotage、§7.1-7.3 数值 parity、§8 聚焦 pytest。
- REPRODUCED: §7.4 run_id crossover（由 clone 无服务复现 R10.2 记录值）、G19/extra-B 核心。
- REUSED-VERIFIED: §9 extra-B 其余 SQL、G16/G20/G21 机制（静态+指纹）、mobile sentinel（静态）。
- PARTIAL: 疑点 (b)（dir 断言构造性恒真，但套件级 star 覆盖存在）。
- NOT-EXECUTED（B）: 全量 pytest、ruff、CLI、browser/mobile live、extra-A timing（Main 持有；导入机制变更使 R10.2 旧结果不可原样复用）。