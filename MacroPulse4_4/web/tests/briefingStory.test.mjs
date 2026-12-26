import assert from 'node:assert/strict'
import {test} from 'node:test'
import {auditReadings,monthlyUpdate,snapshotReadings} from '../src/briefing/briefingEvidence.ts'
import {briefingStory} from '../src/briefing/briefingStory.ts'

function card(key,values,end=2025){
  const points=values.map((value,i)=>({
    period:(end-values.length+1+i)+'-01-01',value,provider:'world_bank',code:key,evidence_label:'real',
  }))
  return {
    indicator_id:key,points,
    latest:{...points.at(-1),source:{system:'world_bank',code:key},frequency:'annual',
      unit:['gdp_real_growth','cpi_inflation'].includes(key)?'percent_per_year':'percent'},
    change:points.length>1?{prior_period:points.at(-2).period}:null,
  }
}
const growth=()=>card('gdp_real_growth',[2,8,3,5.41600334492955,4.95830378788091,4.95994886240992])
const prices=()=>card('cpi_inflation',[2.4,.98,1.97,.23,.22,.06])
const jobs=()=>card('unemployment_rate',[5,4.55,4.98,4.67,4.59,4.615])
const youth=()=>card('youth_unemployment_rate',[12.65,12.404,14.673,15.562,15.044,15.795])
const brief=(cards,focus=[],zh=true)=>briefingStory(snapshotReadings(cards),focus,zh)

test('combines output, prices and youth unemployment, deriving spreads before rounding',()=>{
  const cards=[growth(),prices(),jobs(),youth()]
  const local=brief(cards)
  assert.match(local.title,/平稳/)
  assert.match(local.summary,/六年最低/)
  assert.match(local.angles[0].observation,/11.18 个百分点，比上年扩大了 0.73/)
  assert.match(local.angles[0].observation,/2020 年以来最大/)
  assert.match(local.angles[0].method,/青年劳动力/)
  const reordered=brief(cards,['cpi_inflation','gdp_real_growth','youth_unemployment_rate'])
  assert.deepEqual(reordered.angles.map(a=>a.label),['生活成本','企业经营','就业'])
  assert.match(reordered.angles[0].observation,/100.06/)
  assert.match(reordered.angles[1].observation,/16.13%.*0.51%/)
  assert.equal(reordered.summary,local.summary)
  assert.doesNotMatch(JSON.stringify(brief(cards,[],false)),/[\u4e00-\u9fff]/)
})

test('a falling growth rate is not a contraction and a lower inflation rate need not mean lower prices',()=>{
  const g=card('gdp_real_growth',[5,2])
  const c=card('cpi_inflation',[4,3])
  assert.match(brief([g,c]).title,/增长放缓/)
  assert.match(brief([g,c]).angles[0].observation,/103 元/)
  assert.match(brief([g,card('cpi_inflation',[2,-1])]).angles[0].observation,/99 元/)
  assert.match(brief([card('gdp_real_growth',[1,-2]),c]).title,/收缩/)
  assert.match(brief([card('gdp_real_growth',[-1,2]),c]).title,/恢复增长/)
})

test('older prices and NEET data stay outside the annual comparison',()=>{
  const report=brief([growth(),jobs(),youth(),card('cpi_inflation',[2.95],2024),card('neet_rate',[12],2000)])
  assert.equal(report.chart.other.key,'unemployment_rate')
  assert.match(report.gap,/2024/)
  assert.doesNotMatch(report.summary,/物价|2.95/)
  assert.equal(report.angles.length,1)
  assert.equal(brief([growth(),card('cpi_inflation',[2.95],2024)]),null)
})

test('exclude synthetic, wrong frequency, missing source and incompatible units',()=>{
  for(const patch of [{evidence_label:'mock'},{frequency:'monthly'},{unit:'index'},{source:null},{value:NaN}]){
    const c=prices()
    Object.assign(c.latest,patch)
    assert.equal(brief([growth(),c]),null)
  }
  const c=prices()
  c.points.at(-3).evidence_label='mock'
  const r=brief([growth(),c])
  assert.equal(r.chart.pairs.length,2)
  assert.doesNotMatch(r.summary,/六年/)
  assert.equal(r.angles.length,1)
  const y=youth()
  y.points=[]
  assert.doesNotMatch(brief([growth(),jobs(),y]).angles[0].observation,/扩大|缩小|以来最大/)
})

test('a verified comparison needs adjacent observations, a common source and a matching difference',()=>{
  const base={indicator_id:'gdp_real_growth',country_iso3:'CHN',source_system:'world_bank',source_code:'GDP',
    unit:'percent_per_year',frequency:'annual',evidence_label:'real'}
  const now={...base,observation_id:'b',value:3,period:'2025-01-01'}
  const report={country:'CHN',claims:[
    {indicator:base.indicator_id,period:now.period,observation_ids:['b'],claim_id:'level'},
    {indicator:base.indicator_id,period:now.period,observation_ids:['a','b'],difference:'-2',claim_id:'change'},
  ]}
  function read(patch){
    return auditReadings({...report,observations:[now,{...base,observation_id:'a',period:'2024-01-01',value:5,...patch}]}).gdp_real_growth
  }
  assert.equal(read({}).claim,'change')
  assert.equal(read({}).prior,5)
  for(const patch of [{value:4},{country_iso3:'USA'},{period:'2023-01-01'},{source_code:'other'},{evidence_label:'mock'}]){
    assert.equal(read(patch).claim,'level')
    assert.equal(read(patch).prior,undefined)
  }
})

test('newer monthly policy rates stand apart, old, synthetic and future rates stay out',()=>{
  const key='policy_rate_international'
  const latest={frequency:'monthly',unit:'percent_per_annum',source:{system:'bis',code:'WS_CBPOL'},
    period:'2026-11-01',value:3,evidence_label:'real'}
  const update=patch=>monthlyUpdate(2025,{retrieved:'2026-12-02',cards:[{indicator_id:key,latest:{...latest,...patch}}]})
  assert.equal(update({}).value,3)
  for(const patch of [{period:'1998-12-01'},{period:'2026-05-01'},{period:'2027-01-01'},{evidence_label:'mock'}])
    assert.equal(update(patch),null)
})

test('opposite employment trends take priority, without inferring the direction from levels',()=>{
  const u=card('unemployment_rate',[3,2.8])
  const y=card('youth_unemployment_rate',[6,6.4])
  assert.match(brief([growth(),u,y]).title,/总体失业率回落，青年失业率却上升/)
  y.points=[]
  assert.doesNotMatch(brief([growth(),u,y]).title,/青年失业率却上升/)
})
