import assert from 'node:assert/strict'
import test from 'node:test'
import {editionGroups,requestedSofr} from '../src/daily/dailyModel.ts'
import {collectAlerts,mergeReminders} from '../src/workspace/deskAlerts.ts'
import {localDesk,metricWatch,pinWatch} from '../src/workspace/deskModel.ts'
import {exportTime,recordExport,recordZipExport} from '../src/research/exportReceipt.ts'

const record={id:'nyfed:2026-12-17',version:'v1',source:'nyfed',badge:'留档',fact:'Initial',region:'美国'}
const edition='2026-12-19-a'
const issue={edition,entries:[record],sources:[{key:'nyfed',status:'正常',count:1}],links:[]}

test('Daily distinguishes fresh, revised, retained and pending records and a verified quiet issue',()=>{
  assert.equal(editionGroups(issue).complete,true)
  const entries=['新增','修订','留档'].map((badge,i)=>({...record,id:'record'+i,badge}))
  const rows=[...entries,{...record,provisional:true}]
  const {buckets,complete}=editionGroups({...issue,entries:rows,sources:[{...issue.sources[0],count:4}]})
  assert.equal(complete,true)
  assert.deepEqual([buckets.new,buckets.revised,buckets.repeated,buckets.provisional],rows.map(e=>[e]))
  for(const patch of [{sources:[]},{failed:true},{baseline:true},{entries:[]},{entries:[{...record,stale:true}]}]){
    assert.equal(editionGroups({...issue,...patch}).complete,false)
  }
  const gap=editionGroups({...issue,sources:[{key:'nyfed',status:'未更新'}],entries:[{...record,badge:'新增'}]})
  assert.equal(gap.complete,false)
  assert.equal(gap.missing.length,1)
  assert.equal(gap.buckets.new.length,0)
  assert.equal(gap.buckets.pending.length,1)
})

test('A rolling feed can retain an old record without hiding verified zeroes',()=>{
  const old={...record,id:'older',stale:true}
  const entries=[record,old]
  const result=editionGroups({...issue,entries})
  assert.equal(result.complete,true)
  assert.deepEqual(result.buckets.retained,[old])
  assert.deepEqual(result.buckets.repeated,[record])
  assert.equal(result.buckets.pending.length,0)
  for(const patch of [
    {sources:[{...issue.sources[0],count:0}]},
    {sources:[...issue.sources,{key:'fed',status:'正常',count:4}]},
    {entries:[record,{...old,warning:'incomplete'}]},
  ])assert.equal(editionGroups({...issue,entries,...patch}).complete,false)
  const missing=editionGroups({...issue,entries,sources:[{...issue.sources[0],status:'失败'}]})
  assert.deepEqual(missing.buckets.pending,entries)
  assert.equal(missing.complete,false)
  const first={...record,badge:'新增',provisional:true}
  assert.deepEqual(editionGroups({...issue,entries:[first]}).buckets.new,[first])
})

test('conflicting source statuses block even a provisional revision regardless of row order',()=>{
  const entry={...record,badge:'修订',provisional:true}
  const current={...issue,entries:[entry]}
  assert.deepEqual(editionGroups(current).buckets.revised,[entry])
  const sources=[...issue.sources,{key:'nyfed',status:'部分',count:1}]
  for(const coverage of [sources,sources.toReversed()]){
    const result=editionGroups({...current,sources:coverage})
    assert.deepEqual(result.buckets.pending,[entry])
    assert.equal(result.complete,false)
  }
})

test('SOFR deep links are scoped and must never supersede a specific record or idea',()=>{
  const series='daily=1&series=SOFR'
  assert.ok(requestedSofr(new URLSearchParams(series)))
  assert.ok(requestedSofr(new URLSearchParams(series+'&edition='+edition)))
  for(const extra of ['&daily=0','&record=a','&idea=b','&edition=a&edition=b','&series=SOFR']){
    assert.equal(requestedSofr(new URLSearchParams(series+extra)),false)
  }
})

test('one correction across two saved editions gets one reminder and retains read identity after untracking',()=>{
  const following={...issue,edition:'2026-12-20-b'}
  const latest={...issue,edition:'2026-12-21-c',cutoff:'2026-12-21T08:00:00Z',
    entries:[{...record,version:'v2',prior_version:'v1',fact:'Revised',urls:['source']}],
    history:[following,issue].map(i=>({file:i.edition+'.html'}))}
  const pins=[issue,following].map(i=>({edition:i.edition,key:'entry/'+record.id,title:'SOFR'}))
  const state=localDesk(null,[],pins)
  state.alerts.enabled=pins.map(pinWatch)
  const archives=new Map([[edition,issue],[following.edition,following]])
  const {rows,pending}=collectAlerts(state,latest,archives)
  assert.equal(rows.length,1)
  assert.deepEqual(rows[0].watches,state.alerts.enabled)
  assert.deepEqual(pending,[])
  state.alerts.enabled=[pinWatch(pins[1])]
  const after=collectAlerts(state,latest,archives)
  const next=mergeReminders(rows,after.rows)
  assert.deepEqual(next,rows)
})

test('an indicator with an unverified source stays pending instead of creating an update',()=>{
  const filter={metric:'cpi_inflation',range:'5Y',country:'USA'}
  const data=localDesk(null,[],[])
  data.indicators=[filter]
  data.alerts.enabled=[metricWatch(filter)]
  const snapshot={economies:[{iso:filter.country,cards:[{indicator_id:filter.metric,latest:{period:'2024',vintage:'v2'}}]}]}
  const {rows,pending}=collectAlerts(data,undefined,new Map(),snapshot)
  assert.deepEqual(rows,[])
  assert.deepEqual(pending,data.alerts.enabled)
})

test('export timestamps never persist file contents, reject bad identifiers and tolerate quota failure',t=>{
  const storage=new Map()
  globalThis.localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)}
  t.after(()=>{delete globalThis.localStorage})
  recordExport('workspace')
  recordZipExport('run-1')
  recordZipExport('invalid run id')
  assert.equal(storage.size,2)
  assert.equal(exportTime('zip.run-2'),'')
  for(const value of storage.values())assert.equal(value,new Date(value).toISOString())
  globalThis.localStorage.setItem=()=>{throw Error('quota')}
  recordExport('journalReasons')
  assert.ok(exportTime('journalReasons'))
  assert.equal(storage.size,2)
})
