# MacroPulse 4.7 · 提问与分析

[正式站](https://macropulse-production-ccc51b9c.up.railway.app/) · [当前版本与采集状态](https://macropulse-production-ccc51b9c.up.railway.app/ready) · [产品源码](../MacroPulse4_7_Inquiry/) · [逐文件 SHA-256](files-4.7.json) · [4.4 回退包说明](RELEASE-4.4.md)

此包用于从 4.4 一次升级到 4.7，整合中间版本的专题阅读、十年变化、同年跨国对照、判断续读与迁移、简洁版排版和「提问与分析」首页。手机底栏点「分析」，仍可搜索「研究室」。中英文提问、手动分析、查看原值、复算和保存均可在无模型条件下使用。

| 项目 | 发布包核验值 |
|---|---|
| 4.7 生产包编号 | `d6423600e77a79f0` |
| 上一生产版本 | `6333db48673176dd` |
| 起始批次 / 切换前活动批次 | `19639df5a6c3` / `128adae0af04` |
| 归档 | `MacroPulse-4.7-d6423600e77a79f0-cloud.zip`，258 文件，1,830,826 字节 |
| 归档 SHA-256 | `dfd69c9642ac89eb476c1ebbe39a1d7c6f108a624565984c228ba3d4facf54ec` |
| 静态资源逐文件 gzip | 573,271 字节，比 4.4 增加 56,114 字节。此项统计包含延迟加载的文件，不能当作首屏传输量。 |

发布包编号与本机 5512 的预览编号独立。生产构建要求取消 `MP_OFFLINE_SHELL`，使用原生产种子和现有卷。公网就业十年图只从已核实的同批快照读取历史，批次不一致时拒绝混用。部署前主库 122/132 条通过当日核对，10 条由原计时服务重试。以健康页显示的实际状态为准。

## 部署状态

2027-01-01 首次发布时，Railway 暂停了免费与试用计划的部署。当天北京时间 20 时 29 分复核，正式站仍在运行 4.4。后续以健康页的实际版本为准。恢复部署前再次比对当前生产版本和部署队列。

## 使用独立上传包

部署包与源代码分开保存。先核对上表摘要，再解压到空目录。选含 Dockerfile 的目录作为构建根，保留隐藏的 `.streamlit/`、`web/.cache/` 和原刊 `logs/daily/`。当前服务使用端口 8080、健康路径 `/ready`、单实例与原卷 `/var/lib/mp4`。归档不含运行中新增的修订、用量或密钥。恢复时保留同一数据卷。

## 从源码重建

准备 Python 3.13、Node 24、npm 11 和已解压的生产包。生产包提供 [锁定的原始快照及简报标识](../MacroPulse4_7_Inquiry/production.json)。共享源码和日报输入由 [inputs.json](../MacroPulse4_7_Inquiry/inputs.json) 校验。构建脚本仅从解压目录读取指定数据，使用本仓库的代码生成新版本。只在新环境首次安装或依赖锁更新时准备压缩器。

```sh
mkdir -p logs/mp4/online
cp publish/package.json publish/package-lock.json logs/mp4/online/
npm ci --prefix logs/mp4/online --ignore-scripts --no-audit --no-fund
python3 -B publish/prepare.py --source MacroPulse4_7_Inquiry --production --data /path/to/unpacked-cloud-bundle
```

构建输出首行为新的构建路径。用该路径设置下方的 `build`。构建目录中的 `bundle/` 是运行包，`work/` 是测试环境。只上传经过核对的 `bundle/`。部署命令会检查当前版本、起始批次及免费托管额度。保持现有 Railway 登录和项目配置，CLI 放在 `logs/mp4/online/cli/railway`。

```sh
build=logs/mp4/online/build-XXXXXXXX
python3 -B publish/release.py "$build" --archive
```

只有需要替换生产版本时，先记录健康页的版本和数据批次，再用 `python3 -B publish/release.py "$build" --deploy --previous "$current_release"`。如需回退，使用前一版已验证构建，`current_release` 仍取当前线上值。成功后复核版本、起始批次、最新批次、日报和 AI 状态。

## 验证范围

- 构建包含类型检查、输入校验、静态文件统计和归档逐项解压核验。发布前已检查生产参数拒绝离线脚本的路径。
- 本次增量验证覆盖就业历史、批次一致性、预取、跨国判断、无模型运行、来源面板、手机英文深色草稿、离线重试、换批、前后台切换和空闲刷新。手机为浏览器模拟。
- 上线后核对 /ready、部署版本和首页文件，按 [访客脚本](tests/visitor.cjs) 检查线上入口。保留原数据卷、计时服务与 AI 配置。避免用发布检查触发付费生成。
- 回退时使用 4.4 已验证包，明确传入当前生产编号。保留浏览器判断和导出备份，旧版本未必能展示新增的判断类型。
