import test from 'node:test'
import assert from 'node:assert/strict'
import {recoveryQuery,recoveryRows} from '../src/workspace/recovery.ts'

const options={country:'USA',base:2019,from:2021,growth:true,prices:true}
function annual(year,gdp,jobs,prices){
  return [
    ['gdp_real_level','constant_local_currency',gdp],
    ['unemployment_rate','percent',jobs],
    ['cpi_inflation','percent_per_year',prices],
  ].map(([indicator_id,unit,value])=>({indicator_id,unit,value,source:'example',vintage:'v1',period:year+'-01-01',frequency:'annual'}))
}
const observations=[...annual(2019,100,6,2),...annual(2020,90,10,1),
  ...annual(2021,110,7,4),...annual(2023,120,5,null),...annual(2024,125,null,0)]

test('recovery uses comparable levels, percentage points and exact calendar years',()=>{
  const {end,rows}=recoveryRows(observations,options)
  assert.equal(end,2023)
  assert.deepEqual(rows.map(r=>r.year),[2019,2021,2022,2023])
  assert.ok(Math.abs(rows.at(-1).gdp-20)<1e-10)
  assert.equal(rows.at(-1).jobs,-1)
  assert.equal(rows.at(-1).inflation,null)
  assert.equal(rows[2].gdp,null)
  const explicit=recoveryRows(observations,{...options,through:2024})
  assert.equal(explicit.end,2024)
  assert.equal(explicit.rows.at(-1).jobs,null)
  assert.equal(explicit.rows.at(-1).inflation,0)
})

test('a missing base, missing window or incompatible endpoints do not produce invented figures',()=>{
  assert.equal(recoveryRows(observations,{...options,base:2018}).error,'base')
  assert.equal(recoveryRows(observations,{...options,from:2025}).error,'window')
  for(const bad of [{vintage:'v2'},{source:'other'},{unit:'percent'},{frequency:'quarterly'},{value:0}]){
    const data=observations.map(r=>r.indicator_id==='gdp_real_level'&&r.period==='2023-01-01'?{...r,...bad}:r)
    assert.equal(recoveryRows(data,{...options,through:2023}).rows.at(-1).gdp,null)
  }
})

test('recovery requests contain only the selected economy and series',()=>{
  const query=new URL(recoveryQuery({...options,growth:false,prices:false}),'http://localhost')
  assert.equal(query.pathname,'/api/country')
  assert.equal(query.searchParams.get('country'),'USA')
  assert.equal(query.searchParams.get('indicators'),'gdp_real_level,unemployment_rate')
})
