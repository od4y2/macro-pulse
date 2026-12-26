import test from 'node:test'
import assert from 'node:assert/strict'
import {rateEvidence} from '../src/research/annualGap.ts'
import {appendFinding,readFindings,findingKey} from '../src/workspace/findingJournal.ts'
import {reopen} from '../src/workspace/findingEvidence.ts'

const order=['CHN','USA']
const data=rateEvidence({countries:order,raw_unit:'percent',frequency:'annual',periods:['2025'],
  cells:[4.615,4.198].map(value=>[{value,source:'World Bank SL.UEM.TOTL.ZS',vintage:'2026'}])},
  order,'unemployment_rate',{batch_id:'first',revision:null,retrieved:'2026-12-22'},'10Y')
const draft={evidence:{kind:'gap',data},view:'private note',condition:'private change',track:true}
test('a committed finding is independent of mutable inputs and never modifies the v1 journal',async()=>{
  const legacy='macropulse.personal.judgments.v1'
  const storage=new Map([[legacy,'opaque legacy history']])
  globalThis.localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)}
  assert.equal(readFindings().length,0)
  const input=structuredClone(draft)
  assert(await appendFinding(input))
  input.evidence.data.rows[0].a=22
  const first=readFindings()[0].versions[0]
  assert.equal(first.evidence.data.rows[0].a,4.615)
  assert.doesNotMatch(reopen(first.evidence),/private/)
  assert.equal(storage.get(legacy),'opaque legacy history')
  storage.set(findingKey,'broken history')
  assert.equal(readFindings(),null)
  assert.equal(await appendFinding(draft),false)
  assert.equal(storage.get(findingKey),'broken history')
})

test('a reviewed version cannot overwrite an intervening edit or its original evidence',async()=>{
  const map=new Map()
  globalThis.localStorage={getItem:k=>map.get(k)??null,setItem:(k,v)=>map.set(k,v)}
  const original=structuredClone(draft)
  original.evidence.data.rows[0].a=4.615
  assert(await appendFinding(original))
  const entry=readFindings()[0]
  const revise={entry,action:'revise',event:'edition/both'}
  assert(await appendFinding({...original,view:'new interpretation'},revise))
  assert.equal(await appendFinding(original,revise),false)
  const [one,two]=readFindings()[0].versions
  assert.equal(one.view,original.view)
  assert.equal(two.view,'new interpretation')
  assert.equal(two.evidence.data.latest.distance,.417)
})
