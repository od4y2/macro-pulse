# R10.4 · 验收记录 · 2026-12-18

候选为 `abf0234d99b80f9d78e82e501faad758ba366822`。原执行方在跨环境比对后因额度中断。Codex 参与过 R10.3 实施，本次负责续接、补测和汇总。独立判断见 A 的 independent-audit.md §11 与 B 的 reproduction.md §12–13。两份原文均保留。

## 中断前的 R10.4 实测，接手后核读原始产物

- r104_full_integrated.log 记录 3378 passed，2 warnings，210.99 秒。没有重复跑全套。
- CLI 为 ok/database。Ruff check 与 format --check 均返回 1，18 项问题和 54 个待格式化文件，数量与 R10.3 持平。仅按既有基线接受。
- env1 完整浏览器一次，ONLY 未设，SENTINEL=1，NO_CAPTURE=1，退出码 0，1251.42 秒。25 个会话、239 步，含 U10 和诊断。未触发 briefing 生成。
- 同范围 134 项焦点测试三轮全过，中位数 7.381 秒，范围 7.240–8.218 秒，极差 0.978 秒。未据此推断加速。
- D2 为首次调用时浏览器模块查找路径问题，后以只读 NODE_PATH 解决。D3 为常量归属探针错误，初次失败产物保留；修正后直接比对声明模块导出对象身份，45 项全部通过。D1 见 readiness.md。

## 接手后补测

env2 从独立指纹核对结果生成别名与本地端口匹配的 pins。研究与诊断 2/2、14 步、84.22 秒，零页面、控制台及请求错误。R09 合成样本 20 passed，0.18 秒。核对 PID、别名、端口和工作目录后停止四个服务并删除两套 R10.4 隔离库，14 项清理检查通过。此前 R10.2 资源未动，私有日志与验证产物留作追溯。

## 两套浏览器实测

|环境|会话|步骤|毫秒|控制台错误|页面错误|失败请求|
|---|---|---:|---:|---:|---:|---:|
|env1|cold-1|8|19266|0|0|0|
|env1|cold-2|7|16778|0|0|0|
|env1|cold-3|7|36830|0|0|0|
|env1|warm-switch|8|24791|0|0|0|
|env1|asset-block|6|14398|27|0|1|
|env1|u03-coverage|6|27271|0|0|0|
|env1|u04-overview|13|41113|0|0|0|
|env1|u041-display-modes|17|72349|0|0|0|
|env1|u05-comparison|11|102441|0|0|0|
|env1|u06-indexed|10|70473|0|0|0|
|env1|u07-research-lab|10|66200|0|0|0|
|env1|u08-regression|9|46297|0|0|0|
|env1|u09-revision|8|56131|0|0|0|
|env1|u10-replay|9|56399|0|0|0|
|env1|u11-briefing|9|33992|0|0|0|
|env1|u12-integration|11|62784|0|0|0|
|env1|u14-gdpc1|7|68490|0|0|0|
|env1|u15-gdp-rates|10|75828|0|0|0|
|env1|u16-dashboard-ux|12|83168|0|0|0|
|env1|u163-overview-layout|10|32384|0|0|0|
|env1|u164-chart-comparison|10|40360|0|0|0|
|env1|u165-research-cases|14|35680|0|0|0|
|env1|u166-country-profiles|12|62416|0|0|0|
|env1|u167-releases-timeline|11|74509|0|0|0|
|env1|db-sentinel|4|4771|0|0|0|
|env2|u07-research-lab|10|68783|0|0|0|
|env2|db-sentinel|4|4669|0|0|0|

asset-block 为主动阻断资源的负向场景。

## 私有证据索引

仅记录检查数和原始文件 SHA-256，不复制环境配置或原始载荷。

|文件|通过数|SHA-256|
|---|---:|---|
|browser-verification.json|32|325597c04529e0c99d3968a55f2589f6f0ae598d871b1ee91a0069a98be48d8e|
|chain-trace-mp_refactor_20261217_r104env1.json|60|6d07def40ae280d6c1dc257e6bd9658f5b3416ff9c12a63bc0da0b942d111f8b|
|chain-trace-mp_refactor_20261217_r104env2.json|60|4460c541aaed6e1a4a8fccbaafc03266fed614198f8e02c962823b4704cdba00|
|compat-surface.json|35|277e987c1c7fb05c9d358adb3909d128c8893176b09fe8e6c8bcf5fe195e4a2b|
|counterexamples.json|40|160557b077d011ef3998c0e9d84c0993c5f8c40dbb1aeb40eb55c625aaab08a1|
|crossenv-compare.json|18|c84f0157d6a72b71d4a02cbb7b415f82abb129a3ee6da79ae75df795aeaacdb5|
|dir-delta.json|10|ea05e7ca4af00011ffbce443e2b47995a11940bb99e5f60e3c5af41312e5b9de|
|env2-isolation.json|15|682080589e82538879900c072eb4eaf7b2044de34b5728f224fe56332ece3544|
|export-compat.json|19|0e0001a3ebd26be4be2ae63a9fd2c4b60856434b8e1f603450b0fb799f0ce202|
|lazy-service-env.json|23|f8ad20304aae3c7ac3db951e5b0391a5b5ae595c56bb19defee471446f534fad|
|wheel-proof.json|45|d6446b6571948a6cf053f3a828b68857916a622d0a6f68902d8be1363c716523|
