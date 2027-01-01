import test from 'node:test'
import assert from 'node:assert/strict'
import {parseQuestion} from '../src/research/studyPlan.ts'
import {readAnnual,writeAnnual,completeYears,latestShared,sharedCount,sharedLabel,passQuestion,takeQuestion} from '../src/research/annualQuestion.ts'
import {annualHeadline} from '../src/comparison/annualHeadline.ts'
import {rateEvidence,auditRows} from '../src/research/annualGap.ts'
import {series} from '../src/shared/model.ts'
import {metricHref,readSavedFilter} from '../src/workspace/deskModel.ts'

test('optional end points, alternative goals and explicit conflicts',()=>{
  for(const [q,goal] of [
    ['中国和日本最近十年通胀率谁有更多年更高','count'],
    ['CHN和JPN 2016–2025 CPI 涨幅 较高年份数','count'],
    ['中国和日本过去十年通胀率差距如何变化','distance'],
    ['What was the CPI gap between Japan and China in the last ten years?','distance'],
    ['Which country had higher inflation in more years, China or Japan over the last ten years?','count'],
    ['中国和日本过去十年通胀率末年谁高','last'],
    ['Which had higher CPI inflation in the final year, China or Japan?','last'],
    ['Compare CPI trends in China and Japan over the past ten years','trend'],
  ])assert.equal(parseQuestion(q,2026).intent,goal,q)
  assert.ok(parseQuestion('中国和日本过去十年通胀率的变化趋势和平均值谁高',2026).error)
  assert.ok(parseQuestion('中国和日本过去十年通胀率谁高').error)
  assert.deepEqual(completeYears(2027,10),{from:'2017',through:'2026'})
  assert.equal(completeYears(NaN,10),undefined)
})
test('calendar selections keep their requested count across matched windows, including holes',()=>{
  for(const n of [1,5,10,12,99]){
    const p=completeYears(2026,n),q={timeMode:'calendar',intent:'mean'}
    assert.equal(sharedCount(q,p),n)
    const members=Array.from({length:n},(_,i)=>String(2025-n+i*2))
    const url=new URLSearchParams({cmp_from:members[0],cmp_through:members.at(-1)})
    writeAnnual(url,{...q,timeMode:'matched',members})
    assert.equal(sharedCount(readAnnual(url)),n)
  }
  assert.equal(sharedLabel(false,1,1),'Latest 1 shared year')
  assert.equal(readAnnual(new URLSearchParams('cmp_from=2025&cmp_through=2025&mp_v=1&mp_time=matched&mp_years=2025')).intent,'mean')
  assert.equal(sharedLabel(true,5,4),'最近 5 个共同年 (n=4)')
  assert.equal(sharedLabel(false,5,5),'Latest 5 shared years')
  assert.equal(sharedCount({timeMode:'fixed'},{from:'2021',through:'2025'}),10)
})
test('only the exact pending navigation can consume a private question after bubbling',async()=>{
  passQuestion('?public','private')
  await Promise.resolve()
  assert.equal(takeQuestion('?other'),undefined)
  assert.equal(takeQuestion('?public'),'private')
  assert.equal(takeQuestion('?public'),undefined)
})
test('new single series calendar, old endpoint rule, matched holes and saved years',()=>{
  const card=(end,skip)=>({indicator_id:'unemployment_rate',latest:{frequency:'annual',period:end+'-01-01',source:{system:'wb',code:'u'}},
    points:Array.from({length:16},(_,i)=>({period:(end-i)+'-01-01',value:end-i===skip?null:0,provider:'wb',code:'u'}))})
  const a=card(2025),b=card(2024,2020)
  const order=['USA','CHN']
  assert.equal(series(a,'10Y').length,11)
  assert.equal(series({...b,calendar:'2016-2025'},'10Y').length,9)
  assert.equal(series({...a,calendar:'2016-2025'},'10Y').length,10)
  const members=latestShared({retrieved:'2026-01-01',economies:order.map((iso,i)=>({iso,cards:[i?b:a]}))},order,'unemployment_rate')
  assert.equal(members.length,10)
  assert.equal(members[0],'2014')
  assert.ok(!members.includes('2020')&&!members.includes('2025'))
  const q={intent:'count',timeMode:'matched',members},p=new URLSearchParams('cmp_from=2014&cmp_through=2024')
  writeAnnual(p,q)
  assert.deepEqual(readAnnual(p),q)
  for(const extra of ['&mp_future=1','&mp_years=2014','&mp_goal=trend','&range=10Y','&from=2015','&opt_calendar=1990-1999']){
    assert.equal(readAnnual(new URLSearchParams(p+extra)),null,extra)
  }
  const sample={country:'CHN',metric:'unemployment_rate',range:'10Y',opt_calendar:'2016-2025'}
  assert.deepEqual(readSavedFilter(Object.fromEntries(new URLSearchParams(metricHref(sample)))),sample)
  assert.equal(readSavedFilter({...sample,opt_calendar:'2015-2025'}),null)
})
test('the denominator, gap and exclusions survive exports, no silent backfill or false lead',()=>{
  const countries=['USA','CHN'],periods=['2023','2024','2025']
  function fact(a,b,q={}){
    return rateEvidence({periods,countries,frequency:'annual',raw_unit:'percent',
      cells:[a,b].map(row=>row.map(value=>({value,source:'World Bank SL.UEM.TOTL.ZS'})))},
      countries,'unemployment_rate',{batch_id:'synthetic',retrieved:'2026-01-01'},{from:'2023',through:'2025'},q)
  }
  const story=e=>annualHeadline(e,countries,'Unemployment',false)
  const gap=fact([0,null,4],[.1,3,3],{intent:'trend'})
  assert.equal(gap.total.n,2)
  assert.equal(gap.move,null)
  assert.match(story(gap).text,/Missing years/)
  const [keys,...rows]=auditRows([['year'],...periods.map(y=>[y])],0,gap)
  assert.equal(rows[1][keys.indexOf('excluded_iso')],'USA')
  assert.equal(rows[0][keys.indexOf('signed_gap_pp')],-.1)
  assert.equal(rows[0][keys.indexOf('absolute_gap_pp')],.1)
  assert.equal(rows[1][keys.indexOf('matched_n')],2)
  assert.equal(fact([0,null,4],[.1,3,3],{timeMode:'matched',members:periods}).reason,'period')
  assert.equal(fact([0,null,null],[null,0,0]).reason,'empty')
  assert.equal(story(fact([0,null,null],[0,1,2],{intent:'mean'})).primary,'last')
  assert.match(story(fact([0,0,0],[.001,.001,.001],{intent:'mean'})).title,/nearly tied/)
  assert.match(story(fact([0,1,0],[0,0,1],{intent:'mean'})).title,/Tied/)
})

test('per-100 surveys keep their denominator and never invent pp or intermediate years',async()=>{
  const {surveyAudit}=await import('../src/research/annualGap.ts')
  const countries=['CHN','USA'],q={intent:'count',timeMode:'matched',members:['2020','2022']}
  const m={countries,frequency:'annual',raw_unit:'per_100_people',periods:['2020','2021','2022'],
    cells:[[4,2,3],[3,null,4]].map(row=>row.map(value=>({value,source:'test'})))}
  const f=surveyAudit(m,countries,{from:'2020',through:'2022'},q)
  const [keys,values]=auditRows([['period'],['2020']],0,f)
  assert.equal(values[keys.indexOf('matched_n')],2)
  assert.equal(values[keys.indexOf('signed_gap_per100')],1)
  assert.ok(!keys.includes('signed_gap_pp'))
  m.cells[1][1].value=3
  assert.equal(surveyAudit(m,countries,'All',q),undefined)
})
