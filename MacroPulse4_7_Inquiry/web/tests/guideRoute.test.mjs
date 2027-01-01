import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion} from '../src/research/studyPlan.ts'
import {guideHref,guideRoute} from '../src/research/guideRoute.ts'

const read=href=>guideRoute(new URLSearchParams(href),['USA','CHN','JPN'])
const ask=(question,year=2026)=>parseQuestion(question,year)
const sample=ask('美国2020年至2023年失业率是多少？')
const prefix='?page=research&guide=1&country=USA&plan='

test('economy answers preserve only a distinct pair, compatible measure, dates and optional split',()=>{
  const plan={...ask('美国和日本过去十年通胀率谁高？'),split:'2021'}
  const url=guideHref({...plan,question:'private'})
  assert.equal(url,prefix+'economies&peer=JPN&measure=cpi_inflation&split=2021&mp_v=1&mp_goal=mean&mp_time=calendar&from=2016&through=2025')
  assert.deepEqual(read(url).plan,plan)
  const all=ask('中国和日本失业率谁高？')
  assert.deepEqual(read(guideHref(all)).plan,all)
  for(const invalid of [url.replace('JPN','USA'),url.replace('JPN','XYZ'),url.replace('2021','2016'),
    url.replace('2021','2028'),url.replace('cpi_inflation','gdp_real_level'),url.replace('cpi_inflation','constructor'),
    url.replace('&through=2025',''),url.replace('&from=2016',''),url+'&peer=CHN',url+'&cmp_from=2017',
    url+'&range=5Y',url+'&opt_group=[]',url+'&metric=unemployment_rate',url+'&measures=unemployment_rate'])
    assert.deepEqual(read(invalid),{status:'invalid'},invalid)
})

test('a guide link carries only the final public settings in the selected order',()=>{
  assert.equal(guideHref({...sample,question:'private',batch_id:'private',note:'private'}),prefix+'indicators&measures=unemployment_rate&from=2020&through=2023')
  const plan={...sample,metrics:['gdp_real_growth','cpi_inflation','unemployment_rate','gdp_real_level']}
  const href=guideHref(plan)
  assert.deepEqual(read(href+'&question=private&panel=desk&debug=true'),{status:'valid',plan,href})
  assert.deepEqual(read('?page=research&guide=1&country=USA'),{status:'none'})
  assert.equal(read('?page=research&guide=1&country=USA&pair=gdp_real_growth,cpi_inflation').status,'none')
  for(const prompt of ['美国工资跟得上物价吗？','大家的日子比以前好过了吗','美国现在借钱便宜吗？']){
    const draft={...ask(prompt),country:'USA'}
    const restored=read(guideHref(draft))
    assert.deepEqual(restored.plan,draft)
  }
})

test('fixed relative years survive a year change while open dates remain open',()=>{
  for(const [question,period] of [
    ['日本近五年物价涨得快吗？',{from:'2021',through:'2025'}],
    ['中国过去五年的通胀率是多少？',{from:'2021',through:'2025'}],
    ['美国2020年后工作好找了吗，东西还涨得快吗？',{from:'2021'}],
    ['美国2020年以来失业率是多少？',{from:'2020'}],
  ]){
    const plan=ask(question)
    assert.deepEqual(plan.period,period,question)
    assert.deepEqual(read(guideHref(plan)).plan,plan)
  }
  const q='日本近五年物价涨得快吗？'
  const link=guideHref(ask(q,2026))
  assert.deepEqual(ask(q,2027).period,{from:'2022',through:'2026'})
  assert.deepEqual(read(link).plan.period,{from:'2021',through:'2025'})
  assert.deepEqual(ask('美国最近3年GDP增长和失业率有什么关系？').period,{from:'2023',through:'2025'})
  const endOnly={...sample,period:{from:'',through:'2020'}}
  assert.deepEqual(read(guideHref(endOnly)).plan,endOnly)
})

test('recovery options and supplementary archive windows remain distinct',()=>{
  for(const plan of [
    {...ask('美国在2020年后经济恢复的好吗?'),base:'2019',growth:true,prices:true},
    {topic:'recovery',country:'CHN',period:{from:'2010',through:'2018'},base:'2005',growth:false,prices:false},
    ask('日本现在税收下降了吗'),ask('日本2026年10月税收'),ask('日本2026年4月至10月税收同比'),
    ask('中国2024年政府税收'),ask('美国税收占GDP比重如何'),
  ]){
    const href=guideHref(plan)
    assert.deepEqual(read(href),{status:'valid',plan,href})
  }
})

test('malformed routes never fall back to a different plan or a default country',()=>{
  const valid=guideHref(sample)
  for(const suffix of ['&country=CHN','&from=2022','&plan=reference','&guide=1','&pair=x,y','&topic=labor','&draftYear=2023','&laborYear=2024','&edition=foo','&record=abc','&context=daily','&policy=1','&factors=1','&review=1','&journal=1','&daily=1','&opt_study={}']){
    assert.deepEqual(read(valid+suffix),{status:'invalid'},suffix)
  }
  for(const bad of [valid.replace('USA','XYZ'),valid.replace('country=USA&',''),valid.replace('guide=1','guide=0'),
    valid.replace('2020','200'),valid.replace('2020','2024'),valid.replace('2023','2201')]){
    assert.deepEqual(read(bad),{status:'invalid'})
  }
  for(const bad of [
    'indicators','indicators&measures=','indicators&measures=unemployment_rate,unemployment_rate',
    'indicators&measures=gdp_real_level_usa','indicators&measures=constructor','indicators&measures=x',
    'indicators&measures=cpi_inflation&limitation=unknown','indicators&measures=cpi_inflation&growth=1',
    'indicators&measures=unemployment_rate&limitation=income','indicators&measures=cpi_inflation&from=',
    'indicators&measures=unemployment_rate,cpi_inflation,gdp_real_growth,gdp_real_level,neet_rate',
    'recovery&base=2019&from=2019&growth=1&prices=1','recovery&base=2019&from=2021&growth=true&prices=0',
    'recovery&base=2019&growth=0&prices=1','recovery&base=2019&from=2021&prices=1',
    'reference&subject=revenue&window=month&month=13','reference&subject=revenue&window=monthly',
    'reference&subject=__proto__&window=latest','reference&subject=exports&window=annual&month=4',
    'reference&subject=debt&window=cumulative','reference&subject=incomeTax&window=latest',
  ])assert.deepEqual(read(prefix+bad),{status:'invalid'},bad)
  for(const bad of ['indicators&measures=policy_rate','reference&subject=revenue&window=month&month=0']){
    assert.deepEqual(read(prefix.replace('USA','JPN')+bad),{status:'invalid'})
  }
})

test('coverage counts unique non-null years and excludes monthly rows',async()=>{
  const {annualCoverage}=await import('../src/research/guideCoverage.ts')
  const points=[2020,2022,2023,2023,2024,2025].map(year=>({frequency:'annual',period:year+'-01-01',value:0}))
  points.push({frequency:'annual',period:'2026-01-01',value:null})
  assert.deepEqual(annualCoverage(points,'2022','2026'),{total:5,count:4,missing:['2026']})
  assert.deepEqual(annualCoverage(points,'2021','2025'),{total:5,count:4,missing:['2021']})
  assert.equal(annualCoverage(points,'2020',''),undefined)
  assert.equal(annualCoverage([{...points[0],frequency:'monthly'}],'2020','2021'),undefined)
})
