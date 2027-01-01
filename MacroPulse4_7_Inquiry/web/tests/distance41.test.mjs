import test from 'node:test'
import assert from 'node:assert/strict'
import { rateEvidence } from '../src/research/annualGap.ts'

function find(a,b=a.map(()=>0),years=a.map((_,i)=>String(2001+i))){
  const countries=['AAA','BBB']
  return rateEvidence({countries,frequency:'annual',raw_unit:'percent',periods:years,
    cells:[a,b].map(row=>row.map(value=>({value,source:'World Bank SL.UEM.TOTL.ZS'})))},
    countries,'unemployment_rate',{batch_id:'a',revision:null,retrieved:'test'},'All')
}
test('rank changes have priority regardless of a wider or unchanged distance',()=>{
  for(const last of [-1,-2]){
    const a=find([1,last]),b=find([0,0],[1,last])
    assert.equal(a.headline,'cross')
    assert.equal(a.move.delta,-last-1)
    assert.equal(b.move.delta,a.move.delta)
    assert.equal(a.latest.gap,-b.latest.gap)
    assert.equal(a.sensitivity,null)
  }
})
test('distance streaks require adjacent changes, including the latest',()=>{
  const a=find([1.330,1.032,.568,.417])
  assert.equal(a.streak.steps,3)
  assert.equal(a.move.delta,-.151)
  assert.equal(a.move.before.distance,.568)
  assert.equal(a.headline,'run')
  assert.equal(find([6,5,5,4]).streak.steps,1)
  assert.equal(find([6,5,null,4,3]).streak.steps,1)
  assert.equal(find([6,null,3]).move,null)
  assert.equal(find([6,4,2],[1,1,null]).latest.year,'2002')
  assert.equal(find([0]).headline,'level')
  assert.equal(find([.10000001,.1]).move.delta,-1e-8)
  assert.equal(find([3,4],[0,2]).headline,'together')
  assert.equal(find([3,4],[1,2]).move.delta,0)
})
test('deleting matched years distinguishes a tie from a reversal',()=>{
  assert.deepEqual(find([1,2,3]).sensitivity.flips,[])
  assert.deepEqual(find([1,-1,2]).sensitivity.zeros,['2003'])
  assert.deepEqual(find([1,-2,3]).sensitivity.flips,['2003'])
  assert.equal(find([0,0,0]).sensitivity.crosses,false)
  assert.equal(find([-1,0,1]).sensitivity.crosses,true)
})

import { annualTable, summarizeYears } from '../src/research/annualGap.ts'
import { executiveSummary } from '../src/comparison/executiveSummary.ts'

test('signed annual means, a change of order, absolute distance and split counts answer distinct questions',()=>{
  const years=['2019','2020','2021','2022','2023','2024']
  const a=[9,3,null,5,6,2],b=years.map(()=>5)
  for(const sign of [1,-1]){
    const e=sign===1?find(a,b,years):find(b,a,years)
    assert.deepEqual([e.total.n,e.total.gap,e.total.tied,e.move.before.gap,e.latest.gap,e.move.delta],[5,0,1,sign,-3*sign,2])
    assert.deepEqual(e.missing,['2021'])
    assert.equal(e.rows.reduce((s,r)=>s+r.distance,0)/e.total.n,2)
    assert.equal(e.streak.steps,2)
    const left=summarizeYears(e.rows.filter(r=>r.year<'2023'))
    const right=summarizeYears(e.rows.filter(r=>r.year>='2023'))
    assert.deepEqual([left.n,left.gap,right.n,right.gap],[3,sign*2/3,2,-sign])
    const names=sign===1?['A','B']:['B','A']
    const zh=executiveSummary(e,names,'失业率',true),en=executiveSummary(e,names,'Unemployment',false)
    assert.match(zh.title,/B.*超过A.*扩大/)
    assert.match(zh.text,/2024.*B高出 3\.00.*A高出 1\.00.*扩大 2\.00/)
    assert.match(zh.perspective,/均值相同.*逐年/)
    assert.match(en.text,/2024.*B was 3\.00 pp higher.*A was 1\.00 pp higher.*2\.00 pp/)
    assert.match(en.perspective,/averages are equal.*some years/)
  }
})

test('annual rows are unique, ordered and retain single-sided values and unrounded signed gaps',()=>{
  const a=[9.254,4,null,4],b=[4.72,0,5,0],periods=['2024','2021','2023','2021']
  const result=find(a,b,periods)
  const rows=annualTable({periods,cells:[a,b].map(r=>r.map(value=>({value})))},result)
  assert.deepEqual(rows.map(r=>[r.year,...r.cells.map(c=>c?.value),r.gap]),[
    ['2021',4,0,4],['2022',undefined,undefined,undefined],['2023',null,5,undefined],['2024',9.254,4.72,4.534],
  ])
})
