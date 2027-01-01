import test from 'node:test'
import assert from 'node:assert/strict'
import {rateEvidence} from '../src/research/annualGap.ts'
import {annualRates} from '../src/shared/evidence.ts'
import {reopen} from '../src/workspace/findingEvidence.ts'
import {appendFinding,readFindings,findingKey} from '../src/workspace/findingJournal.ts'
import {reviewFinding,reviewState,pendingHere} from '../src/workspace/findingReview.ts'
import {groups,inventory,pack,previewTransfer,restoreTransfer} from '../src/workspace/transfer.ts'
import {storageKey} from '../src/workspace/desk.ts'
import {localDesk} from '../src/workspace/deskModel.ts'
import {factorStorageKey,encode} from '../src/research/factors/factorHistory.ts'

const order=['CHN','JPN'],metric='cpi_inflation',[code,unit]=annualRates[metric]
const batch={retrieved:'2027-01-02T12:30:00Z',batch_id:'current',revision:null}
const matrix=rows=>({countries:order,raw_unit:unit,frequency:'annual',periods:rows.map(([y])=>String(y)),
  cells:[1,2].map(i=>rows.map(row=>({value:row[i],source:'World Bank '+code,vintage:'test'})))})
const snapshot=rows=>({...batch,economies:order.map((iso,i)=>({iso,cards:[{indicator_id:metric,
  latest:{source:{system:'world_bank',code},unit,frequency:'annual'},
  points:rows.map(row=>({period:String(row[0]),value:row[i+1],provider:'world_bank',code,vintage:'test'}))}]}))})
const original=Array.from({length:10},(_,i)=>[2016+i,i?0.9:3,1])
const next=[...original,[2026,.9,1]]
function version(rows=original,options={}){
  const data=rateEvidence(matrix(rows),order,metric,batch,{from:String(rows[0][0]),through:String(rows.at(-1)[0])},
    {timeMode:'calendar',intent:options.track?'distance':'mean'})
  return {view:'private interpretation',question:'private input',condition:'private condition',
    track:false,evidence:{kind:'gap',data},...options}
}
function disk(){
  const data=new Map()
  globalThis.localStorage={getItem:key=>data.get(key)??null,setItem:(key,raw)=>data.set(key,raw)}
  return data
}
test('fixed and rolling windows keep distinct denominators, pause on gaps and distinguish near ties',()=>{
  const v=version(original,{rolling:true,rank:true})
  const roll=reviewFinding(v,matrix(next),batch)
  assert(Math.abs(roll.fixed.gap-.11)<1e-9&&Math.abs(roll.rolled.gap+.1)<1e-9)
  assert.deepEqual([roll.switched,roll.delta.triggered,roll.removed,roll.added],[true,true,['2016'],['2026']])
  const steady=reviewFinding({...v,rolling:false},matrix(original),batch)
  assert.deepEqual([steady.kind,steady.rolled,steady.switched],['unchanged',undefined,false])
  const revised=reviewFinding(v,matrix([[2016,1.93,1],...next.slice(1)]),batch)
  assert(Math.abs(revised.fixed.gap-.003)<1e-9)
  assert.equal(revised.beforeRoll.data.rows[0].a,1.93)
  assert.equal(revised.current.data.total.first,'2017')
  const near=reviewFinding({...v,rolling:false},matrix([[2016,1.87,1],...original.slice(1)]),batch)
  assert(!near.switched&&!near.delta.triggered)
  const unfinished=reviewFinding(v,matrix(next),{...batch,retrieved:'2026-12-29'})
  assert.equal(unfinished.rolled.last,'2025')
  assert.equal(unfinished.kind,'unchanged')
  const missing=reviewFinding(v,matrix([...original,[2026,.9,null]]),batch)
  assert(missing.paused&&missing.kind==='waiting'&&!missing.delta.triggered)
  const skipped=reviewFinding(v,matrix([...original,[2027,.9,1]]),batch)
  assert(skipped.paused&&skipped.kind==='gap')
  const filled=reviewFinding(version([[2016,1,2],[2017,1,null],[2018,2,3]]),matrix([[2016,1,2],[2017,88,0],[2018,2,3]]),batch)
  assert.deepEqual([filled.fixed.gap,filled.filled],[-1,['2017']])
  assert.equal(filled.current.data.total.gap,-1)
})
test('strict gap threshold, user action and unrelated batch de-duplication also apply to local reminders',()=>{
  const v={...version([[2025,1.4,1]],{track:true}),id:'base',action:'initial'}
  const changed=[[2025,1.25,1],[2026,1.3,1]]
  const response=matrix(changed)
  const result=reviewFinding(v,response,batch)
  assert.deepEqual([result.delta.baseline,result.delta.next,result.delta.fromBaseline,result.delta.triggered],[.25,.3,.05,true])
  assert.equal(reviewFinding({...v,below:.3},response,batch).delta.triggered,false)
  assert.equal(reviewFinding({...v,below:.3001},response,batch).delta.triggered,true)
  const entry={id:'one',versions:[v]}
  const state=reviewState(entry,result)
  assert(state.pending&&pendingHere(entry,snapshot(changed)))
  assert(!pendingHere(entry,{...snapshot(changed),cached:true}))
  const action={...v,id:'two',action:'maintain',event:state.event}
  entry.versions.push(action)
  const newer=reviewFinding(action,response,{...batch,batch_id:'unrelated'})
  assert.equal(reviewState(entry,newer).pending,false)
  assert(!pendingHere(entry,snapshot(changed)))
  assert(pendingHere(entry,snapshot([[2025,1.26,1],[2026,1.3,1]])))
  action.action='defer'
  assert(pendingHere(entry,snapshot(changed)))
  assert(!pendingHere(entry,snapshot(changed),true))
  assert(pendingHere(entry,snapshot([[2025,1.26,1],[2026,1.3,1]]),true))
  action.action='withdraw'
  assert(!pendingHere(entry,snapshot(changed)))
})
async function fixture(){
  const data=disk()
  const draft=version(original,{rolling:true,rank:true})
  assert(await appendFinding(draft))
  const [entry]=readFindings()
  const r=reviewFinding(entry.versions[0],matrix(next),batch)
  const {event}=reviewState(entry,r)
  assert(await appendFinding({...draft,view:'reconsidered',reviewed:r.current},{entry,action:'maintain',event}))
  assert.doesNotMatch(reopen(draft.evidence),/private/)
  const desk=localDesk(null,['CHN'],[])
  desk.alerts.enabled=['metric:test']
  desk.alerts.observedAt={}
  desk.alerts.states['["event"]']={mode:'read'}
  data.set(storageKey,JSON.stringify({version:1,...desk}))
  const id='growth-jobs-1-CHN-2016-2025'
  data.set(factorStorageKey,encode([{id,original:{run:{id,...batch,schema:'mp-factors-1',country:'CHN',
    start:2016,end:2025,rows:[]},savedAt:batch.retrieved,note:null},reviews:[]}]))
  assert.doesNotMatch(pack([]),/private/)
  assert.deepEqual(inventory(),[1,0,2,1,0,0,0])
  assert.throws(()=>pack(groups,[1,0,1,1,0,0,0]))
  return pack(groups)
}
test('transfer reads back histories, reminder states and factors, protects existing IDs and resumes a failed partition',async()=>{
  const file=await fixture()
  const target=disk()
  const plan=previewTransfer(file)
  assert.equal(target.size,0)
  localStorage.setItem=(k,v)=>{if(k===storageKey)throw Error('quota');target.set(k,v)}
  assert.deepEqual(await restoreTransfer(plan),{done:['findings','factors'],failed:['desk']})
  const before=target.get(findingKey)
  assert.deepEqual(readFindings(),JSON.parse(file).parts.findings)
  assert(!pendingHere(readFindings()[0],snapshot(next)))
  localStorage.setItem=(k,v)=>target.set(k,v)
  assert.deepEqual(await restoreTransfer(previewTransfer(file)),{done:['desk'],failed:[]})
  assert.equal(target.get(findingKey),before)
  assert.deepEqual(JSON.parse(target.get(storageKey)).alerts,JSON.parse(file).parts.desk.alerts)
  assert.deepEqual(previewTransfer(file).map(s=>s.added),[0,0,0])
  const changed=JSON.parse(file)
  changed.parts.findings[0].versions[0].view='collision'
  const conflict=previewTransfer(JSON.stringify(changed))
  assert.equal(conflict[0].conflicts,1)
  assert.deepEqual(await restoreTransfer(conflict),{done:[],failed:[]})
  assert.equal(target.get(findingKey),before)
})
test('unknown versions, damaged evidence, chain, limits, stale plans, failed read-back and disabled storage fail closed',async()=>{
  const file=await fixture()
  const data=disk()
  const plan=previewTransfer(file)
  for(const change of [f=>f.version=4,f=>f.manifest[0]=10001,f=>f.parts.other=[],f=>f.parts.desk.version=9,
    f=>f.parts.desk.research=[{route:'https://invalid.test'}],f=>f.parts.desk.x=JSON.parse('['.repeat(42)+'0'+']'.repeat(42))]){
    const payload=JSON.parse(file)
    change(payload)
    assert.throws(()=>previewTransfer(JSON.stringify(payload)))
  }
  for(const change of [v=>v.parent='unknown',v=>v.evidence.data.rows[1].a=6,v=>v.evidence.data.unit='wrong',
    v=>v.reviewed.data.order.reverse(),v=>v.reviewed.data.intent='last',v=>v.reviewed.data.move.delta=33,
    v=>v.reviewed.data.sensitivity.min=-7,v=>v.evidence=v.reviewed,v=>v.question='unrelated',v=>v.rank=false,
    v=>v.evidence.data.total.gap=13,v=>v.reviewed.data.rows[1].year='1970',v=>v.time='bad date']){
    const payload=JSON.parse(file)
    change(payload.parts.findings[0].versions[1])
    const check=previewTransfer(JSON.stringify(payload))
    assert.equal(check[0].unrecognized,1)
  }
  assert.equal(data.size,0)
  data.set(findingKey,'[]')
  localStorage.setItem=()=>{}
  assert.deepEqual((await restoreTransfer(plan)).failed,['findings','desk','factors'])
  assert.equal(data.get(findingKey),'[]')
  data.set(findingKey,'damaged')
  assert.throws(()=>previewTransfer(file))
  assert.equal(data.get(findingKey),'damaged')
  localStorage.getItem=()=>{throw Error('disabled')}
  assert.deepEqual(inventory(),[null,null,null,null,null,null,null])
  assert.throws(()=>previewTransfer(file))
})

test('4.4 decisions survive restore and a new batch, but not a changed value or a later deferral',async()=>{
  const store=disk()
  const input=version([[2024,1,2],[2025,2,1]],{track:true})
  const base={...input,id:'v1',action:'initial',time:batch.retrieved.replace('Z','.000Z')}
  delete base.question
  delete base.evidence.data.intent
  delete base.evidence.data.timeMode
  const revised=[[2024,1.1,2],[2025,2,1],[2026,4,1]]
  const reviewed=reviewFinding(base,matrix(revised),batch).current
  const ack={...base,id:'v2',action:'maintain',event:'current/both',reviewed}
  store.set(findingKey,JSON.stringify([{id:'old',versions:[base,ack]}]))
  const file=pack(['findings'])
  disk()
  assert.deepEqual(await restoreTransfer(previewTransfer(file)),{done:['findings'],failed:[]})
  const [entry]=readFindings()
  assert(!pendingHere(entry,snapshot(revised)))
  assert(!pendingHere(entry,{...snapshot([...revised,[2027,5,0]]),batch_id:'another'}))
  assert(pendingHere(entry,snapshot([[2024,1.2,2],...revised.slice(1)])))
  const r=reviewFinding(ack,matrix(revised),batch)
  assert(await appendFinding({...input,reviewed},{entry,action:'defer',event:reviewState(entry,r).event}))
  assert(pendingHere(readFindings()[0],snapshot(revised)))
  assert(!pendingHere(readFindings()[0],snapshot(revised),true))
})

test('fixed backfills alone cannot rebase; mixed revisions preserve the denominator and acknowledgment after restore',async()=>{
  for(const intent of ['mean','count']){
    disk()
    const draft=version([[2023,1,2],[2024,null,1],[2025,2,1]])
    draft.evidence.data.intent=intent
    assert(await appendFinding(draft))
    const [entry]=readFindings()
    const base=entry.versions[0]
    const fill=[[2023,1,2],[2024,8,1],[2025,2,1]]
    const initialReview=reviewFinding(base,matrix(fill),batch)
    const state=reviewState(entry,initialReview)
    assert(state.pending&&!state.reset)
    assert(await appendFinding({...draft,reviewed:initialReview.current},{entry,action:'maintain',event:state.event}))
    const [maintained]=readFindings()
    assert(!pendingHere(maintained,snapshot(fill),true))
    const changed=[[2023,4,2],...fill.slice(1)]
    const mixed=reviewFinding(maintained.versions.at(-1),matrix(changed),batch)
    const signal=reviewState(maintained,mixed)
    assert(signal.pending&&signal.reset)
    assert(await appendFinding({...draft,evidence:mixed.current},{entry:maintained,action:'rebase',event:signal.reset}))
    const raw=pack(['findings'])
    disk()
    assert.deepEqual(await restoreTransfer(previewTransfer(raw)),{done:['findings'],failed:[]})
    const [restored]=readFindings()
    const latest=restored.versions.at(-1)
    assert.deepEqual(latest.evidence.data.rows.map(r=>r.year),['2023','2025'])
    assert.equal(latest.evidence.data.total.a,3)
    assert(!pendingHere(restored,{...snapshot(changed),batch_id:'unrelated'},true))
    assert(!reviewState(restored,reviewFinding(latest,matrix(changed),batch)).reset)
    changed[1][1]=9
    assert(pendingHere(restored,snapshot(changed),true))
  }
})
test('count, last, trend and distance keep backfills out of the fixed denominator and flag new information',()=>{
  for(const intent of ['count','last','trend','distance']){
    const base={...version([[2023,1,0],[2024,null,1],[2025,0,1]]),action:'initial',id:'a'}
    base.evidence.data.intent=intent
    const rows=[[2023,2,0],[2024,7,1],[2025,0,1]]
    const r=reviewFinding(base,matrix(rows),batch)
    assert.deepEqual(r.filled,['2024'])
    assert.equal(r.fills[0].a,7)
    assert.deepEqual(r.current.data.rows.map(x=>x.year),['2023','2025'])
    const entry={id:intent,versions:[base]}
    entry.versions.push({...base,id:'b',action:'maintain',event:reviewState(entry,r).event})
    assert(!pendingHere(entry,snapshot(rows)))
    rows[1][1]=8
    assert(pendingHere(entry,snapshot(rows)))
  }
})

test('matched revisions keep all 11 to 99 requested years without enabling rolling-decade rules',()=>{
  for(const n of [11,99]){
    const rows=Array.from({length:n},(_,i)=>[2025-n+i+1,3,2])
    const v=version(rows)
    v.evidence.data.timeMode='matched'
    const years=v.evidence.data.members=rows.map(x=>String(x[0]))
    rows[0][1]=4
    const r=reviewFinding(v,matrix(rows),batch)
    assert.equal(r.rolled,undefined)
    assert.equal(r.current.data.timeMode,'matched')
    assert.deepEqual(r.current.data.members,years)
  }
})

function study(){
  const country='CHN',start=2000,end=2020
  const sources=['gdp_real_growth','unemployment_rate'].map(indicator=>({indicator,system:'world_bank',
    code:annualRates[indicator][0],adjustments:['unknown'],versions:['1']}))
  let u=14
  const rows=Array.from({length:20},(_,i)=>{
    const g=i-9.5,change=g/5+[1,-1,-1,1][i%4],previous=u
    u+=change
    return {year:start+1+i,g,u,previous,change,lag:g-1}
  })
  const residual=rows.map((r,i)=>r.g*[1,-1,-1,1][i%4])
  const sum=a=>a.reduce((s,x)=>s+x,0)
  const se=Math.sqrt((665+sum(residual.slice(1).map((x,i)=>x*residual[i])))*20/18)/665
  const data={country,start,end,synthetic:false,method:'okun/1',formula:'u(t) − u(t−1) = α + β g(t) + ε(t)',
    batch:batch.batch_id,retrieved:batch.retrieved,frequency:'annual',units:{g:'%',u:'%',change:'pp'},sources,
    n:20,rows,status:'estimated',diagnostics:{slope:.2,intercept:0,se,lower:.2-1.96*se,upper:.2+1.96*se}}
  const cards=sources.map(({indicator,system,code,adjustments},i)=>({indicator_id:indicator,adjustments,
    latest:{source:{system,code},unit:annualRates[indicator][1],frequency:'annual'},
    points:[{year:start,g:rows[0].lag,u:rows[0].previous},...rows].map(({year,g,u})=>({
      period:String(year),value:i?u:g,provider:system,code}))}))
  return {evidence:{kind:'okun',data},catalog:{...batch,economies:[{iso:country,cards}]}}
}
test('definition changes are actionable in both reminder paths; omitted card history is unverified',()=>{
  const {evidence,catalog}=study()
  for(const [input,snap] of [[version(),snapshot(original)],[{evidence,track:false},catalog]]){
    const v={...input,id:'original',action:'initial'}
    const entry={id:'one',versions:[v]}
    assert.equal(pendingHere(entry,snap),false)
    for(const mutate of [c=>c.latest.unit='other',c=>c.latest.frequency='quarterly',
      c=>c.latest.source.code='new',c=>c.latest.source.system='other',c=>c.adjustments=['different']]){
      const changed=structuredClone(snap)
      mutate(changed.economies[0].cards[0])
      assert.equal(pendingHere(entry,changed),true)
      const event=reviewState(entry,{kind:'incompatible'}).event
      assert(!pendingHere({...entry,versions:[v,{...v,id:'two',event,action:'maintain'}]},changed))
    }
    snap.economies[0].cards[0].points=[]
    assert.equal(pendingHere(entry,snap),undefined)
  }
})
test('restored Okun pairs must reconstruct the slope, intercept, interval and previous-year links',async()=>{
  disk()
  assert(await appendFinding({view:'study',condition:'',track:false,evidence:study().evidence}))
  const file=pack(['findings'])
  disk()
  assert.equal(previewTransfer(file)[0].added,1)
  for(const change of [d=>d.diagnostics.slope=.3,d=>d.diagnostics.intercept=.2,d=>d.diagnostics.lower=-9,
    d=>d.diagnostics.se=12,d=>d.rows[5].lag=3,d=>d.rows[7].g=5,d=>d.rows[3].previous=6]){
    const f=JSON.parse(file)
    change(f.parts.findings[0].versions[0].evidence.data)
    assert.equal(previewTransfer(JSON.stringify(f))[0].unrecognized,1)
  }
})
