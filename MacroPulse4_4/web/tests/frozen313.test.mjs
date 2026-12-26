import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {quickAction} from '../src/app/lookup.ts'
const {numeric,fixtures}=JSON.parse(readFileSync(new URL('./mp313.json',import.meta.url),'utf8'))
const sum=values=>values.reduce((a,b)=>a+b,0)
const mean=values=>sum(values)/values.length
const close=(actual,expected,tolerance=1e-10)=>assert.ok(Math.abs(actual-expected)<=tolerance,actual+' versus '+expected)
function correlation(rows){
  const x=rows.map(row=>row[1]),y=rows.map(row=>row[2])
  const dx=x.map(value=>value-mean(x)),dy=y.map(value=>value-mean(y))
  const inner=(a,b)=>sum(a.map((v,i)=>v*b[i]))
  return inner(dx,dy)/Math.sqrt(inner(dx,dx)*inner(dy,dy))
}

for(const spec of numeric.slice(0,2))test(spec.id+' independently recompute every annual window from raw pairs',()=>{
  for(const c of spec.checks){
    const rows=fixtures.china.rows.filter(([year])=>year>=c.start&&year<=c.end&&!c.exclude.includes(year))
    assert.equal(rows.length,c.n)
    close(correlation(rows),c.r,spec.absTolerance)
  }
})
test('N03 verify all ten leave-one-country-out results',()=>{
  const spec=numeric[2],{rows}=fixtures.cross2024
  assert.equal(rows.length,spec.n)
  close(correlation(rows),spec.r,spec.absTolerance)
  assert.equal(spec.leaveOneOut.rows.length,spec.n)
  for(const [id,r] of spec.leaveOneOut.rows){
    const selected=rows.filter(([country])=>country!==id)
    assert.equal(selected.length,spec.leaveOneOut.n)
    close(correlation(selected),r,spec.absTolerance)
  }
})
test('N04 use the five observed dates and separate the latest observation',()=>{
  const spec=numeric[3]
  const values=fixtures.china.rows.filter(([t])=>t>=spec.start&&t<=spec.end).map(r=>r[1])
  assert.equal(values.length,spec.n)
  assert.equal(values[0],spec.first)
  assert.equal(values.at(-1),spec.last)
  close(+mean(values).toFixed(2),spec.mean)
  close(+(values.at(-1)-values[0]).toFixed(2),spec.changePP)
  assert.equal(1+values.filter(v=>v>values.at(-1)).length,spec.rankDesc)
  assert.deepEqual(fixtures.china.rows.at(-1).slice(0,2),spec.latestInFullSeries)
})
test('N05 subtract annual rates before display rounding',()=>{
  const {columns,rows}=fixtures.unemployment
  for(const c of numeric[4].checks){
    const values=numeric[4].order.map(iso=>rows.find(r=>r[0]===iso)[columns.indexOf(String(c.year))])
    assert.deepEqual(values,c.values)
    close(values[0]-values[1],c.rawDeltaPP)
    assert.equal((values[0]-values[1]).toFixed(2),c.displayDeltaPP)
  }
})
test('country pair commands follow order and preserve the metric qualifier',()=>{
  const countries=[['USA','United States'],['JPN','Japan'],['CHN','China']].map(([iso,name])=>({iso,name}))
  for(const [raw,first,second] of [['JPN vs CHN CPI','JPN','CHN'],['中美ＣＰＩ','CHN','USA'],['美国与中国的通胀','USA','CHN']]){
    const result=quickAction(raw,countries)
    assert.equal(result.first.iso,first)
    assert.equal(result.second.iso,second)
    assert.equal(result.metric,'cpi_inflation')
  }
  for(const text of ['中国和日本的核心CPI','中美洲','美国日本中国CPI'])assert.equal(quickAction(text,countries),undefined)
})
