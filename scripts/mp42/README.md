# MacroPulse 4.2 增量质量检查

在主库根运行。依赖 Python 3.12+、与主库 `web` 及产品锁一致的 TypeScript、Node 22.12+。Knip 单独锁在本目录，不进入应用和发布包。仅当此工具尚未安装时运行 `npm --prefix scripts/mp42 ci --ignore-scripts --no-audit --no-fund`。仅在缺少主库的 TypeScript 时根据原 `web/package-lock.json` 准备独立的主库开发环境，不覆盖正在使用的安装目录。

```sh
"$HOME/venvs/mp-dev/bin/python" -B scripts/mp42/check.py --root . --source MacroPulse4_2 --baseline scripts/mp42/baseline.json.gz --report /tmp/mp42-$(date +%Y%m%d-%H%M%S).json
```

- 只读扫描，不安装依赖，不构建、不启动服务。报告路径必须未使用，后缀 `.gz` 自动压缩。退出码 0 表示启用的自动检查无硬错误，1 表示报告列出硬错误，2 表示参数、输入或工具有问题。未给 `--build` 时不检查成品。检查器不替代产品测试。
- `--root` 指向主库。`--source` 指向含 `inputs.json`、`web/`、`src/macropulse/` 的产品目录。将其映射为 `src/`，其余主库源码映射为 `root/`。不从 Git HEAD 推断内容，也盘点未跟踪源码。旧版、测试、共享后端与 4.2 Web 分栏，排除安装目录、运行日志、私密配置、数据及生成物。
- `--baseline` 使用交接时受保护的清单。`--previous` 可额外传上次报告，分别读取 `cumulative` 和 `recent`。相同规则版本和文件摘要可复用语法树统计，依赖关系按当前完整文件图重算。缺少可核验原件时停止比较。仅对受保护原件初始化才将 `--baseline ...` 换为 `--capture`，不能用工作中源码重置历史基线。
- `--build logs/mp4/online/build-…` 可核验已经存在且匹配的完整成品，追加版本、静态资源清单和逐文件 gzip 变化。性能使用已验收的实际测量，不从字节数推算。切勿把不匹配的构建与源码混用。
- `issues` 中的 error 包括跨层引用、静态运行时环、不可达、缺失引用、非运行时依赖、生产连续条件链超过 5 和成品不一致。Knip 的符号和依赖报告、重复函数体、文件尺寸及增长、分支节点至少 25 的函数需人工追踪消费者，不能自动删除。原始位置在 `files` 和 `hotspots`。增长复核项在 `cumulative.changes[].review`，另查 `added_issues` 和 `rising`。
- 生产函数统计沿用历史 Python 和 TypeScript AST 定义。未计动态计算的模块名、运行时装配、跨语言同义实现。已有约束仍由原工作流保持。验证范围按改动选择，任何缺少的集成、计时、真机与人工证据单列。

工具自测只使用临时样本，按失效范围选取 `node --test scripts/mp42/scan.test.cjs` 或 `"$HOME/venvs/mp-dev/bin/python" -B -m unittest discover -s scripts/mp42`。开源工具见 [Knip](https://github.com/webpro-nl/knip) 与 [配置说明](https://knip.dev/reference/configuration)。
