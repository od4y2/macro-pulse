# 日报生成目录和读取目录

日报发布任务在自己的工作树下写入 `logs/daily`。发布以更新 `index.html` 为准，读端只接受该索引列出的期号。

本机已配置的 `com.macropulse.daily` 使用 `$HOME/Developer/macro-pulse-daily/logs/daily` 发布。3.1 冻结预览默认优先读取自身工作树复制的 `logs/daily`，适合重现两期原刊。两处目录各有自己的索引。冻结预览中的重复期次不能作为新发布或真实回访证据。

要让本地工作台跟随实际生成目录，在端口 5190 空闲时从工作台目录运行下方命令。

```sh
MACROPULSE_DAILY_DIRECTORY=$HOME/Developer/macro-pulse-daily/logs/daily ./Start-MacroPulse.command
```

如果工作台已经运行，环境变量在下一次启动时读取。取消变量即可恢复工作树的默认目录。另设 `MACROPULSE_DAILY_EDITORIAL=0` 可关闭编辑复核中的量化筛选，仍可阅读或下载同一份原刊并使用个人跟踪。两项设置只影响工作台读端。

编辑复核以原刊的证据截止点重放。研究员可下载带分组的核对记录。匿名评阅继续使用日报原有的盲评入口。两份复制原刊使用相同的 84 个资料编号与版本，只有一个独立证据日，尚无法留出独立评阅日期。

## 政策观察

在「每日宏观观察」选择「政策观察」，或使用 `/?daily=1#policy-watch`。选期后可以从汇率、美债或本期已有猜想查看相关决议。分区和离线下载共用同一刊的证据截止时间。旧刊没有补充汇率时保留缺口。设置 `MACROPULSE_DAILY_POLICY=0` 后启动工作台，可隐藏分区及下载中的政策对照。

话题按单期可核实的资料生成。直达某个话题可以用 `/?daily=1#policy-watch/cn-fuel` 等地址。能源政策与财政融资各有独立的数据来源。关闭时分别设置 `MACROPULSE_DAILY_NDRC=0`、`MACROPULSE_DAILY_USDEBT=0`。旧刊仍按原刊内容显示。

| 话题 | 数据与边界 |
|---|---|
| 中国能源价格 `cn-fuel` | 发改委成品油调价与国家统计局同品级旬报。统计期末或之后的调价不可解释整旬数据 |
| 美国财政融资 `us-debt` | 财政部季度再融资声明中分月计划拍卖额与同月、同期限收益率。实际发行和投标结果另行核实 |
| 欧元区工资 `eu-wages`、美国短期融资 `us-funding` | 复用当期已验证的决议、观测和原刊判断。缺失关键资料则不显示该话题 |
| 跨国汇率 `usd-yields` | 同起止日的汇率、美债与当时可核实的央行公告。六种补充货币不进入原九币统计 |

设置 `MACROPULSE_DAILY_BOE=1` 可试采英格兰银行最新已过当地发布日期的 MPC 决议。新来源首次采集按基线处理。

下面的命令在仓库根目录执行，使用独立目录试跑。需要可访问官方来源的项目 Python 环境。

```sh
trial=$(mktemp -d)
MACROPULSE_DAILY_BOE=1 PYTHONPATH=src python -m macropulse.daily --directory "$trial"
```

在已构建的工作台上，启动服务时设 `MACROPULSE_DAILY_DIRECTORY="$trial"` 即可读取试刊。试验记录见[政策观察验收](../evidence/Daily/policy-watch.md)。
