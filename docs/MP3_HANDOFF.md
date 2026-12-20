# MacroPulse 3.0 · 本机候选复验页

本轮交付为本机工程候选。分支 `codex/macropulse-v3`。用 `git log -1 --format=%H --fixed-strings --grep='[MP3 P6]'` 取得本页所属交付的提交号，和 `git ls-remote --heads origin refs/heads/codex/macropulse-v3` 对照。逐卡回执由 `python3 prompts/MacroPulse_3.0/step.py` 核验。本机核实的完整 SHA 和重开记录保存在未入库的 `logs/mp3/progress`。旧工作树、本机记录与每日原刊分开保留。

[专题](http://127.0.0.1:5226/?story=jobs&country=CHN&year=2023) → 换年核值 → [多因素研究](http://127.0.0.1:5226/?page=research&guide=1&factors=1&country=USA&start=1992&end=2025) → 只关注或另存判断 → 工作台按原期复查。另有[政策方法演示](http://127.0.0.1:5226/?page=research&guide=1&policy=clean)。本机重开用 `./logs/mp3/C/start.command`。其他检出目录使用 [5190 启动说明](../web/README.md) 和自己的获准数据。固定预览只读历史资料，经典页另需 8001。判词按浏览器与端口隔离。

## 验收证据

- Python 3.13，本机已有 PostgreSQL 16 Alpine 镜像。项目环境执行 `python scripts/check.py --full`。Ruff 通过。3,408 项首轮通过，1 项旧检查要求 Google Fonts 导入。本机版保留精确 H1 字体栈并禁止远程导入及 URL。已复验 U16 展示和主题共 69 项，含该失败项。无未决必测失败。测试依赖有 Starlette TestClient 弃用警告。P0 后未改数据库迁移、运行依赖或锁文件。测试只用临时库。
- Node 24，在 web 运行 `npm test` 和 `npm run build`。105 项通过，类型与构建通过，Vite 提示主包超过 500 kB。静态文件逐份 gzip 9 级合计从 383,477 到 419,176 字节，增幅 9.3%，预算 35%。
- 在根目录用 `python -m web.tests.acceptance --groups core study journal design mp3` 和 `python -m web.tests.acceptance --port 5225 --groups classic`。5225 是本轮临时验收进程，复验可换成同版隔离综合服务。旧接口需显式设置 `MACROPULSE_ALLOW_LEGACY_API=1`。Chrome 159 共 22 个脚本，396 个指标窗口、18 处缺测、来源与导出、私有恢复、旧入口、断网缓存、周稿更正和拒绝场景均通过。草稿不解除待确认状态，周稿损坏或存在并发更新时拒绝覆盖。
- P0 与候选的 16,065 条观测、经济体和指标逐项相同，上游未锁版。复用同一构建，预热服务后在 web 三次运行 `node tests/check_journey.cjs 5225`，各次为全新浏览器上下文。下表为毫秒，P0 单次，候选三次中位数，均未触发基线 1.5 倍且增加 200 毫秒的退化线。

|条件|概览首图|研究结果|保存|重开|新首页读数|
|---|---:|---:|---:|---:|---:|
|桌面 1440×900 基线 → 候选|374 → 256|190 → 146|73 → 66|114 → 89|126|
|手机仿真 390×844 基线 → 候选|215 → 164|165 → 161|71 → 51|107 → 80|132|

## 边界与恢复

12 月 19、20 日两份真实旧刊各 84 个同编号同版本资料，均有 72 个可核对决策，未入选统计短名单。尚无真实更新机会，跨期修订和污染对照为隔离样例。合成双重差分主值和替代均 3 个百分点，安慰剂 0。缺政策原文及授权地区面板，真实案例和 Level 4 产品能力未达成。未测在线模型、真实受众、自用效果和实体手机。Safari 远程自动化未开放，第二浏览器未验。未采集试用数据、发布、部署或安排任务。[匿名试用脚本与空表](MP3_TRIAL.md)。

本机保留 [A](http://127.0.0.1:5223/) 和 [B](http://127.0.0.1:5224/?page=research&guide=1&factors=1&country=USA&start=1992&end=2025)，分别运行 `./logs/mp3/A/start.command`、`./logs/mp3/B/start.command` 重开。两者早于本卡的草稿和并发修复，仅用于比对。公开结果和私人备份分开。恢复时先保留本机各类原记录，版本冲突停止写回。原刊和核准稿另行更正，保留原版及原因。代码恢复按 [RUN 第 4 节](../prompts/MacroPulse_3.0/RUN.md) 用反向提交，P5 为 80a6e3a，P4 为 ea9633a，P3 为 02d7ea9，默认概览可回到 c268c47。其他结果见[逐卡记录](MP3.md)。
