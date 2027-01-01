import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion,presetPlan,studyHref,laborHref,laborRoute} from '../src/research/studyPlan.ts'

test('Chinese prompts and manual presets send identical applied settings',()=>{
  for(const [text,key,x,y,ty,mode,annual] of [
    ['美国失业率与通胀是什么关系？','phillips','unemployment_rate','cpi_inflation','level','time_series',''],
    ['美国增长放缓时失业率如何变化？','okun','gdp_real_growth','unemployment_rate','pp_change','time_series',''],
    ['美国利率与通胀是否同向？','policy_rate','policy_rate','cpi_inflation','level','time_series','1'],
    ['不同国家的上网率和账户拥有率有关吗？','financial_inclusion','internet_users_pct','account_ownership_pct','level','cross_section',''],
  ]){
    const parsed=parseQuestion(text)
    assert.equal(parsed.topic,key)
    const query = new URLSearchParams(studyHref(parsed.country||'USA',presetPlan(parsed.topic)))
    assert.equal(query.get('country'),'USA')
    assert.deepEqual(JSON.parse(query.get('opt_study')),{x,y,ty,mode,annual,lag:'0',tx:'level'})
    assert.equal(query.has('range'),false)
  }
})
test('a slope unit and omitted year stay separate from applied Y dates',()=>{
  const ask=q=>parseQuestion(q,2026)
  const plan={topic:'okun',country:'USA',period:{from:'1992',through:'2024'}}
  const prompt='美国实际 GDP 增速每提高 1 个百分点，失业率一年会下降多少个百分点？'
  const dated='1992 至 2024 年，'+prompt
  for(const q of [dated,dated.replace(' 1 ','一'),
    'Between 1992 and 2024, how does US unemployment change for each one percentage point increase in real GDP growth?']){
    assert.deepEqual(ask(q),plan,q)
  }
  assert.deepEqual(ask(prompt+'去掉 2020 年还成立吗？'),{topic:'okun',country:'USA',omitYear:'2020'})
  assert.deepEqual(ask('For every 1 percentage point increase in US real GDP growth, by how many percentage points does unemployment fall in a year? Excluding 2020?'),
    {topic:'okun',country:'USA',omitYear:'2020'})
  const checked=ask(dated+'去掉 2020 年还成立吗？')
  assert.deepEqual(checked,{...plan,omitYear:'2020'})
  assert.deepEqual(presetPlan(checked.topic,checked.period),presetPlan('okun',plan.period))
  for(const q of [dated.replace(' 1 ','0.5'),dated.replace('1 个百分点','1%'),dated.replace('失业率','青年失业率'),
    dated+'去掉 2020 年和 2021 年',dated.replace('1992','2025'),dated+'另取 2008 年',dated.replace('下降','导致下降')]){
    assert.ok(ask(q).error,q)
  }
})
test('read-only source checks preserve the economy, quarter and exclusions',()=>{
  const ask=q=>parseQuestion(q,2026)
  for(const q of ['美国2025年第四季度实际GDP是多少？','US real GDP level in 2025 Q4']){
    assert.deepEqual(ask(q).mismatch?.lookup,{metric:'gdp_real_level_usa',country:'USA',period:'2025-10-01'},q)
  }
  for(const q of ['中国最近国际政策利率是多少？','Latest international policy rate in China']){
    assert.deepEqual(ask(q).mismatch?.lookup,{metric:'policy_rate_international',country:'CHN'},q)
  }
  for(const q of ['中国2025年第四季度实际GDP','美国2025年第四季度实际GDP环比增速','美国不要青年失业率，只看总体','美国2025年核心CPI和总体CPI']){
    const result=ask(q)
    assert.ok(result.error&&!result.mismatch?.lookup&&!result.mismatch?.alternative,q)
  }
})
test('missing country requires a selection and unsupported questions stay unresolved',()=>{
  assert.equal(parseQuestion('失业率和通胀有关吗？').country,'')
  for(const text of ['预测明天的利率','证明加息导致失业','美国和中国失业率与通胀','美国国债利率与通胀','美国失业率与核心通胀','中国利率与通胀','中国青年失业率与通胀和总体失业率','美国青年失业率与核心通胀','不同国家失业率与通胀','中国2020至2023年青年与总体失业率'])assert.ok(parseQuestion(text).error,text)
})
test('labor never routes to a regression and never runs a saved draft or malformed URL',()=>{
  for(const q of ['中国2025年青年失业率和总体失业率各是多少？','China’s overall and youth unemployment rates in 2025']){
    assert.deepEqual(parseQuestion(q,2026),{topic:'labor',country:'CHN',year:'2025'},q)
  }
  assert.deepEqual(parseQuestion('中国2022至2023年总体失业率下降，青年也下降了吗？'),{topic:'labor',country:'CHN',year:'2023'})
  const restore=url=>laborRoute(new URLSearchParams(url),['CHN','USA'])
  const applied=laborHref('CHN','2023',true)
  assert.equal(restore(applied).confirmed,true)
  assert.equal(restore(laborHref('CHN','2023',false)).confirmed,false)
  for(const url of [applied+'&country=USA',applied+'&draftYear=2024',applied.replace('CHN','ZZZ'),applied.replace('2023','20'),applied.replace('Method=1','Method=2')])assert.equal(restore(url).confirmed,false)
})

test('spoken recovery questions suggest an editable comparison, not a regression',()=>{
  for(const text of ['美国在2020年后经济恢复的好吗?','美国经济在 ２０２０ 年之后恢复得咋样？','美国疫情后缓过劲来了吗','美国走出低谷了吗，2020年以后？']){
    assert.deepEqual(parseQuestion(text),{topic:'recovery',country:'USA',period:{from:'2021'}},text)
  }
  assert.deepEqual(parseQuestion('中国自2020年以来经济复苏情况如何？'),{topic:'recovery',country:'CHN',period:{from:'2020'}})
  assert.equal(parseQuestion('经济有没有好转？').country,'')
})

test('everyday questions map to measures even without the names of indicators',()=>{
  for(const [text,metrics] of [
    ['美国上班容易了吗，东西还涨得快吗？',['unemployment_rate','cpi_inflation']],
    ['这几年大家的饭碗还保得住吗',['unemployment_rate']],
    ['现在刚毕业的人工作好找吗？',['youth_unemployment_rate']],
    ['同样100块钱去超市买到的东西是不是少了？',['cpi_inflation']],
    ['大家的日子比以前好过了吗',['unemployment_rate','cpi_inflation','gdp_real_growth']],
    ['越来越多的人能上网和用手机付款了吗',['internet_users_pct','digital_payments_made_pct']],
    ['现在还有多少人不上学也不工作',['neet_rate']],
    ['韩国最近读大学的人多不多？',['tertiary_enrollment']],
    ['日本经济是不是踩了刹车？',['gdp_real_growth']],
    ['美国现在借钱便宜吗？',['policy_rate']],
  ]){
    const plan=parseQuestion(text,2026)
    assert.equal(plan.topic,'indicators',text)
    assert.deepEqual(plan.metrics,metrics,text)
  }
})

test('time expressions preserve both boundaries for draft and applied studies',()=>{
  for(const [text,period] of [
    ['自2020年起',{from:'2020'}],['2020年后',{from:'2021'}],
    ['2020 年至 2024 年',{from:'2020',through:'2024'}],['2020–2024',{from:'2020',through:'2024'}],
    ['过去五年',{from:'2021',through:'2025'}],['最近3年',{from:'2023',through:'2025'}],
  ]){
    const result=parseQuestion('美国'+text+'GDP增长和失业率有什么关系？',2026)
    assert.equal(result.topic,'okun')
    assert.deepEqual(result.period,period)
    const applied=presetPlan(result.topic,result.period)
    assert.equal(applied.start,period.from+'-01-01')
    assert.equal(applied.end,period.through?period.through+'-12-31':undefined)
  }
  assert.deepEqual(parseQuestion('去年美国工作机会多了吗',2026).period,{from:'2025',through:'2025'})
})

test('unknowns, unavailable data, dates and scope cannot silently become a different study',()=>{
  for(const [text,reason] of [
    ['美国2024年到2020年工作难找吗','period'],['美国2020年后2023年经济恢复了吗','period'],
    ['2200年后经济恢复了吗','period'],['美国房价恢复了吗','coverage'],['美国工资涨了没','coverage'],
    ['美国和中国谁走出了低谷','country'],['预测未来工作好找吗','scope'],['美国的手机怎么恢复出厂设置','unsupported'],
    ['美国2020年后工作好找是降息导致的吗','scope'],['加拿大经济恢复了吗','country'],
  ])assert.equal(parseQuestion(text).error,reason,text)
  assert.deepEqual(parseQuestion('日本2020年后这个情况怎么样？').clarify,{country:'JPN',period:{from:'2021'}})
  const partial=parseQuestion('中国人这几年涨的工资赶得上物价吗？',2026)
  assert.equal(partial.missingIncome,true)
  assert.deepEqual(partial.metrics,['cpi_inflation'])
})

test('the supplemental population is ages 15 and above',()=>{
  for(const q of ['中国 2024 年劳动参与率（15 岁及以上）','China LFPR ages 15+ in 2024']){
    assert.deepEqual(parseQuestion(q,2026),{topic:'shares',share:'p',country:'CHN',period:{from:'2024',through:'2024'}},q)
  }
  assert.equal(parseQuestion('中国 15–24 岁劳动力参与率',2026).error,'population')
})

test('supplementary annual ratios preserve economy, years and denominator',()=>{
  const ask=q=>parseQuestion(q,2026)
  assert.deepEqual(ask('中国就业人口占比'),{topic:'shares',share:'e',country:'CHN'})
  assert.deepEqual(ask('US labor force participation'),{topic:'shares',share:'p',country:'USA'})
  assert.equal(ask('日本劳动参与率和失业率').share,'check')
  assert.equal(ask('美国就业率').error,'denominator')
  for(const q of ['青年劳动力参与率','中国女性劳动参与率','UK monthly employment-to-population ratio','美国就业人口占比人数'])assert.equal(ask(q).error,'population',q)
  for(const q of ['中国 2024 年劳动参与率是多少？','What was China’s labour force participation rate in 2024?','CHN 2024 SL.TLF.CACT.ZS']){
    assert.deepEqual(ask(q),{topic:'shares',share:'p',country:'CHN',period:{from:'2024',through:'2024'}},q)
  }
  assert.equal(ask('中国2024年SL.EMP.TOTL.SP.ZS').share,'e')
  assert.deepEqual(ask('中国2023–2024 年失业率下降，就说明更多人找到工作了吗？'),
    {topic:'shares',share:'check',country:'CHN',period:{from:'2023',through:'2024'}})
})

test('exact definitions and the ordered country list take precedence over similar measures',()=>{
  const ask=q=>parseQuestion(q,2026)
  for(const [q,fragment,alternative] of [
    ['中国名义GDP增速','名义 GDP 增速','gdp_real_growth'],
    ['中国城镇调查失业率是多少','城镇调查失业率','unemployment_rate'],
    ['中国核心CPI','核心通胀'],['中国2023年5月CPI','频率'],
  ]){
    const plan=ask(q)
    assert.ok(plan.error,q)
    assert.equal(plan.topic,undefined,q)
    assert.ok(plan.mismatch.label[0].includes(fragment),q)
    assert.equal(plan.mismatch.alternative?.metrics[0],alternative,q)
  }
  for(const [q,missing] of [
    ['2023年美国和瑞士的失业率','瑞士'],['瑞士与美国2023年失业率','瑞士'],
    ['美国和加拿大2023年失业率','加拿大'],['阿根廷和美国2023年失业率','阿根廷'],
  ]){
    const {known,label,period,alternative}=ask(q).mismatch
    assert.deepEqual(known,['USA'])
    assert.ok(label[0].includes(missing))
    assert.deepEqual(period,{from:'2023',through:'2023'})
    assert.deepEqual(alternative.metrics,['unemployment_rate'])
    assert.equal(alternative.country,'USA')
  }
  for(const q of ['美国和美国的通胀','中日美的失业率','中国美国和日本失业率','美国与火星失业率','火星和美国失业率','中美洲的失业率'])assert.equal(ask(q).error,'country',q)
  for(const q of ['美国2023 CPI','2023年美国CPI','美国 2023 年 CPI'])assert.deepEqual(ask(q),ask('美国2023年CPI'))
  for(const q of ['美国2023年失业率是多少','英国2027年失业率是多少'])assert.equal(ask(q).topic,'indicators')
  assert.equal(ask('英国2027年失业率是多少').period.from,'2027')
  assert.equal(ask('日本和德国2020年至2027年失业率').error,'future')
  assert.equal(ask('日本和德国2024到2012年的失业率').error,'period')
})
