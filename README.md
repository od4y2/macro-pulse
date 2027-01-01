# MacroPulse 4.7

本仓库提供 4.7 源码。正式站独立部署，请在[健康页](https://macropulse-production-ccc51b9c.up.railway.app/ready)核对 `release`。4.7 对应 `d6423600e77a79f0`，4.4 对应 `6333db48673176dd`。下文介绍 4.7 功能。

[打开 MacroPulse](https://macropulse-production-ccc51b9c.up.railway.app/) · [中美失业率比较](https://macropulse-production-ccc51b9c.up.railway.app/?country=CHN&metric=unemployment_rate&range=10Y&page=comparison&peer=USA) · [提问与分析](https://macropulse-production-ccc51b9c.up.railway.app/?page=research&country=CHN) · [最新日报](https://macropulse-production-ccc51b9c.up.railway.app/?daily=1)

MacroPulse is a bilingual workspace for exploring macroeconomic indicators across ten economies. Compare time series, inspect original observations, test a hypothesis and save the evidence behind a conclusion. The core research tools work without a model.

## 从一个问题开始

在「提问与分析」输入“中国和日本过去十年通胀率谁高？”，确认指标和年份，查看共同年份的读数和差距。切换样本或分段年份，检查结论对区间和反例是否敏感。保存研究后，可以从工作台回到原图和数据来源。

4.7 整合了就业十年图、同年跨国对照、沿用条件追问和判断续读。试试[中国 2023 年就业](https://macropulse-production-ccc51b9c.up.railway.app/?story=jobs&country=CHN&year=2023)，点一个年份，核对总体与青年的前后两年原值，再比较其他经济体。手机上可直接操作图表和复算，桌面与手机都支持中英文和明暗主题。收藏、草稿和判断记录保存在当前浏览器，换设备前请导出备份。

## Source and deployment

- [MacroPulse 4.7](MacroPulse4_7_Inquiry/) contains the current UI and analysis extensions. [Shared Python code](src/macropulse/) provides the data and analysis layer.
- [Production release](publish/RELEASE-4.7.md) documents the verified build, input checks, Docker upload and rollback. The [health endpoint](https://macropulse-production-ccc51b9c.up.railway.app/ready) reports the live release and collection status.
- [Data definitions](docs/NormalizationRules.md), [Daily](docs/Daily.md) and [research reports](docs/ResearchReport.md) cover methodology and limitations. The [earlier local workspace](web/README.md) remains available for development.

The public repository contains source, dependency locks, tests and fingerprints. The operator keeps the Docker archive, frozen inputs, service credentials and live data volume separately. The live site can lag behind this repository. Check the release ID before comparing features. The root Streamlit entry remains available for compatibility.
