import assert from 'node:assert/strict'
import test from 'node:test'
import { boardRows, boardScale } from '../src/home/boardModel.ts'

test('a common date excludes ambiguous observations, wrong units and wrong frequencies',()=>{
  const metric='cpi_inflation',period='2024-01-01'
  const point={period,vintage:'2025-03-10',provider:'world_bank',code:'FP.CPI.TOTL.ZG',value:1}
  const item=(iso,points,update={})=>({iso,name:iso,cards:[{indicator_id:metric,points,
    latest:{period,source:{system:point.provider,code:point.code},unit:'percent_per_year',frequency:'annual',...update}}]})
  const {rows}=boardRows([item('USA',[point]),item('CHN',[point,{...point,value:2}]),
    item('DEU',[point],{frequency:'monthly'}),item('KOR',[point],{unit:'index'}),
    item('IND',[{...point,provider:'other'}]),item('GBR',[])],metric,'10Y',period,'high',s=>s,true)
  const scale=boardScale(rows,'IND')
  assert.equal(rows[0].economy.iso,'USA')
  assert.deepEqual(rows.filter(r=>r.incompatible).map(r=>r.economy.iso),['CHN','DEU','IND','KOR'])
  assert.ok(rows.slice(1).every(r=>r.value===(r.incompatible?null:undefined)&&!r.card))
  assert.equal(scale.n,1)
  assert.equal(scale.base,undefined)
  assert.equal(scale.rank('USA'),null)
})
