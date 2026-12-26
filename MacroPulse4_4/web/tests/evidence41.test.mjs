import test from 'node:test'
import assert from 'node:assert/strict'
import { groups } from '../src/shared/features.ts'
import { rateEvidence } from '../src/research/annualGap.ts'

const stamp={batch_id:'one',revision:null,retrieved:'2026-12-22'}
const cell=value=>({value,source:'World Bank SL.UEM.TOTL.ZS',vintage:'2026-09-10'})
const matrix={frequency:'annual',raw_unit:'percent',countries:['A','B'],
  periods:['2025','2022','2024','2022','2026'],
  cells:[[3,0,2,0,1],[1,1,1,1,null]].map(r=>r.map(cell))}
const select=(d,order=['A','B'])=>rateEvidence(d,order,'unemployment_rate',stamp,'10Y')
test('browser features depend on evidence and are disabled without a browser',()=>{
  assert.deepEqual(groups(false,'ABC'),{A:false,B:false,C:false})
  assert.deepEqual(groups(true,'ABC'),{A:true,B:true,C:true})
  assert.equal(groups(true,'BC').B,false)
  assert.equal(groups(true,'AC').C,true)
})
test('intersection preserves zero, sorts, deduplicates and discloses absent observations',()=>{
  const a=select(matrix)
  assert.deepEqual(a.rows.map(x=>[x.year,x.gap]),[['2022',-1],['2024',1],['2025',2]])
  assert.deepEqual(a.missing,['2023','2026'])
  assert.equal(a.stamp.locked,false)
  assert.equal(a.total.last,'2025')
  assert.deepEqual(select({...matrix,countries:['B','A'],cells:matrix.cells.toReversed()},['B','A']).rows.map(x=>x.year),a.rows.map(x=>x.year))
})
test('incompatible definitions, ambiguous periods, nonfinite readings and empty joins stop inference',()=>{
  const vary=(i,props)=>{const m=structuredClone(matrix);Object.assign(m.cells[0][i],props);return m}
  for(const d of [vary(3,{value:1}),vary(0,{source:'World Bank SL.UEM.1524.ZS'}),vary(0,{value:Infinity}),
    {...matrix,raw_unit:'fraction'},{...matrix,frequency:'quarterly'},{...matrix,periods:['2025-Q1',...matrix.periods.slice(1)]}]){
    assert.ok(select(d).reason)
  }
  assert.equal(select({...matrix,cells:[matrix.cells[0],matrix.cells[1].map(()=>cell(null))]}).reason,'empty')
})
