import test from 'node:test'
import assert from 'node:assert/strict'
import {selectFactor,factorNotice} from '../src/research/factors/factorNotice.ts'

const snapshot={batch_id:'real',retrieved:'2026-01-02T00:00:00Z',cached:false,economies:
  ['USA','JPN'].map(iso=>({iso,cards:['unemployment_rate','gdp_real_growth','cpi_inflation'].map(indicator_id=>
    ({indicator_id,latest:{frequency:'annual',period:'2024-01-01'}}))}))}
const run=(country,end)=>({country,id:'growth-jobs-1-'+country+'-2023-'+end,start:2023,end,
  retrieved:snapshot.retrieved,revision:null,batch_id:'real',schema:'mp-factors-1',
  rows:[2023,2024].filter(year=>year<=end).map(year=>({year,unemployment:4,previous:3,delta:1,growth:4,lag_growth:3,inflation:2}))})
const history=country=>({id:run(country,2023).id,original:{run:run(country,2023),savedAt:'2025-01-02T00:00:00Z',note:null},reviews:[]})

test('one unread study at a time, reusing checks across desk and home, with stable IDs under wording changes',async()=>{
  const histories=[history('USA'),history('JPN')]
  const signal=new AbortController().signal
  let requests=0
  globalThis.fetch=async path=>{
    requests++
    const p=new URL(path,'http://localhost').searchParams
    return Response.json(run(p.get('country'),Number(p.get('end'))))
  }
  const first=await selectFactor(histories,snapshot,signal)
  assert.equal(first.history.id,histories[0].id)
  const second=await selectFactor(histories,snapshot,signal,new Set([first.notice.key]))
  assert.equal(second.history.id,histories[1].id)
  assert.equal(requests,4)
  const changed=structuredClone(first.check)
  changed.extension.question='Different wording'
  changed.extension.batch_id='refresh'
  assert.equal(factorNotice(first.history.id,changed).key,first.notice.key)
  changed.extension.rows[1].inflation=3
  assert.notEqual(factorNotice(first.history.id,changed).key,first.notice.key)
})
test('failed and unchanged checks remain distinct',async()=>{
  const history24=history('USA')
  history24.original.run=run('USA',2024)
  const signal=new AbortController().signal
  const failed=await selectFactor([history24],{...snapshot,cached:true},signal)
  assert.equal(failed.check,null)
  globalThis.fetch=async()=>Response.json(run('USA',2024))
  const same=await selectFactor([history24],snapshot,signal)
  assert.equal(same.notice,null)
  assert.equal(same.check.available,2024)
})
