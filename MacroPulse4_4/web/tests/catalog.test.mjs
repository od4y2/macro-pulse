import test from "node:test"
import assert from "node:assert/strict"
import {compactValue,queryId,dateLabel,metrics,segments,suffix,peers} from "../src/shared/model.ts"
test("all registered keys, levels, quarterly series and incomparable currencies",()=>{
  assert.equal(Object.keys(metrics).length,15)
  assert.equal(suffix('per_100_people'),'')
  assert.equal(suffix('percent_of_gdp'),'%')
  assert.equal(dateLabel('2021-04-01','quarterly'),'2021 Q2')
  const points=['01','04','10'].map(month=>({period:'2021-'+month+'-01',value:1}))
  assert.deepEqual(segments(points,'quarterly').map(s=>s.length),[2,1])
  const card={indicator_id:'gdp_real_level',latest:{period:points[0].period,unit:'constant_local_currency'},points}
  assert.deepEqual(peers([{iso:'USA',cards:[card]},{iso:'CHN',cards:[card]}],card),[])
})
test("small observed values stay distinct from true zero; cache state binds a request",()=>{
  assert.equal(compactValue(.0000638),'0.0000638')
  assert.equal(compactValue(-.000169),'-0.000169')
  assert.equal(compactValue(0),'0.00')
  assert.notEqual(queryId({batch_id:'a',cached:true}),queryId({batch_id:'a',cached:false}))
})
