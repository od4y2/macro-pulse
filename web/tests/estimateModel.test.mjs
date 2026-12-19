import test from 'node:test'
import assert from 'node:assert/strict'
import {fittedPreview,interval,thirds} from '../src/estimateModel.ts'

test('zero at a bound counts, and tiny positive bounds keep their sign',()=>{
  const row={n:8,ci_low:0,ci_high:1,slope:0.5}
  assert.equal(interval(row).includesZero,true)
  assert.equal(interval({...row,ci_low:0.00001}).includesZero,false)
  assert.equal(interval({...row,ci_low:-1,slope:-0.5,ci_high:0}).includesZero,true)
  for(const patch of [{n:2},{ci_high:null},{ci_low:NaN},{slope:null}])assert.equal(interval({...row,...patch}),null)
})

test('equal groups are based on the actual year of Y with at least three distinct years per group',()=>{
  const points=years=>years.map(year=>({y_period:year+'-01-01'}))
  assert.equal(thirds(points(Array.from({length:24},(_,i)=>2000+i))),'2000-2007,2008-2015,2016-2023')
  assert.equal(thirds(points([2008,2000,2001,2002,2007,2009,2015,2020,2021,2022])),'2000-2006,2007-2019,2020-2022')
  assert.equal(thirds(points([2001,2001,2002,2003,2004,2005,2006,2007,2008])),'')
})

test('each fitted line uses its own pairs and the unrounded slope',()=>{
  const points=[1,2,3,4,5].map(n=>({x_value:n,y_value:9-n,y_period:'200'+n+'-01-01'}))
  const prior=points.slice(1,4).map(p=>({...p,y_value:p.x_value*0.684+1}))
  const study={points,downloads:{'hac.json':JSON.stringify({samples:[
    {sample_id:'main',rows:points},{sample_id:'prior',rows:prior},
  ]})}}
  const period={first:2002,last:2004,n:3,slope:-1,ci_low:-2,ci_high:0}
  const segment=fittedPreview(study,period)
  assert.deepEqual(segment.points,points.slice(1,4))
  assert.equal(segment.y1,7)
  assert.equal(segment.y2,5)
  const lag={lag:1,method:'hac',sample_id:'prior',n:3,slope:0.684,ci_low:0,ci_high:1}
  const fitted=fittedPreview(study,lag)
  assert.deepEqual(fitted.points,prior)
  assert.ok(Math.abs(fitted.y2-fitted.y1-2*lag.slope)<1e-10)
  assert.equal(fittedPreview(study,{...lag,sample_id:'other'}),null)
  assert.equal(fittedPreview(study,{...period,n:4}),null)
})
