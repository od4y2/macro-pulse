import test from 'node:test'
import assert from 'node:assert/strict'
import { annualHeadline,rankFlips } from '../src/comparison/annualHeadline.ts'
import { rateEvidence } from '../src/research/annualGap.ts'
import { read,topicSeries } from '../src/home/topicModel.ts'
import { card } from './topicFixtures.mjs'

test('only visible mean rank changes are counted, without rewriting archived raw signs',()=>{
  const countries=['DEU','CHN']
  const readMean=(values,baseline=1.253)=>{
    const data={periods:['2012','2013','2014'],countries,frequency:'annual',raw_unit:'percent_per_year',
      cells:[values,values.map(()=>baseline)].map(row=>row.map(value=>({value,vintage:'synthetic',source:'World Bank FP.CPI.TOTL.ZG'})))}
    return rateEvidence(data,countries,'cpi_inflation',{retrieved:'2026-12-22',batch_id:'synthetic'},
      {from:'2012',through:'2014'},{intent:'mean'})
  }
  for(const remaining of [1.252,1.246,1.253,1.2]){
    const sample=readMean([2,remaining,remaining])
    const archived=JSON.stringify(sample)
    const actual=rankFlips(sample)
    assert.deepEqual(actual,remaining===1.2?['2012']:[])
    assert.equal(sample.sensitivity.flips.length,Number(remaining!==1.253))
    assert.equal(annualHeadline(sample,countries,'CPI',false).perspective.includes('Omitting 2012'),remaining===1.2)
    assert.equal(JSON.stringify(sample),archived)
  }
})
test('the frozen catalog may contain independent annual CPI vintages; reject malformed versions and duplicate years',()=>{
  const c=card('cpi_inflation',[[2011,1],[2012,-1],[2013,0],[2014,0]])
  c.points[0].vintage='2026-10-01'
  c.points[2].vintage='2026-19-01'
  const index=()=>topicSeries({cards:[c]},'prices',2014,2011).map(r=>r.b)
  assert.deepEqual(index(),[101,99.99,null,null])
  c.points.push({...c.points[1],value:5})
  assert.deepEqual(index(),[101,null,null,null])
})
test('invalid labour-force shares do not enter annual topic pairs or public discovery',()=>{
  for(const youth of [false,true]){
    const c=card('unemployment_rate',[[2019,-1],[2020,101],[2021,0],[2022,100]])
    if(youth){
      c.indicator_id='youth_unemployment_rate'
      c.latest.source.code='SL.UEM.1524.ZS'
      c.points.forEach(p=>p.code=c.latest.source.code)
    }
    const {period,duplicates}=read(c)
    assert.deepEqual([...period.keys()],[2021,2022])
    assert.deepEqual([...duplicates],[2019,2020])
  }
})

test('legacy near-tie summary explains raw sign changes separately from rank reversals',async()=>{
  const {executiveSummary}=await import('../src/comparison/executiveSummary.ts')
  const countries=['CHN','USA']
  for(const extra of [0,.2]){
    const data={periods:['2015','2016','2017'],countries,frequency:'annual',raw_unit:'percent',
      cells:[[3,5,4.003+extra],[4,4,4]].map(v=>v.map(value=>({value,vintage:'synthetic',source:'World Bank SL.UEM.TOTL.ZS'})))}
    const e=rateEvidence(data,countries,'unemployment_rate',{retrieved:'2026-12-22',batch_id:'synthetic'},'10Y',{})
    assert(e.sensitivity.crosses)
    const summary=zh=>executiveSummary(e,countries,'Unemployment',zh).perspective
    assert.match(summary(true),extra?/排名可能反转/:/无法确认排名反转/)
    assert.match(summary(false),extra?/reverse the ranking/:/no clear reversal/)
  }
})
