import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion,comparisonPlan,comparisonHref,comparisonRoute,studyHref} from '../src/research/studyPlan.ts'
import {inspectPair} from '../src/research/paired/pairEligibility.ts'

const parse=text=>parseQuestion(text,2026)
const japan={topic:'comparison',country:'JPN',x:'cpi_inflation',y:'youth_unemployment_rate'}

const annual=id=>({indicator_id:id,latest:{frequency:'annual',unit:'percent'}})
const chinaSeries={iso:'CHN',cards:[annual('cpi_inflation'),{indicator_id:'policy_rate_international',
  latest:{frequency:'monthly',unit:'percent_per_annum'}}]}
const month={provider:'fred',code:'FEDFUNDS',value:0}
const fed={indicator_id:'policy_rate',latest:{frequency:'monthly',unit:'percent_per_annum',
  source:{system:'fred',code:'FEDFUNDS'}},points:[month]}

test('both pair orientations require a verified US monthly series with at least one reading',()=>{
  const plan=comparisonPlan(parse('中国 CPI 与美国政策利率'))
  const check=(card,edits={})=>inspectPair([chinaSeries,{iso:'USA',cards:[card]}],'CHN',{...plan,...edits},'comparison')
  assert.equal(check(fed).rates,true)
  assert.equal(check(fed,{annual:''}).issue,'frequency')
  for(const card of [
    {...fed,latest:{...fed.latest,unit:'index'}},
    {...fed,latest:{...fed.latest,frequency:'quarterly'}},
    {...fed,latest:{...fed.latest,source:{system:'bis',code:'FEDFUNDS'}}},
    {...fed,points:[]},{...fed,points:[{...month,value:null}]},
    {...fed,points:[month,{...month,provider:'bis'}]},
  ]){
    assert.equal(check(card).issue,'source')
    const reverse=inspectPair([chinaSeries,{iso:'USA',cards:[card]}],'USA',
      {...plan,x:plan.y,y:plan.x,yCountry:'CHN'},'comparison')
    assert.equal(reverse.issue,'source')
  }
  assert.equal(check(fed,{yCountry:'CHN'}).issue,'second')
  assert.equal(check(fed,{yCountry:'USA',x:'policy_rate',y:'cpi_inflation'}).issue,'source')
})

test('a restored yearly change cannot silently become levels on two monthly rates',()=>{
  const plan={x:'policy_rate_international',y:'policy_rate',yCountry:'USA',tx:'pp_change',ty:'pp_change'}
  const check=changes=>inspectPair([chinaSeries,{iso:'USA',cards:[fed]}],'CHN',{...plan,...changes},'comparison')
  assert.equal(check({}).issue,'yearly')
  assert.equal(check({tx:'level',ty:'level'}).issue,undefined)
  assert.equal(check({x:'cpi_inflation',annual:'1'}).issue,undefined)
  // The preset editor describes its transform as one step, not one year.
  const local=inspectPair([{iso:'USA',cards:[fed]}],'USA',
    {x:'policy_rate',y:'policy_rate',tx:'level',ty:'pp_change'},'policy_rate')
  assert.equal(local.issue,undefined)
})

test('cross section preflight uses only checked peers and blocks inconsistent units or dates',()=>{
  const economies=[chinaSeries,{iso:'JPN',cards:[annual('unemployment_rate')]},{iso:'MEX',cards:[
    {indicator_id:'gdp_real_level',latest:{frequency:'annual',unit:'constant_local_currency'}},
    {indicator_id:'mobile_subscriptions_per100',latest:{frequency:'annual',unit:'per100'}},
  ]}]
  const check=edits=>inspectPair(economies,'CHN',
    {mode:'cross_section',x:'cpi_inflation',y:'unemployment_rate',...edits},'financial_inclusion').issue
  assert.equal(check({}),undefined)
  assert.equal(check({peers:'CHN'}),'peers')
  assert.equal(check({peers:'JPN,MEX'}),'unavailable')
  assert.equal(check({y:'gdp_real_level'}),'currency')
  assert.equal(check({x:'mobile_subscriptions_per100',tx:'pp_change'}),'units')
  assert.equal(check({start:'2025-01-01',end:'2024-12-31'}),'order')
})

test('each economy owns one explicit measure, regardless of language or word order',()=>{
  const china={topic:'comparison',country:'CHN',x:'cpi_inflation',yCountry:'USA',y:'policy_rate',annual:true}
  for(const q of ['中国的cpi和美国的policy rate','中国CPI与美国政策利率有什么关系？',
    '中国的通胀率和美国的联邦基金有效利率是否同步？','China CPI vs. US policy rate',
    'Is inflation in China correlated with the policy rate in the United States?',
    'Chinese CPI and the U.S. federal funds rate','中国CPI 美国政策利率','中国CPI与美国政策利率的相关系数']){
    assert.deepEqual(parse(q),china,q)
  }
  const reverse={...china,country:'USA',x:china.y,yCountry:'CHN',y:china.x,period:{from:'2016',through:'2025'}}
  assert.deepEqual(parse("Compare the US policy rate with China’s CPI over the past ten years"),reverse)
  assert.deepEqual(parse('过去十年美国政策利率与中国通胀的关系'),reverse)
  assert.deepEqual(parse('2012至2020年日本的青年失业率和德国的 GDP 增速'),{
    topic:'comparison',country:'JPN',x:'youth_unemployment_rate',yCountry:'DEU',y:'gdp_real_growth',
    period:{from:'2012',through:'2020'},
  })
  assert.deepEqual(parse('日本CPI和日本青年失业率'),japan)
  assert.deepEqual(parse('中国GDP增长和美国失业率'),{
    topic:'comparison',country:'CHN',x:'gdp_real_growth',yCountry:'USA',y:'unemployment_rate',
  })
  assert.deepEqual(parse('日本账户拥有率和韩国上网率有关系吗？'),{
    topic:'comparison',country:'JPN',x:'account_ownership_pct',yCountry:'KOR',y:'internet_users_pct',
  })
  assert.equal(parse('中国通胀和美国通胀').topic,'economies')
  for(const q of ['中美CPI和失业率','中国CPI和美国失业率和GDP增速','美国CPI和中国政策利率',
    '日本核心通胀和美国政策利率','日本月度CPI和美国利率','中国CPI和美国国债利率',
    '中国CPI和瑞士的政策利率','美国失业率与日本通胀和中国CPI','中国CPI和美国利率2025到2018年',
    '中国的CPI和美国的利率2030年','美国政策利率导致中国CPI上涨吗'])assert.ok(parse(q).error,q)
})

test('the second economy survives both handoffs, invalid pair links stay unresolved',()=>{
  const draft=parse('2011-2020年中国CPI和美国政策利率')
  const plan=comparisonPlan(draft)
  assert.equal(plan.yCountry,'USA')
  assert.equal(plan.annual,'1')
  const href=comparisonHref('CHN',plan)
  const restored=link=>comparisonRoute(new URLSearchParams(link),['CHN','USA'])
  assert.deepEqual(restored(href),draft)
  assert.deepEqual(JSON.parse(new URLSearchParams(studyHref('CHN',plan)).get('opt_study')),plan)
  for(const url of [href+'&yCountry=USA',...['CHN','XYZ',''].map(c=>href.replace('USA',c))])assert.equal(restored(url),null)
})

test('reopen a comparison as a validated draft with the same bounds and method',()=>{
  const restored=url=>comparisonRoute(new URLSearchParams(url),['USA','JPN'])
  const draft={...japan,period:{from:'2001',through:'2019'},changes:true}
  const url=comparisonHref(draft.country,comparisonPlan(draft))
  assert.deepEqual(restored(url),draft)
  assert.deepEqual(restored('?page=research&guide=1&country=JPN&pair=cpi_inflation,youth_unemployment_rate'),japan)
  for(const link of [url+'&country=USA',url+'&pairChanges=1',url.replace('2019','1999'),url.replace(japan.y,japan.x),
    url.replace('JPN','XYZ'),url.replace(japan.x,'constructor'),url.replace(japan.x,'not_an_indicator')]){
    assert.equal(restored(link),null)
  }
})

test('a relationship preserves both clauses, including the age group and word order',()=>{
  for(const text of [
    '日本商品价格上升速度和青年失业率的关系',
    '日本商品价格增长速度与青年失业率之间有什么联系？',
    '日本的物价涨得越快，年轻人就越难找工作吗？',
    '日本东西越来越贵的时候，年轻人找工作会更难吗',
    '日本物价和 15–24 岁失业率同期对比',
    '日本 CPI 与应届毕业生就业有关系吗？',
    '日本商品涨幅和青年失业率',
    '日本通货膨胀与青年失业率的关系',
  ])assert.deepEqual(parse(text),japan,text)
  assert.deepEqual(parse('日本青年失业率和商品价格上涨速度之间有什么关系？'),{...japan,x:japan.y,y:japan.x})
  assert.deepEqual(parse('美国青年失业率与通胀'),{...japan,country:'USA',x:japan.y,y:japan.x})
  assert.deepEqual(parse('年轻人找工作难和东西越来越贵有关吗'),{...japan,country:'',x:japan.y,y:japan.x})
})

test('other pairs and incomplete comparisons do not default to headline unemployment',()=>{
  assert.deepEqual(parse('德国经济增速与青年失业率的关系'),{...japan,country:'DEU',x:'gdp_real_growth'})
  assert.deepEqual(parse('日本上网率和青年失业率相关吗'),{...japan,x:'internet_users_pct'})
  assert.deepEqual(parse('日本青年失业率跟什么有关'),{...japan,x:japan.y,y:''})
  assert.deepEqual(parse('日本商品价格上升速度').metrics,['cpi_inflation'])
  assert.deepEqual(parse('日本青年失业率').metrics,['youth_unemployment_rate'])
  assert.equal(parse('日本总体失业率和通胀的关系').topic,'phillips')
  for(const text of ['日本核心通胀与青年失业率','日本出厂价格和青年失业率的关系','日本大宗商品价格上升速度和青年失业率的关系',
    '日本只看商品不含服务的物价涨幅和青年失业率的关系','日本房价上涨和青年失业率的关系',
    '日本物价上涨导致青年失业了吗','美国与日本的青年失业率和物价','日本月度通胀和青年失业率的关系'])assert.ok(parse(text).error,text)
})

test('same-year plans preserve inclusive bounds and do not transform a rate twice',()=>{
  for(const [wording,bounds] of [
    ['1998年到2019年',{start:'1998-01-01',end:'2019-12-31'}],
    ['2020 年后',{start:'2021-01-01'}],['自2020年以来',{start:'2020-01-01'}],
    ['最近十年',{start:'2016-01-01',end:'2025-12-31'}],['',{}],
  ]){
    const q='日本'+wording+'商品价格上升速度和青年失业率的关系'
    const parsed=parse(q)
    assert.equal(parsed.topic,'comparison',q)
    const plan=comparisonPlan(parsed)
    assert.deepEqual(plan,{mode:'time_series',x:japan.x,y:japan.y,tx:'level',ty:'level',lag:'0',annual:'',...bounds})
    const restored=new URLSearchParams(studyHref(parsed.country,plan))
    assert.equal(restored.get('country'),'JPN')
    assert.deepEqual(JSON.parse(restored.get('opt_study')),plan)
    assert.equal(restored.has('range'),false)
    assert.equal(decodeURIComponent(restored.toString()).includes('青年'),false)
  }
})
