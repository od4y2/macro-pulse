# MacroPulse Daily · 每日宏观观察

本地版本 0.1.9。从项目根目录打开 [最新一期](../logs/daily/index.html)，或在仪表盘侧栏选择 **Daily · 每日宏观观察**。也可直接在已运行的仪表盘 URL 后加 `?daily=1`。日报分支在启动原有查询服务之前读取存档，阅读、搜索和下载都不访问外部模型。首次运行后才有内容，Git 不分发本地资料。

## 每天看什么

- 先读导语和覆盖明细。首期建立基线，旧消息不计入新增。迟到资料和同一事件的实质修订分别标记。只精确到日期的来源采用保守截止。无正式公布时间的数值用交易有效日或观察期末，并单列首次收录时间。
- 点击「关联与猜想」左侧的一则事实可定位资料和原文。右侧把假设、其他解释、提升与降低判断的条件分开。前三条直接展开，其余可点开。默认用固定规则和中文模板，不做无依据的市场预测。题目与验证条件在提出时保留。观察结果只能支持或削弱那个具体推论。
- 重大变化和小信号各最多三条，资料库收录比首页更多的记录。搜索、选择地区、来源和主题，单独核对统计期、发布日、数值及首见时间。超过当前列表期限的内容可查往期。发布源提供的列表有长度限制，长期关机可能漏掉旧公告。
- 「跟踪」保存在当前浏览器、当前页面地址的本机存储中，可移除。若浏览器不允许存储，会提示只在当前页面有效。建议一直从同一份 index.html 阅读。换浏览器或从离线文件切换到仪表盘，个人标记不会自动同步。系统对假设的后续验证独立运行。
- 「下载本期」导出同版 JSON。只读使用时直接打开本地文件即可。保留整个目录以便使用往期链接。首期日期和后续补跑均用实际成功时间。页面开着过夜时重新打开或刷新即可看到新一期。

## 哪些资料会进入观察

| 范围 | 原始资料 | 观察条件及边界 |
|---|---|---|
| 中国 | [国家统计局](https://www.stats.gov.cn/sj/zxfb/) | 比较品种相同的相邻两旬。上涨占比变化至少 10 个百分点才提示。对照月度出厂价和购进价，不能直接推断企业利润或消费通胀。其他公告仅核对题名和日期 |
| 欧洲 | [欧洲央行](https://www.ecb.europa.eu/rss/press.html) | 对照政策决定和已签工资协议。区分一次性支付的两种算法及覆盖率。工资数据在决议之后发布时，不能用来解释此前决策 |
| 美国 | [美联储](https://www.federalreserve.gov/feeds/feeds.htm)、[纽约联储](https://www.newyorkfed.org/markets/reference-rates/sofr)、[劳工统计局](https://www.bls.gov/ces/) | 对照决议、SOFR 与第 99 百分位的差。利差超过此前 60 个有效日的第 90 百分位且利率变动至多 2 基点才算单次异常。临时就业服务与非农总就业三个月变化方向相反需另有连续留存月份，并检查新版历史 |
| 跨市场 | [欧洲央行参考汇率](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html)、[美国财政部](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve) | 五个观察日区间起止一致，美元对固定九种货币至少七种同向且中位变幅至少 0.5%，两年期收益率变动至少 5 基点才建立关系。后续用五个新的共同日期验证。不同市场的取价时刻不同 |
| 其他政策材料 | [日本银行](https://www.boj.or.jp/en/rss/whatsnew.xml)、[国际清算银行](https://www.bis.org/doclist/cbspeeches.rss) | 日本政策决定链接到正式文件，未自动解析的 PDF 不推断幅度。央行讲话按转载索引保存，不能代替正式决定 |

这些阈值是阅读筛选规则。选题范围由已接入的来源和规则决定，未对全部新闻、用户自选资料或付费数据库做开放搜索。来源无法取得会显示缺口。小信号和联系允许留空，不按转载热度凑数。

## 本地操作

从本工作树根目录运行。需要 Python 3.12 以上和项目依赖。

~~~sh
PYTHONPATH=src python -m macropulse.daily --status
PYTHONPATH=src python -m macropulse.daily
PYTHONPATH=src python -m macropulse.daily --scheduled
~~~

第二行立即刷新，会联系公开来源。第三行使用北京时间 08:00 截止检查。来源全部正常后，当天的整点检查不再联网。作业使用本地文件锁，每次只允许一个写入者。每份日报保存冻结 JSON 和 HTML，新页面生成后才原子替换 index.html。部分失败单列来源，全部失败时保留上次成功版本，下一次检查再试。不向现有 PostgreSQL 写入数据。

当日 08:00 后的一期如果有来源标为「失败」或「部分」，同一上海日期内从下个整点起最多自动补核三轮，每小时最多一轮。先请求有缺口的来源，有来源恢复正常后再核对其余来源。只有至少一个缺口恢复且其他来源状态没有恶化时，才以实际核对时间生成「来源补核」新刊。原刊始终保留，未改善时不切换索引。单纯的发布滞后、沿用旧观察和初值不会触发补核。第二天 08:00 重新检查全部来源。

用 `--status` 查看最新一期的 `coverage_complete` 和最近一次检查的 `last_check_ok`、`recovery_count`。成功出刊仍可能有缺口。补核未改善时，`last-check.json` 可能只记录重试的来源，完整覆盖情况以相应期次的 JSON 为准。

macOS 用户级任务名为 `com.macropulse.daily`。使用 [配置生成器](../scripts/daily_launchagent.py) 生成与当前解释器、工作树配对的 launchd 定义。登录、整点和睡眠期间错过的日历事件触发本机时间检查。按上海时区判断是否到期，通常每天只采集一轮。休眠或关机时不能即时采集，唤醒或登录时按实际时间补最近一期。无需保持仪表盘或 Codex 对话开启。保持项目和专用解释器路径可用。环境变化或全源中断时检查 `logs/daily/last-check.json` 和调度日志。

~~~sh
launchctl print "gui/$(id -u)/com.macropulse.daily"
~~~

如要暂停，在当前 macOS 用户环境执行下列两行。保留 plist 和全部本地历史。

~~~sh
launchctl disable "gui/$(id -u)/com.macropulse.daily"
launchctl bootout "gui/$(id -u)/com.macropulse.daily"
~~~

如要恢复，先核实路径仍为本工作树和原有解释器。

~~~sh
launchctl enable "gui/$(id -u)/com.macropulse.daily"
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.macropulse.daily.plist"
~~~

代码回退前先暂停日程。可直接切回保留的 U20 工作树阅读旧版，或从本地提交分离检出对应阶段。无需降级数据库，避免直接覆盖每日档案。本地检查只覆盖此计算机和已核对的接口，不代表云端、公开分发、生产权限或付费调用已获确认。
