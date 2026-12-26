import assert from 'node:assert/strict'
import test from 'node:test'
import {matrixBrief} from '../src/comparison/matrixBrief.ts'
import {comparisonCoverage,differences} from '../src/comparison/comparisonModel.ts'
import {readingText,seriesBrief} from '../src/shared/seriesBrief.ts'
import {jobsTitle} from '../src/home/jobsTitle.ts'

const stamp=p=>p.slice(0,4)
function make(rows){
  const periods=rows[0].map((_,i)=>String(2010+i)+'-01-01')
  const cells=rows.map(row=>row.map(value=>({value,source:'survey',indexed:null})))
  return {periods,cells,countries:rows.map((_,i)=>['甲','乙','丙'][i]),bars:[],frequency:'annual',raw_unit:'percent'}
}
function describe(d,metric='internet_users_pct',mode='Trend',zh=true){
  return matrixBrief(d,mode,metric,d.countries,stamp,zh)
}

test('shared endpoints ignore unmatched future readings, retain the units and distinguish surveys from annual data',()=>{
  const d=make([[40,null,80,85],[95,null,96,null]])
  const story=describe(d)
  assert.match(story.title,/收窄过半.*乙/)
  assert.equal(story.span,'2010 – 2012')
  assert.match(story.note,/2012.*互联网/)
  assert.doesNotMatch(story.note,/利率/)
  assert.deepEqual(story,describe(d,'internet_users_pct','Heatmap'))
  assert.match(describe(d,'account_ownership_pct').note,/调查/)
  assert.match(describe(d,'mobile_subscriptions_per100').text,/户\/百人/)
  assert.match(describe(d,'health_expenditure_pct_gdp').note,/GDP/)
  assert.match(describe(d,'tertiary_enrollment').note,/年龄/)
  const reversed={...d,countries:[...d.countries].reverse(),cells:[...d.cells].reverse()}
  assert.deepEqual(describe(reversed),story)
})

test('the common-period interpretation uses the chosen bars and no observations beyond them',()=>{
  const d=make([[20,25,90],[75,65,30]])
  d.bars=d.countries.map((country,i)=>({country,value:d.cells[i][1].value,period:d.periods[1]}))
  const selected=describe(d,'internet_users_pct','Common period')
  assert.equal(selected.span,'2010 – 2011')
  assert.match(selected.text,/55.*40/)
  d.cells[0][2].value=0
  assert.deepEqual(describe(d,'internet_users_pct','Common period'),selected)
  d.bars[0].value=999
  assert.equal(describe(d,'internet_users_pct','Common period'),null)
  d.bars[0].value=25
  d.bars[1].period=d.periods[0]
  assert.equal(describe(d,'internet_users_pct','Common period'),null)
  d.frequency='monthly'
  d.bars=d.countries.map((country,i)=>({country,value:3+i,period:'2010'}))
  assert.match(describe(d,'policy_rate_international','Common period').text,/12 个月/)
})

test('index is relative to each economy’s own base and cannot rank economic size',()=>{
  const d=make([[1000,1100,1200],[10,11,14]])
  assert.equal(describe(d,'gdp_real_level'),null)
  Object.assign(d,{eligible:true,base:d.periods[0],bases:d.periods,cross_currency:true})
  d.cells.forEach(row=>row.forEach(c=>{c.indexed=c.value/row[0].value*100}))
  assert.equal(comparisonCoverage({...d,common:[]},'Indexed',false,true).count,3)
  const s=describe(d,'gdp_real_level')
  assert.match(s.title,/乙.*增幅/)
  assert.match(s.text,/20%.*40%/)
  assert.doesNotMatch(s.text,/1000|1200|百分点/)
  assert.match(s.note,/经济体量/)
  d.base=d.periods[2]
  assert.equal(describe(d,'gdp_real_level'),null)
  d.cells.forEach(row=>row.forEach(c=>{c.indexed=c.value/row[2].value*100}))
  assert.match(describe(d,'gdp_real_level').note,/回看/)
  d.eligible=false
  assert.equal(describe(d,'gdp_real_level'),null)
})

test('one common year dates the gap and periods without overlap never promise a wider window',()=>{
  const d=make([Array(36).fill(null),Array(36).fill(null)])
  d.periods=d.periods.map((_,i)=>String(1990+i)+'-01-01')
  d.countries=['中国','韩国']
  d.cells[0][10].value=12.688
  d.cells[1][10].value=11.587
  d.cells[1][12].value=0
  assert.equal(describe(d,'neet_rate').title,'仅 2000 年可比，中国高 1.10 个百分点')
  assert.equal(comparisonCoverage(d,'Heatmap',false,true).label,'列示 36 年 · 1 个共同年')
  const m=make([[1,null],[null,0]])
  Object.assign(m,{countries:['Germany','the United States'],frequency:'monthly',periods:['1998-12-01','2026-11-01']})
  const story=describe(m,'policy_rate_international','Trend',false)
  assert.match(story.title,/no matched period/)
  assert.match(story.text,/Germany.*1998.*United States.*2026/)
  assert.doesNotMatch(story.text,/widen|longer/i)
  assert.equal(comparisonCoverage(m,'Trend',false,false).count,0)
  m.countries=['DEU','USA']
  m.cells[0][0].value=null
  assert.match(describe(m,'policy_rate').title,/仅覆盖美国/)
})

test('monthly lines keep zeroes and ignore a previous annual mean selection',()=>{
  const m=make([[0,2],[1,3]])
  Object.assign(m,{frequency:'monthly',common:[],periods:['2024-01-01','2024-02-01']})
  assert.match(comparisonCoverage(m,'Common period',true,false).label,/0 shared complete years/)
  assert.match(comparisonCoverage(m,'Trend',true,false).label,/2 shared months/)
})

test('three-economy youth bars identify the exception and preserve the unrounded difference',()=>{
  const d=make([[8.92,9.34],[3.93,3.898],[6.434,6.695]])
  d.countries=['USA','JPN','KOR']
  d.periods=['2024-01-01','2025-01-01']
  d.common=d.periods
  d.cells.flat().forEach(c=>{c.source='World Bank SL.UEM.1524.ZS'})
  d.bars=d.countries.map((country,i)=>({country,period:d.periods[1],value:d.cells[i][1].value}))
  const story=matrixBrief(d,'Common period','youth_unemployment_rate',['the United States','Japan','South Korea'],stamp,false)
  assert.match(story.title,/rose in the United States and South Korea and fell in Japan/)
  assert.match(story.text,/4\.99.*5\.44 pp/)
  assert.match(story.note,/15–24/)
  const delta=differences(d,d.periods[1],'USA','bars')[2].delta
  assert.equal(delta,-2.645)
  assert.equal(readingText(delta),'-2.65')
  assert.match(comparisonCoverage(d,'Common period',false,false).label,/1 value per economy.*2 shared years/)
})

test('more than two economies use all members, including ties and missing coverage',()=>{
  const d=make([[40,60,72],[50,70,75],[45,66,null]])
  const story=describe(d)
  assert.equal(story.span,'2010 – 2011')
  assert.match(story.text,/丙.*21.*10/)
  assert.match(describe(d,'internet_users_pct','Trend',false).text,/moved most/)
  d.cells[2].forEach(c=>{c.value=null})
  assert.equal(describe(d).limited,true)
  assert.match(describe(d).title,/丙/)
  const sparse=describe(make([[1,null],[null,3]]),'neet_rate')
  assert(sparse.limited)
  assert.match(sparse.text,/2010.*2011/)
  assert.doesNotMatch(sparse.title,/扩大|缩小/)
})

test('mixed definitions, duplicate periods, blocked views and an inconsistent source cannot produce a finding',()=>{
  const d=make([[10,20],[0,10]])
  assert.equal(describe({...d,blocked:'unavailable'}),null)
  assert.equal(describe({...d,periods:[d.periods[1],d.periods[1]]}),null)
  assert.equal(describe({...d,adjustments:['adjusted','raw']}).limited,true)
  assert.equal(describe(d,'gdp_real_growth').limited,true)
  d.cells[0][1].source='other'
  assert.equal(describe(d).limited,true)
})

test('distinguish disinflation and slowing growth from falling prices or output, including short windows',()=>{
  const story=(key,values)=>seriesBrief(key,'AAA',values.map((value,i)=>({period:String(2010+i),value})),stamp,true)
  assert.match(story('gdp_real_growth',[6,5,4]).title,/仍在增长.*放缓/)
  assert.match(story('gdp_real_growth',[6,5,5.002]).title,/基本持平.*低于/)
  assert.match(story('cpi_inflation',[4,2,1]).title,/仍在上涨/)
  assert.match(story('cpi_inflation',[4,2,-1]).title,/转为下降/)
  const prices=[{period:'2015',value:1.43},{period:'2024',value:.22},{period:'2025',value:.0595646916565402}]
  const cpi=zh=>seriesBrief('cpi_inflation','CHN',prices,stamp,zh)
  assert.match(cpi(true).text,/2024.*2025.*0\.22%.*0\.06%.*下降 0\.16 个百分点.*2015/)
  assert.match(cpi(false).text,/0\.22% in 2024.*0\.06% in 2025.*fell by 0\.16 pp.*2015/)
  prices[1].period='2023'
  assert.doesNotMatch(JSON.stringify(cpi(true)),/上年|仍在|同比/)
  assert.doesNotMatch(JSON.stringify(cpi(false)),/year over year|kept rising|previous year/)
  assert.match(story('gdp_real_level_usa',[10,12]).text,/20%/)
  assert(story('neet_rate',[4]).limited)
  assert.equal(story('policy_rate',[]),null)
  assert.equal(story('policy_rate',[NaN]),null)
})

test('jobs summary follows both directions and does not assume a youth deterioration',()=>{
  const title=(headline,youth)=>jobsTitle({headline,youth,gap:youth-headline},true)
  assert.match(title(-.3,.8),/总体.*下降.*青年.*上升/)
  assert.match(title(.2,-.1),/总体.*上升.*青年.*下降/)
  assert.match(title(.3,.7),/上升.*青年变化更大/)
  assert.match(title(-1,-.5),/下降.*总体变化更大/)
  assert.match(title(0,.5),/总体.*持平.*青年.*上升/)
})
