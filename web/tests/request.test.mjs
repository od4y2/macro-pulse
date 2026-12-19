import test from "node:test"
import assert from "node:assert/strict"
import {request} from "../src/request.ts"
test("abort, reverse order, version mismatch and explicit local intent",async t=>{
  const pending=[]
  t.mock.method(globalThis,'fetch',(path,options)=>new Promise(resolve=>pending.push({path,options,resolve})))
  const values=[]
  const send=path=>request(path,'batch_id',v=>values.push(v),e=>values.push(e))
  const first=send('/api/overview?metric=policy_rate')
  first()
  assert.ok(pending[0].options.signal.aborted)
  send('/api/overview?metric=cpi_inflation')
  pending[1].resolve(Response.json("CPI"))
  pending[0].resolve(Response.json("stale"))
  await new Promise(setImmediate)
  assert.deepEqual(values,['CPI'])
  send('/api/briefing?country=USA')
  assert.equal(pending[2].options.method,'POST')
  assert.equal(pending[2].options.headers['X-MacroPulse-Batch'],'batch_id')
  pending[2].resolve(Response.json({error:'expired'},{status:409}))
  await new Promise(setImmediate)
  assert.deepEqual(values,['CPI','expired'])
})
