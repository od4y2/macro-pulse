# R10.4 · 门禁复用矩阵

历史候选 b2420af，本轮 abf0234。旧证据按 ../R10.2/remaining-gates.md 同名章节定位。原始变更与受影响模块见 readiness.md §2、reproduction.md §9。仅包入口、类型文件、回归测试与证据改变。启动、模块发现和业务计算路径需实测。

|门禁|状态|验证依据与限制|
|---|---|---|
|G15|NEWLY-EXECUTED|两个环境独立启动，15 项隔离检查、不同 revision 与 namespace、相同 generation 49809。env1 全量，env2 只补研究及诊断两条关键路径，未声称重跑旧环境全部 10 项。|
|G16|REUSED-VERIFIED|迁移、数据库模型与恢复机制无变更。两套新实例可用，历史恢复演练未重做。|
|G17|REPRODUCED|BASE 兼容面 35 项、导出兼容 19 项；存储层演练复用 G16。|
|G18|NEWLY-EXECUTED|113 模块两种冷导入顺序均通过。安装 wheel 113 模块，22 个导出验证。无 py.typed 的限制见 B F5。|
|G19|NEWLY-EXECUTED|两套链路各 60 项、跨环境 18 项通过。各 349 个拟合点、311 个排除项，样本身份相同，环境快照分开核对。|
|G20|REUSED-VERIFIED|provider、重试与错误脱敏代码未改，沿用 58 项受控追踪；无新增真实请求。|
|G21|REUSED-VERIFIED|缓存键、快照、模型隔离与 generation 机制未改。启动与跨环境状态由 G15/G19 补验，未重放并发演练。|
|额外 A|NEWLY-EXECUTED|134 项三次，见 checks.md。|
|额外 B|REPRODUCED + REUSED-VERIFIED|B §7.4、§9 复核样本和 GDPC1，指纹相同且 SQL 未改，其余历史 SQL 计数复用。|
|安全与费用|REUSED-VERIFIED|付费边界代码未改，浏览器两套均未触发生成；历史总超时问题仍保留。|
|R09|NEWLY-EXECUTED|test_r09_point_in_time.py 20 项通过，仅覆盖合成场景。|
