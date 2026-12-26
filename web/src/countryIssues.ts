// Dated, bilingual editorial notes. The cited releases are external to the
// World Bank snapshot and must never enter the model payload or evidence JSON.
export type Copy = readonly [zh:string,en:string]
type Source = [Copy,string]
export type Issue = {
  period:Copy
  title:Copy
  thesis:Copy
  chart:{caption:Copy,unit:'%'|'pp'|'k'|'m',rows:[Copy,number][],source:number,note:Copy}
  sections:{title:Copy,body:Copy,reasoning:Copy,refs:number[]}[]
  test:Copy
  sources:Source[]
}

const china:Issue={
  period:['2025 至 2026 年 10 月','2025 to Oct 2026'],
  title:['工业利润回升，企业回款却在变慢','Industrial profits are up. Why are firms waiting longer to get paid?'],
  thesis:[
    '一批货卖出去，利润表上有了盈利，货款却可能还没到账。2026 年前十个月，规模以上工业企业利润同比增长 16%，到 10 月末，平均回款时间反而比上年同期多了 1.4 天。供应商能否把订单变成现金，决定了它有多少余力备货、招人。',
    'A sale can lift earnings before cash arrives. In the first ten months of 2026 industrial profits rose 16% year on year, yet collection took 1.4 days longer by October. That lag affects what suppliers can spend on stock and staff.'
  ],
  chart:{
    caption:['应收账款和库存增长快于营收','Sales and funds tied up in working capital'],unit:'%',source:1,
    rows:[[['营业收入','Revenue'],6.7],[['应收账款','Receivables'],10.5],[['产成品存货','Finished goods'],12]],
    note:['规上工业企业同比变化。营收为 2026 年 1–10 月累计，另两项为 10 月末余额。','Year-on-year changes at industrial firms above the size threshold. Jan–Oct 2026 revenue and end-October balances.']
  },
  sections:[
    {title:['回款慢，仅仅是因为生意做大了吗？','Can bigger order books explain the delay?'],
      body:['销售增加，本来就会带来更多应收账款。值得留意的是，把销售规模考虑进去后，平均回收期仍延长至 72.2 天。产成品周转也慢了 0.6 天，达到 21.2 天。货在库房和货款在客户账上，都会占用企业周转的钱。','More sales normally mean more unpaid invoices. Even after scaling by revenue, collection took 72.2 days. Finished goods spent 21.2 days in inventory, up 0.6 day. Suppliers can have cash tied up both before shipping and after invoicing.'],
      reasoning:['回款变慢有几种解释。放宽账期争取订单、为旺季备货，都会产生类似结果。若发货后库存下降，回款却继续变慢，就应优先查客户账期和逾期比例。','Neither figure establishes a default. Longer credit terms or building inventory for a busy season could look similar. If goods clear but payments keep slowing, examine payment terms and overdue invoices first.'],refs:[1]},
    {title:['利润改善有实据，但并非每家工厂都一样','Margins recovered, unevenly'],
      body:['2025 年全年，规上工业企业收入增长 1.1%，成本却增长 1.3%。到 2026 年前十个月，收入增速达到 6.7%，超过成本的 6.2%，营业收入利润率同比提高 0.45 个百分点。利润回升有经营层面的支撑。','In 2025, industrial costs rose 1.3% against revenue growth of 1.1%. In Jan–Oct 2026 sales grew 6.7% and costs 6.2%. The profit margin rose 0.45 percentage point year on year. The earnings improvement has an operating basis.'],
      reasoning:['同期私营企业利润增长 11.4%，外商及港澳台投资企业仅增长 0.2%。行业构成和上年基数不同，不能从全国利润增幅直接推算一家企业的加薪或招聘空间。','Over the same ten months, profits rose 11.4% at private firms but just 0.2% at foreign and Hong Kong, Macao and Taiwan invested firms. Industry mix and base effects limit what the national figure says about a particular employer.'],refs:[2,1]},
    {title:['内需能不能接住新增的供给？','Can household demand absorb more output?'],
      body:['2025 年，最终消费拉动经济增长 2.6 个百分点，货物和服务净出口拉动 1.6 个百分点。外需值得关注，但只看出口会漏掉更大的消费贡献。这里的最终消费还包括政府消费。','In 2025, final consumption contributed 2.6 percentage points to real GDP growth, compared with 1.6 from net exports. Export demand mattered, but final consumption, which includes government spending, contributed more.'],
      reasoning:['再单看家庭。2026 年前三季度，人均可支配收入实际增长 4.4%，人均消费支出实际增长 2.7%。居民购买力在改善，支出跟进得慢了 1.7 个百分点。两项统计没有追踪同一批工厂的客户，不能据此把工业回款变慢归因于家庭少花钱。','In Jan–Sep 2026 real disposable income per person grew 4.4% and real spending 2.7%. Spending trailed purchasing power by 1.7 points. The household survey does not identify industrial buyers, so it cannot establish why firms wait longer to collect.'],refs:[3,4]}
  ],
  test:['如果利润率保持改善，同时回款天数和库存周转天数都比上年缩短，利润改善就更有可能转成可动用的现金。若只有利润上升，先看经营现金流，再判断企业有没有扩张的底气。','If margins hold up and both collection and inventory days fall year on year, earnings are more likely to translate into usable cash. If profits alone rise, check operating cash flow before inferring expansion capacity.'],
  sources:[
    [['国家统计局 · 2026 年 1–10 月工业利润','NBS · Industrial profits, Jan–Oct 2026'],'https://www.stats.gov.cn/sj/zxfbhjd/202611/t20261127_1965949.html'],
    [['国家统计局 · 2025 年工业利润','NBS · Industrial profits, 2025'],'https://www.stats.gov.cn/xxgk/sjfb/zxfb2020/202601/t20260127_1962382.html'],
    [['国家统计局 · 2025 年统计公报','NBS · 2025 statistical communiqué'],'https://www.stats.gov.cn/sj/zxfb/202602/t20260228_1962662.html'],
    [['国家统计局 · 2026 年前三季度居民收支','NBS · Household budgets, Jan–Sep 2026'],'https://www.stats.gov.cn/sj/zxfbhjd/202610/t20261019_1965612.html']
  ]
}

const japan:Issue={
  period:['2025 至 2026 年 9 月','2025 to Sep 2026'],
  title:['加薪终于跑赢物价，购买力补回来了吗？','Pay is beating prices again. Has purchasing power recovered?'],
  thesis:['日本家庭面对的是两道不同的门槛。第一道是工资涨得比物价快，第二道是填上此前的购买力损失。2026 年 9 月跨过了第一道，单月的好消息还回答不了第二个问题。','Japan faces two pay tests. Can earnings outrun rising prices, and have they made up earlier losses? September 2026 cleared the first hurdle. One month cannot settle the second.'],
  chart:{caption:['同一份工资的两种读法','One pay packet, two readings'],unit:'%',source:2,
    rows:[[['现金工资','Cash earnings'],4.4],[['消费价格','Consumer prices'],2.4],[['实际工资','Real earnings'],2]],
    note:['2026 年 9 月同比。5 人及以上单位，物价剔除自有住房估算租金。','Sep 2026 year on year. Establishments with 5+ workers. Prices exclude imputed rent.']},
  sections:[
    {title:['工资单上涨，购物篮却曾经缩水','Why a bigger pay cheque bought less'],
      body:['2025 年人均现金工资增长 2.3%，厚生劳动省用于衡量购买力的消费价格上涨 3.7%，实际工资指数下降 1.3%。一份工作能否保障生活，还得看每月收入能换回多少商品和服务。','In 2025 cash earnings per worker rose 2.3%, while the price measure used for purchasing power rose 3.7%. Real earnings fell 1.3%. Having a job and being able to afford the same basket are separate outcomes.'],
      reasoning:['如果改用包括自有住房估算租金的综合物价指数，实际工资降幅为 0.8%。两种算法都指向购买力下降。实际工资按指数相除计算，直接用两个已取整的涨幅相减会有误差。','Using all-items CPI including imputed rent gives a smaller 0.8% fall. Both measures point down. The official series divides indices, so subtracting rounded growth rates only approximates it.'],refs:[1]},
    {title:['9 月的改善能写进家庭长期预算吗？','Can a household count on September’s gain?'],
      body:['2026 年 9 月，实际现金工资同比增长 2.0%。剔除加班等因素的所定内工资也增长了 3.6%，高于同期 2.4% 的物价涨幅。改善不只出现在含奖金的工资总额里。','Real cash earnings rose 2.0% year on year in September 2026. Scheduled earnings excluding overtime rose 3.6%, ahead of the 2.4% price rise. The improvement extended beyond the bonus-inclusive total.'],
      reasoning:['2025 年的全年平均和 2026 年 9 月的同比使用不同基期，不能把两者相加。判断损失是否填平，需要比较相同月份的实际工资水平，或者等完整年度平均值。','A calendar-year average and a September year-on-year change have different bases. To test recovery, compare real pay levels for like months or use complete calendar years.'],refs:[1,2]}
  ],
  test:['连续观察常规工资和食品、能源开支。若扣除奖金后的工资持续跑赢家庭常买的商品，改善才更可能转化为稳定的消费能力。','Track recurring pay against food and energy costs. Sustained gains excluding bonuses give families more room to commit to recurring spending.'],
  sources:[
    [['厚生劳动省 · 2025 年每月劳动统计年报','MHLW · 2025 annual earnings'],'https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r07/25cr/dl/pdf25cr.pdf'],
    [['厚生劳动省 · 2026 年 9 月工资终值','MHLW · Sep 2026 final earnings'],'https://www.mhlw.go.jp/toukei/itiran/roudou/monthly/r08/2609r/dl/pdf2609r.pdf']
  ]
}

const korea:Issue={
  period:['2025 至 2026 年 11 月','2025 to Nov 2026'],
  title:['韩国就业净增，二十多岁的人却在掉队','More people are working. Why are people in their twenties missing out?'],
  thesis:['2026 年 11 月，韩国就业人数比一年前多了 9.4 万。拆开看，二十多岁的人少了 14.3 万，三十多岁的人恰好多了 14.3 万。全国净增掩盖了截然不同的入职环境。','Korea added 94,000 employed people over the year to November 2026. Employment fell by 143,000 among twenty-somethings and rose by the same number among thirty-somethings. The national gain masks a sharp divide.'],
  chart:{caption:['哪些年龄段增加了就业？','Employment changes by age'],unit:'k',source:2,
    rows:[[['20–29 岁','20–29'],-143],[['30–39 岁','30–39'],143],[['40–49 岁','40–49'],-42],[['60 岁及以上','60+'],133]],
    note:['2026 年 11 月同比，千人。只列部分年龄段。','November 2026, annual change in thousands. Selected age groups.']},
  sections:[
    {title:['只用年轻人口变少，能解释多少？','Is a smaller generation the whole explanation?'],
      body:['2025 年，60 岁及以上就业人数增加 34.5 万，二十多岁就业人数减少 17 万。人口年龄结构会改变人数，所以还要看同一年龄组里有工作的人占多少。','In 2025 employment rose by 345,000 among people aged 60+ and fell by 170,000 among those in their twenties. Demographics affect counts, so the share employed within an age group is a second test.'],
      reasoning:['官方青年就业率在 2025 年下降 1.1 个百分点。到 2026 年 11 月，该比率同比又下降 1.1 个百分点，同期 15–64 岁就业率却上升 0.3 个百分点。即使考虑人数变化，青年组内部的就业比例仍在下降。','The official youth employment rate fell 1.1 points in 2025. In November 2026 it was 1.1 points below a year earlier, while the rate for ages 15–64 rose 0.3 point. The youth employment share fell even after allowing for the size of that group.'],refs:[1,2]},
    {title:['经验门槛还是延迟入职？','Experience requirements or a later start?'],
      body:['一家企业如果只补有经验的岗位，整体招聘回升也未必帮得到刚离校的人。但延长学业或备考同样会压低青年就业率。只看就业人数，分不出这两种情形。','A firm replacing experienced staff may add jobs without opening a route for graduates. Longer studies or exam preparation can also reduce youth employment. Headcounts alone cannot separate the mechanisms.'],
      reasoning:['两组人同增同减也不能证明谁替代了谁。应把首次就业所需时间和毕业后仍在求职的人数，与企业对工作经验的要求放在一起看。官方青年组和二十多岁组的年龄范围也有区别。','The offsetting changes do not establish displacement. Compare time to first job and graduate job search with experience requirements. The official youth group and the 20–29 group have different age boundaries.'],refs:[2]}
  ],
  test:['如果青年就业率回升、毕业到第一份工作的时间缩短，入职难的判断就会减弱。若失业率下降的同时就业率也下降，先查退出求职的人数。','A higher youth employment share and a shorter wait for a first job would weaken the entry-barrier explanation. Falling unemployment alongside falling employment calls for a check on participation.'],
  sources:[
    [['韩国政府 · 2025 年度就业动向','Korean government · 2025 employment'],'https://www.korea.kr/briefing/policyBriefingView.do?newsId=156739604'],
    [['韩国政府 · 2026 年 11 月就业动向','Korean government · Nov 2026 employment'],'https://www.korea.kr/briefing/policyBriefingView.do?newsId=156793960']
  ]
}

const us:Issue={
  period:['2024 至 2026 年 10 月','2024 to Oct 2026'],
  title:['美国有数百万个空缺，换工作却未必容易','Millions of openings, but how easy is it to switch jobs?'],
  thesis:['在职者敢不敢辞职，和企业愿不愿意招人，是观察美国就业的两面。2025 年主动离职和入职都减少了，裁员和解雇却增加。对打算换工作的人，这比单看失业率更有用。','US workers quit less often in 2025, employers made fewer hires, and layoffs and discharges rose. For anyone weighing a job change, the two sides of the hiring market reveal more than the unemployment rate alone.'],
  chart:{caption:['劳动力流动发生了什么变化？','Changes in worker flows'],unit:'m',source:1,
    rows:[[['新入职','Hires'],-1.5],[['主动离职','Quits'],-1.3],[['裁员及解雇','Layoffs and discharges'],1.2]],
    note:['2025 年比 2024 年，百万次。统计人次，同一人一年可出现多次。','2025 versus 2024, millions of events. A person can appear more than once.']},
  sections:[
    {title:['离开岗位的人少了，安全感就更强吗？','Do fewer departures mean greater security?'],
      body:['2025 年美国非农部门全年离职总量比上年少约 25 万人次。这个小变化背后，主动离职少了 130 万人次，裁员和解雇多了 120 万人次。一个主要由员工决定，另一个主要由雇主决定。','Total US nonfarm separations fell by about 251,000 in 2025. Within that modest net change, quits fell by 1.3 million and layoffs and discharges rose by 1.2 million. One reflects worker decisions, the other employer decisions.'],
      reasoning:['主动离职减少也可能意味着员工对现岗位更满意。但同期入职减少 150 万人次，年平均职位空缺率从 4.6% 降至 4.3%。三项一起看，外部机会减少比单纯的留任意愿增强更值得警惕。','Quits can fall because workers prefer to stay. But hires also fell by 1.5 million and the annual average vacancy rate slipped from 4.6% to 4.3%. Taken together, the data give more reason to examine a loss of outside options.'],refs:[1]},
    {title:['招聘广告和实际入职隔着一道门','An opening is only the start'],
      body:['2026 年 10 月末有 770 万个空缺，当月入职 540 万人次。前者是月末那一天还空着的职位，后者是整个月新开始的雇佣关系。不能相减得出有多少岗位招不到人。','There were 7.7 million vacancies at the end of October 2026 and 5.4 million hires during the month. One counts open positions on a single day, the other counts hiring over a month. Subtraction cannot reveal unfillable jobs.'],
      reasoning:['该月金融保险业的职位空缺增加了 16.2 万个。行业集中度会影响个人机会。对跨行业求职的人，目标行业的实际招聘和薪资更有参考价值。','Finance and insurance openings rose by 162,000 that month. A concentration in a few industries matters to a career changer. Check hiring and pay in the destination industry before treating national vacancies as accessible openings.'],refs:[2]}
  ],
  test:['如果入职率和主动离职率持续同步回升，且裁员率没有抬头，换工作的选择才算真正变多。如果只有空缺率上升，就要留意招聘周期和技能错配。','Look for sustained gains in hiring and quits without a rise in layoffs. A rise in vacancies alone warrants checking hiring delays and skill mismatches.'],
  sources:[
    [['美国劳工统计局 · 2025 年 JOLTS 年度估计','BLS · JOLTS annual estimates for 2025'],'https://www.bls.gov/news.release/archives/jolts_03132026.htm'],
    [['美国劳工统计局 · 2026 年 10 月 JOLTS','BLS · October 2026 JOLTS'],'https://www.bls.gov/news.release/archives/jolts_12012026.htm']
  ]
}

const germany:Issue={
  period:['2022 至 2026 年第三季度','2022 to Q3 2026'],
  title:['德国走出衰退，制造业也转过弯了吗？','Germany is growing again. Have factories turned the corner?'],
  thesis:['全国经济在连续两年收缩后恢复增长，但率先拉动经济的是家庭和政府消费。对靠机械和汽车订单吃饭的供应商，真正的转折要看工厂能否连续几个季度扩大生产。','After two years of contraction, household and government consumption led the return to growth. Suppliers tied to machinery and car orders need a different test — can factories sustain more than a few quarters of expansion?'],
  chart:{caption:['制造业与建筑业仍在收缩','The split behind the 2025 recovery'],unit:'%',source:1,
    rows:[[['实际 GDP','Real GDP'],0.2],[['制造业增加值','Manufacturing value added'],-1.3],[['建筑业增加值','Construction value added'],-3.6]],
    note:['德国联邦统计局 2026 年 1 月初估，2025 年实际同比增速。','Destatis January 2026 estimate. Annual real growth in 2025.']},
  sections:[
    {title:['总量刚刚转正，之前的损失还在','Returning to growth did not erase past losses'],
      body:['按德国联邦统计局初估，2025 年实际 GDP 回升 0.2%，制造业增加值却连续第三年下降，汽车和机械行业都出现下滑。建筑业增加值下降 3.6%，工程需求也难以全面接替工业订单。','In the initial 2025 estimate, GDP edged up 0.2% while manufacturing value added fell for a third year. Both vehicles and machinery lost ground. A 3.6% decline in construction value added also limited the scope for building projects to take up the slack.'],
      reasoning:['这能解释同一座城市里商店和工业园的不同感受。居民消费恢复可以支撑门店客流，设备厂却要等客户愿意扩产，才有理由增加班次。','A recovery in household purchases can bring shoppers back to local stores. A machine builder needs customers to commit to expanding capacity before adding shifts.'],refs:[1]},
    {title:['同比回升，环比又掉头','A year-on-year gain, a quarterly setback'],
      body:['2026 年第三季度，制造业实际增加值比上年同期高 1.5%，但经季节和工作日调整后，比第二季度低 0.3%。前两个季度都曾环比增长。','In Q3 2026 real manufacturing value added was 1.5% above a year earlier. After seasonal and calendar adjustment it slipped 0.3% from Q2, following two quarters of gains.'],
      reasoning:['同比说明水平已经修复了一部分，环比说明最近一步失去了速度。电气设备和其他运输设备较强，机械设备销售收入却再度下降。用一次环比回落断言工业再陷衰退，证据也不够。','The annual comparison shows some repair, while the latest quarter lost momentum. Electrical and other transport equipment gained, yet machinery revenue fell again. One quarterly setback is too little evidence to call another industrial recession.'],refs:[2]}
  ],
  test:['分开跟踪本土和海外机械订单，再看是否转成产量和工时。只有少数大额订单回升、常规订单仍弱时，供应链小厂很难同步受益。','Separate domestic and export machinery orders, then check production and hours. A recovery limited to a few large orders may bypass smaller suppliers.'],
  sources:[
    [['Destatis · 2025 年 GDP 初估','Destatis · First 2025 GDP estimate'],'https://www.destatis.de/EN/Press/2026/01/PE26_017_811.html'],
    [['Destatis · 2026 年第三季度详报','Destatis · Q3 2026 detailed results'],'https://www.destatis.de/EN/Press/2026/11/PE26_409_811.html']
  ]
}

const uk:Issue={
  period:['2024 至 2026 年上半年','2024 to H1 2026'],
  title:['英国人均产出提速，家庭收入为何反而放慢？','UK output per person picked up. Why did household income slow?'],
  thesis:['把英国经济增长平摊到每个人头上，2025 年看起来比上年好得多。但把税收、福利和物价考虑进去，家庭实际能支配的收入增速反而只剩上年的三成。两种感受都有数据依据。','UK output per person picked up markedly in 2025. Yet after taxes, transfers and inflation, growth in cash households could spend or save slowed to three tenths of its previous pace.'],
  chart:{caption:['人均实际增速的变化','Change in real growth per person'],unit:'pp',source:1,
    rows:[[['人均 GDP','GDP per head'],0.8],[['人均可支配收入','Disposable income per head'],-2.1]],
    note:['2025 年增速减 2024 年增速，单位为百分点。收入不含实物社会转移。','2025 growth less 2024 growth in percentage points. Income excludes social transfers in kind.']},
  sections:[
    {title:['分母变化，改变了人均增长的读法','The population denominator matters'],
      body:['按英国国家统计局 2026 年蓝皮书，2024 至 2025 年，实际 GDP 增速从 1.1% 变为 1.2%，人均增速却从 0.1% 升到 0.9%。同期人口增长放慢，让相近的总量增速对应了差别很大的人均结果。','In the ONS 2026 Blue Book, GDP growth moved from 1.1% in 2024 to 1.2% in 2025, while growth per person went from 0.1% to 0.9%. Slower population growth helped turn similar national rates into very different per-person results.'],
      reasoning:['人均产出提高可以来自人口变化、就业比例或每小时产出的变化。只凭这组数字，还不能断言英国企业提高了生产效率。','Output per person can change with population, employment or output per hour. The headline increase alone does not establish a productivity breakthrough.'],refs:[1]},
    {title:['哪些改善能用来付房租？','Which gains can cover the rent?'],
      body:['不计实物社会转移，人均实际可支配收入增速从 3.0% 放缓到 0.9%。计入政府提供的教育、医疗等服务后，2025 年增速为 1.5%。服务有价值，家庭却不能直接拿这些服务支付房租。','Real disposable income per head excluding transfers in kind slowed from 3.0% to 0.9%. Including services such as publicly provided education and health care raises the 2025 figure to 1.5%. Those services matter, but they cannot directly pay the rent.'],
      reasoning:['2026 年第一、二季度实际 GDP 环比分别增长 0.6% 和 0.5%。经济继续扩张，家庭现金预算能否跟上，还需要同口径的收入数据。','Real GDP rose 0.6% and 0.5% quarter on quarter in Q1 and Q2 2026. To tell whether cash budgets kept up, compare household income over matching periods.'],refs:[1]}
  ],
  test:['把人均实际可支配收入与住房支出、每小时产出一起看。若生产率提高而家庭扣除住房支出后的余钱仍少，问题就转向收入分配和住房负担。','Follow real income per person, housing costs and output per hour. If productivity rises but little remains after housing costs, turn to distribution and affordability.'],
  sources:[[['英国国家统计局 · 2026 年国民账户蓝皮书','ONS · Blue Book 2026'],'https://www.ons.gov.uk/economy/grossdomesticproductgdp/compendium/unitedkingdomnationalaccountsthebluebook/2026/nationalaccountsataglance']]
}

const india:Issue={
  period:['2023 至 2025 年','2023–2025'],
  title:['印度的增长，能给多少人一份稳定的工资？','How far is India’s growth reaching salaried workers?'],
  thesis:['在印度，经济增长和找到工作之间，还有一个问题。新机会是有固定工资的岗位，还是需要自己承担淡旺季风险的生计？过去三年，就业结构在往固定薪酬移动，但自雇仍占多数。','A household depends on how work pays as much as on whether someone works. India’s employment mix has shifted toward regular pay, but most workers are still self-employed and often carry the risk of uneven demand.'],
  chart:{caption:['自雇者占全部就业人员的比例','Self-employment as a share of workers'],unit:'%',source:1,
    rows:[[['2023','2023'],58.2],[['2024','2024'],57.5],[['2025','2025'],56.2]],
    note:['印度 PLFS 通常活动状态口径。2025 年调整了抽样设计。','PLFS usual status. Survey sampling changed in 2025.']},
  sections:[
    {title:['稳定领薪的人多了，覆盖面仍有限','Regular pay is gaining ground from a low base'],
      body:['2024 至 2025 年，定期领取工资或薪金的就业者占比从 22.4% 提高到 23.6%。与此同时，2025 年自雇者仍占 56.2%。开店接单和按月领薪都算就业，对家庭安排房租、学费的意义却不相同。','Regular wage or salaried work rose from 22.4% of workers in 2024 to 23.6% in 2025. Self-employment still accounted for 56.2%. Running a shop and collecting a salary both count as work but allow different ways of budgeting for rent or school fees.'],
      reasoning:['定期领薪并不保证有长期合同或社会保障，自雇也可能是主动选择。要判断工作质量，还需看实际收入波动和保障覆盖。调查在 2025 年改版，小幅跨年变化应谨慎解读。','A regular wage does not guarantee a long contract or social protection. Self-employment can be voluntary. Check real earnings volatility and benefits, and interpret small changes cautiously across the 2025 survey redesign.'],refs:[1]},
    {title:['相同的失业率背后，谁有机会进入劳动力市场？','Equal unemployment rates, unequal access to work'],
      body:['按印度 2025 年调查，15 岁及以上男女失业率同为 3.1%，但男性劳动参与率为 79.1%，女性只有 40.0%。失业率只统计已经进入劳动力市场的人，整整 39.1 个百分点的参与差距被留在分母之外。','In the 2025 survey the unemployment rate was 3.1% for both men and women aged 15+. Participation was 79.1% for men and 40.0% for women. The 39.1-point participation gap is invisible in unemployment rates because only labour force members enter the denominator.'],
      reasoning:['因此，女性参与率和就业人口比同时上升，即使短期失业率也上升，也可能意味着更多人开始寻找有报酬的工作。这里采用印度本国调查，与下方国际估计口径分开。','If both female participation and employment as a share of population rise, a temporary increase in unemployment may accompany wider access to paid work. These national survey rates are distinct from the international estimates below.'],refs:[1]}
  ],
  test:['若女性就业人口比、定期领薪占比和扣除物价后的收入一起提高，更能说明增长惠及更多家庭。只看工资岗位占比，容易漏掉退出就业的人。','Look for rising female employment relative to population, a higher salaried share and higher real pay together. A changing share alone can miss people leaving work.'],
  sources:[[['印度统计与计划执行部 · 2025 年 PLFS','MoSPI · PLFS annual report 2025'],'https://www.pib.gov.in/PressReleasePage.aspx?PRID=2246009&lang=2&reg=48']]
}

const brazil:Issue={
  period:['2024 至 2026 年第一季度','2024 to Q1 2026'],
  title:['巴西迎来丰收，家庭消费却只增长了 1.3%','Brazil saw a bumper crop. Household spending grew just 1.3%.'],
  thesis:['2025 年大豆和玉米产量创纪录，农牧业增长超过一成。全国居民消费增幅却只有 1.3%。粮食产量、农户收入和城市家庭的消费能力之间，有几道不能跳过的环节。','Record soy and maize harvests helped lift agriculture by double digits in 2025. Household spending nationally grew only 1.3%. A bigger crop does not pass automatically into farm income or shoppers’ budgets.'],
  chart:{caption:['丰收和家庭消费之间的距离','Harvests and household demand'],unit:'%',source:1,
    rows:[[['农牧业','Agriculture'],11.7],[['服务业','Services'],1.8],[['工业','Industry'],1.4],[['家庭消费','Household spending'],1.3]],
    note:['2025 年实际同比增速。前三项属生产端，末项属支出端，不相加。','Annual volume growth in 2025. Production sectors and household spending are separate measures.']},
  sections:[
    {title:['收成增加，谁真正多挣了钱？','Who keeps the gains from a bigger crop?'],
      body:['巴西统计局记录的玉米和大豆产量分别增长 23.6% 和 14.6%。农户到手的收入还要经过销售价格、运输和投入成本这几关。运输和仓储企业可能先接到更多订单，城市餐馆要等到家庭愿意增加开支。','Maize output rose 23.6% and soybeans 14.6%. Farm income also depends on sale prices, freight and input costs. Storage and freight providers may see orders first, while a restaurant depends on households spending more.'],
      reasoning:['农牧业增速最快，并不意味着它对 GDP 增长的贡献一定最大。各行业体量不同。全国消费数据也不能单独证明某个城市的消费强弱。','The fastest-growing sector need not contribute most to GDP growth. Sector weights matter. National household spending cannot establish any particular city’s experience.'],refs:[1]},
    {title:['下一季的反弹，已经扩散到工厂了吗？','Did the rebound reach factories?'],
      body:['2026 年第一季度，经季节调整，农牧业比上季度增长 2.0%，工业增长 1.0%，服务业增长 0.5%，家庭消费增长 1.0%。这一次，农场以外也出现了环比扩张。','In Q1 2026 seasonally adjusted output rose 2.0% in agriculture, 1.0% in industry and 0.5% in services from Q4. Household spending grew 1.0%. Expansion reached beyond farms in that quarter.'],
      reasoning:['季度反弹可以是低基数后的修复。要判断增长能否接续，要看下一轮收成平淡时，工业、服务业和家庭消费还能否独立增长。','Quarterly growth can reflect a rebound from a weak base. The test comes when the next harvest is ordinary and other sectors must sustain momentum.'],refs:[2]}
  ],
  test:['若农业增速回落，服务业和家庭消费仍能扩张，增长就更有持续性。若零售转弱而仓储运输仍旺，应优先检查农产品价格和居民实际收入。','Growth looks more durable if services and consumption keep rising after farm growth cools. If retail weakens while freight stays strong, check farm prices and real household incomes.'],
  sources:[
    [['巴西 IBGE · 2025 年国民账户','IBGE · 2025 national accounts'],'https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/45968-pib-cresce-2-3-em-2025-e-fecha-o-ano-em-r-12-7-trilhoes'],
    [['巴西 IBGE · 2026 年第一季度','IBGE · Q1 2026 GDP'],'https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/46917-pib-cresce-1-1-no-primeiro-trimestre-de-2026']
  ]
}

const mexico:Issue={
  period:['2024 年末至 2026 年第三季度','Late 2024 to Q3 2026'],
  title:['失业率不到 3%，非正规就业却占过半','Under 3% unemployed, yet most work is informal. How can both be true?'],
  thesis:['在墨西哥，有工作和有保障是两道问题。2026 年第三季度失业率为 2.9%，但每 100 名有工作的人中，约 55 人从事非正规就业。失业率对一份工作提供什么样的保障几乎没有解释力。','In Mexico, 2.9% of the labour force was unemployed in Q3 2026. Yet about 55 out of every 100 people working had informal employment. A low jobless rate tells us little about the protections attached to those jobs.'],
  chart:{caption:['每百名就业者中有多少人处于非正规就业？','Informal employment per 100 workers'],unit:'%',source:2,
    rows:[[['2025 年第三季度','Q3 2025'],55.4],[['2026 年第三季度','Q3 2026'],55]],
    note:['同季度对照。两期均以就业者为分母。','Same quarter one year apart. Both use the employed population.']},
  sections:[
    {title:['同一就业市场，两种完全不同的分母','Two denominators tell two stories'],
      body:['2024 年末到 2025 年末，失业率大致稳定在 2.5%，同期非正规就业占比却从 54.5% 升至 55.0%。只要从事符合调查定义的工作，就可能被计入就业，即使没有随工作获得相应保障。','From Q4 2024 to Q4 2025 the unemployment rate stayed near 2.5%, while informal work rose from 54.5% to 55.0% of employment. People can meet the survey definition of work without the protections of a formal job.'],
      reasoning:['失业率的分母是劳动力，非正规就业比例的分母是就业者。这两个比例不能相加。受访者是否想多工作几小时，又是另一个问题。','Unemployment uses the labour force, while informality uses employed people. Adding the percentages would be misleading. Whether workers want more hours is a separate question.'],refs:[1]},
    {title:['工作人数增多，工时和保障改善了多少？','More people working, but how much changed?'],
      body:['2026 年第三季度，就业人数同比增加 62.9 万。想多工作且能提供更多工时的就业者占比从 7.2% 降到 6.9%，非正规就业占比也下降 0.4 个百分点。就业数量和两项质量指标方向一致。','Employment rose by 629,000 in the year to Q3 2026. The share able and willing to work more hours fell from 7.2% to 6.9%, while informality fell 0.4 percentage point. Job counts and these two dimensions of work improved together.'],
      reasoning:['占比下降幅度很小，而且就业总人数在增长。不能直接推断非正规就业人数下降，更不能据此判断原来缺少保障的人都转入了正规岗位。','The share fell only slightly as employment grew. That does not establish a fall in the informal headcount or show that existing workers moved into formal jobs.'],refs:[2]}
  ],
  test:['下一步把正规、非正规就业的实际人数和每小时收入分开看。只有新增工作更有保障，且实际时薪改善，家庭抵抗意外支出的能力才更可能增强。','Compare formal and informal headcounts and real hourly earnings. Better coverage together with higher real pay is stronger evidence of resilience to unexpected bills.'],
  sources:[
    [['墨西哥 INEGI · 2025 年第四季度 ENOE','INEGI · ENOE Q4 2025'],'https://en.www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/enoe/enoe2026_02.pdf'],
    [['墨西哥 INEGI · 2026 年第三季度 ENOE','INEGI · ENOE Q3 2026'],'https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/enoe/enoe2026_11.pdf']
  ]
}

const southAfrica:Issue={
  period:['2025 年第四季度至 2026 年第三季度','Q4 2025 to Q3 2026'],
  title:['南非多了十万人就业，失业率怎么还在升？','South Africa added 101,000 workers. Why did unemployment rise?'],
  thesis:['2026 年第三季度，就业人数比上季度增加 10.1 万，劳动力却增加了 19.8 万。实际找到了工作的人在增加，仍在寻找工作的人也在增加。岗位扩张没有跟上劳动力扩张。','In Q3 2026 employment rose by 101,000 from the prior quarter, while the labour force grew by 198,000. More people had jobs, but more were looking too. Employment gains did not absorb the increase in labour supply.'],
  chart:{caption:['新增劳动力去了哪里？','Changes in the labour force'],unit:'k',source:2,
    rows:[[['劳动力净增加','Labour force'],198],[['就业人数变化','Employed'],101],[['失业人数变化','Unemployed'],97]],
    note:['2026 年第三季度环比，千人。后两项相加等于第一项。','Q3 2026 quarterly changes, thousands. The last two rows sum to the first.']},
  sections:[
    {title:['先看一次失业率下降的经历','When a falling rate overstated progress'],
      body:['2025 年第四季度，官方失业率从 31.9% 降到 31.4%。失业人数少了 17.2 万，就业人数却只多了 4.4 万。差额对应劳动力净减少 12.8 万，同期因灰心而停止寻找工作的人增加 23.3 万。','In Q4 2025 unemployment fell from 31.9% to 31.4%. The unemployed count fell by 172,000, yet employment rose by only 44,000. The labour force shrank by 128,000, while discouraged job seekers increased by 233,000.'],
      reasoning:['这些是各组的净变化，无法追踪个人去了哪里。不过可以确定，如果把减少的失业人数全当成找到了工作，就会严重高估岗位吸纳能力。','These are net changes across groups. They cannot trace individual moves, but counting every reduction in unemployment as a job found would greatly overstate employment gains.'],refs:[1]},
    {title:['再看一次有人就业、失业率却上升的季度','When a rising rate obscured new jobs'],
      body:['2026 年第三季度情况反过来。就业增加，失业率仍从 33.6% 升至 33.7%。把有意愿却没有积极求职、或正在求职却暂时无法到岗的人等潜在劳动力也算进去，广义指标 LU3 为 44.0%。','In Q3 2026 the direction reversed. More people worked while unemployment rose from 33.6% to 33.7%. Including the potential labour force, such as available people who did not search, brought the broader LU3 rate to 44.0%.'],
      reasoning:['有人重新开始求职，也可能先推高失业率。该季度灰心求职者仍增加 7 万，不能把新增劳动力都解释成信心恢复。','Renewed job search can initially push unemployment higher. But discouraged job seekers also rose by 70,000, so the labour force increase is not sufficient evidence of returning confidence.'],refs:[2]}
  ],
  test:['把就业人口比和 LU3 放在一起。前者持续上升、后者持续下降，才说明更多人进入工作，且劳动力市场外围的压力也在缓解。','Track the employment-to-population ratio beside LU3. A rising ratio and falling LU3 would indicate both more work and less unmet demand on the margins of the labour force.'],
  sources:[
    [['南非统计局 · 2025 年第四季度 QLFS','Stats SA · QLFS Q4 2025'],'https://www.statssa.gov.za/?PPN=P0211&SCH=74047&page_id=1856'],
    [['南非统计局 · 2026 年第三季度 QLFS','Stats SA · QLFS Q3 2026'],'https://www.statssa.gov.za/?PPN=P0211&SCH=74513&page_id=1856']
  ]
}

export const countryIssues:Partial<Record<string,Issue>>={
  BRA:brazil,CHN:china,DEU:germany,GBR:uk,IND:india,JPN:japan,KOR:korea,MEX:mexico,USA:us,ZAF:southAfrica,
}
