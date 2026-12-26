# MacroPulse 4.4 · 生产发布记录

[正式站](https://macropulse-production-ccc51b9c.up.railway.app/) · [当前健康状态](https://macropulse-production-ccc51b9c.up.railway.app/ready) · [产品源码](../MacroPulse4_4/) · [逐文件 SHA-256](files-4.4.json)

2026-12-26 在现有 Railway 服务发布。首页、比较、研究和日报使用同一版 4.4 功能。公开版从服务器响应读取当前批次，本机预览可按固定批次提前取数。两者保留各自的浏览器存储。

| 项目 | 发布时核对值 |
|---|---|
| 生产版本 | `6333db48673176dd` |
| 前一生产版本 | `d0ad97f56106b57a` |
| 起始批次 / 上线时有效批次 | `19639df5a6c3` / `128adae0af04` |
| 归档 | `MacroPulse-4.4-6333db48673176dd-cloud.zip`，261 文件，1,769,429 字节 |
| 归档 SHA-256 | `97fa988f9f0a4da1358718c4c123566c29fc16c8a6a793b3fa55773cd4473039` |
| 静态资源逐文件 gzip | 517,157 字节 |
| 上线时日报 | 北京时间 2026-12-26 08:03，已采集完成 |

切换前后主库均有 122 / 132 条序列通过当日核对。其余 10 条沿用此前读数，由原计时服务每小时重试。当前情况见健康页的 `updates`。生产保留原数据卷、计时服务和 AI 设置，无需重建数据库或配置密钥。

## 使用独立上传包

部署包与源代码分开保存。先核对上表摘要，再解压到空目录。选含 Dockerfile 的目录作为构建根，保留隐藏的 `.streamlit/`、`web/.cache/` 和原刊 `logs/daily/`。当前服务使用端口 8080、健康路径 `/ready`、单实例与原卷 `/var/lib/mp4`。归档不含运行中新增的修订、用量或密钥。恢复时保留同一数据卷。

## 从源码重建

准备 Python 3.13、Node 24、npm 11 和已解压的生产包。生产包提供 [锁定的原始快照及简报标识](../MacroPulse4_4/production.json)。共享源码和日报输入由 [inputs.json](../MacroPulse4_4/inputs.json) 校验。构建脚本仅从解压目录读取指定数据，使用本仓库的代码生成新版本。只在新环境首次安装或依赖锁更新时准备压缩器。

```sh
mkdir -p logs/mp4/online
cp publish/package.json publish/package-lock.json logs/mp4/online/
npm ci --prefix logs/mp4/online --ignore-scripts --no-audit --no-fund
python3 -B publish/prepare.py --source MacroPulse4_4 --production --data /path/to/unpacked-cloud-bundle
```

构建输出首行为新的构建路径。用该路径设置下方的 `build`。构建目录中的 `bundle/` 是运行包，`work/` 是测试环境。只上传经过核对的 `bundle/`。部署命令会检查当前版本、起始批次及免费托管额度。保持现有 Railway 登录和项目配置，CLI 放在 `logs/mp4/online/cli/railway`。

```sh
build=logs/mp4/online/build-XXXXXXXX
python3 -B publish/release.py "$build" --archive
```

只有需要替换生产版本时，先记录健康页的版本和数据批次，再用 `python3 -B publish/release.py "$build" --deploy --previous "$current_release"`。如需回退，使用前一版已验证构建，`current_release` 仍取当前线上值。成功后复核版本、起始批次、最新批次、日报和 AI 状态。

## 验证范围

- TypeScript 和 Vite 生产构建通过。10 个经济体各 8 个专题，共 160 篇中英解读，已核对原值和对应批次。
- 隔离服务检查覆盖无模型运行、托管访问、模拟 AI 请求、采集重试及重启。浏览器模拟覆盖来源、换版、前后台切换、空闲更新和草稿保留。
- 公网 Chrome 检查覆盖首页与上传包逐字节一致、中美比较的原值及差距、日报、手机探索、研究室、国家页、桌面中文与手机英文版本说明、经典图表和中美简报预览。未调用付费生成，手机检查使用浏览器模拟。
