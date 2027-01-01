import test from 'node:test'
import assert from 'node:assert/strict'
import {activate,freeze,reopen,validSample,version} from '../src/workspace/notebookArchive.ts'
import {analyze,defaultPlan,eligible,review} from '../src/workspace/notebookModel.ts'

const rows=Array.from({length:14},(_,i)=>({
  country_iso3:'AAA/BBB',x_period:String(2000+i),y_period:String(2000+i),x_value:i,y_value:i>6?14-i:i
}))
const sample={rows,batch:'frozen',title:'X / Y',sources:[['X'],['Y']]}
const selected={start:1,split:6,end:11}

test('a saved two-economy notebook retains both axes when reopened',()=>{
  const both=rows.map(p=>({...p,country_iso3:'CHN',y_country_iso3:'USA'}))
  const saved=freeze({...sample,rows:both},activate([],both,selected),'Analyst')
  assert.deepEqual(reopen(saved)[0].note.full.rows,both.slice(1,12))
  assert.equal(validSample([both[0],{...both[1],y_country_iso3:'JPN'}]),false)
})

test('reactivating a window and reopening a frozen journal preserve independent memos, reports and limits',()=>{
  const home=activate([],rows,defaultPlan(rows.length))
  const journal=activate(home,rows,selected)
  const active=journal[0]
  active.memo='Synthetic note'
  const id=version(sample.batch,active.note,false)
  active.task=review(active.task,id,active.note,rows,false)
  active.task=review(active.task,version(sample.batch,active.note,true),active.note,rows,true)
  active.task={...active.task,status:'cancelled'}
  const rotated=activate(journal,rows,home[0].note.plan)
  assert.equal(rotated[0],home[0])
  const again=activate(rotated,rows,selected)
  assert.equal(again[0],active)
  const saved=freeze(sample,again,'Agent')
  const decoded=JSON.parse(JSON.stringify(saved))
  const restored=reopen(decoded)
  assert.deepEqual(restored,journal)
  assert.equal(eligible(restored[0].task,id,false),false)
  assert.equal(freeze(sample,restored,'Agent').fingerprint,saved.fingerprint)
  assert.deepEqual(decoded.sources,sample.sources)
  assert.equal(restored[1].memo,'')
  assert.equal(restored[1].task.status,'ready')
  decoded.rows[2].x_value++
  assert.throws(()=>reopen(decoded))
})

test('review identity depends on batch, exact selected observations and revision, not unused dates',()=>{
  const original=analyze(rows,selected)
  const id=version(sample.batch,original,false)
  const adjusted=i=>analyze(rows.map((p,j)=>i===j?{...p,y_value:p.y_value+.001}:p),selected)
  assert.equal(id,version(sample.batch,adjusted(0),false))
  assert.notEqual(id,version(sample.batch,adjusted(7),false))
  assert.notEqual(id,version('new',original,false))
  assert.notEqual(id,version(sample.batch,original,true))
})

test('reject inconsistent pair inputs and saved task ledgers even with matching archive fingerprints',()=>{
  const [first,second]=rows
  assert.ok(validSample(rows))
  for(const bad of [[],[first,first],[second,first],[first,{...second,x_value:Infinity}],
    [first,{...second,country_iso3:'CCC'}],[first,{...second,y_period:'2008'}]]){
    assert.equal(validSample(bad),false)
  }
  const entries=activate([],rows,selected)
  const current=entries[0]
  const duplicate={note:current.note,id:'old'}
  current.task={...current.task,reports:[duplicate,duplicate]}
  assert.throws(()=>reopen(freeze(sample,entries,'Agent')))
})
