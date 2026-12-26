import test from 'node:test'
import assert from 'node:assert/strict'
import {packetId} from '../src/workspace/judgmentEvidence.ts'
import {ruleAdvice} from '../src/workspace/judgmentAdvisor.ts'

const oldKey='macropulse.personal.desk.v2'
const key='macropulse.personal.judgments.v1'
const legacy='{"version":1,"pins":[],"countries":["USA"],"research":[],"indicators":[]}'
const note={text:'My first view',reason:'Confidential basis',condition:'Check jobs',deadline:'',
  topic:'Labor',stance:'doubt',binding:'manual',status:'confirmed',exposure:'first',firstSeen:null}
const packet={schema:'mp-j1',packet_id:'',kind:'labor',state:'observed',
  as_of:'2026-09-10',use:['历史','Historical'],question:['问题','Question'],target:['目标','Target'],
  facts:{E1:['证据','Evidence']},options:{judgment:{J1:{text:['意见','View'],refs:['E1']}},
    basis:{B1:{text:['依据','Basis'],refs:['E1']}},challenge:{},
    limit:{L1:{text:['限制','Limit'],refs:['E1']}},alternative:{},
    check:{N1:{text:['检查','Check'],refs:['E1']}}},metadata:{country:'CHN',period:'2022–2023'},
  route:'?page=research&guide=1&country=CHN&laborYear=2023&laborMethod=1',remoteEligible:false}
packet.packet_id=packetId(packet)
const advice={...ruleAdvice(packet),shownAt:'2026-12-19T20:00:00Z'}
const event={id:'same-fingerprint',status:'ready',direction:'mixed',detail:['混合','Mixed'],when:'2026-12-19',
  route:'?daily=1&edition=issue-A&idea=us-funding',evidence:['day one']}
const draft={title:'Initial title',note,packet}
let instance=0
const tab=()=>import('../src/workspace/journal.ts?tab='+ ++instance)
function storage(){
  const disk=new Map([[oldKey,legacy]])
  const api={
    disk,writes:0,full:false,denied:false,
    getItem(k){if(this.denied)throw Error('disabled');return disk.get(k)??null},
    setItem(k,v){this.writes++;if(this.full)throw Error('quota');disk.set(k,v)},
  }
  globalThis.localStorage=api
  globalThis.window=new EventTarget()
  let queue=Promise.resolve()
  Object.defineProperty(navigator,'locks',{configurable:true,value:{request:(name,task)=>{
    assert.equal(name,key)
    return queue=queue.then(task)
  }}})
  return api
}

test('first words survive reveal, rename, reload, review and removal with undo',async()=>{
  const {disk}=storage()
  const a=await tab()
  const input=structuredClone(draft)
  const saved=await a.saveVersion(input)
  assert.ok(saved)
  const {id,version:first}=saved
  input.note.text='oops'
  assert.equal(a.snapshot().entries[0].versions[0],first)
  assert.deepEqual(first.note,note)
  assert.throws(()=>{first.note.reason='changed'})
  assert.ok(await a.recordExposure(id,first.id,advice))
  assert.ok(await a.recordExposure(id,first.id,{...advice,shownAt:'2026-12-20T00:00:00Z'}))
  assert.ok(await a.renameEntry(id,'Renamed'))
  assert.ok(await a.recordEvent(id,first.id,event))
  assert.ok(await a.recordEvent(id,first.id,{...event,detail:['重开','Reopen']}))
  const edit={id,parent:first,packet,note:{...note,text:'New words',advice},lesson:'Private check',event}
  assert.equal((await a.saveVersion(edit))?.id,id)
  const b=await tab()
  const entry=b.snapshot().entries[0]
  assert.equal(entry.title,'Renamed')
  assert.deepEqual(entry.exposures,[{versionId:first.id,advice}])
  assert.deepEqual(entry.versions[0],first)
  assert.equal(entry.versions[1].parentId,first.id)
  assert.equal(entry.versions[1].eventId,event.id)
  const {checkedAt}=entry.events[0]
  assert.ok(Number.isFinite(Date.parse(checkedAt)))
  assert.deepEqual(entry.events,[{...event,versionId:first.id,checkedAt}])
  assert.ok(await b.recordEvent(id,entry.versions[1].id,event))
  assert.equal(b.snapshot().entries[0].events.length,2)
  assert.ok(await b.archiveEntry(id,true))
  assert.equal(b.snapshot().entries[0].archived,true)
  assert.equal(await b.saveVersion({...edit,parent:entry.versions[1]}),null)
  assert.ok(await b.archiveEntry(id,false))
  assert.equal(b.snapshot().entries[0].archived,false)
  assert.ok(await b.deleteEntry(id))
  assert.deepEqual((await tab()).snapshot().entries,[])
  assert.deepEqual(JSON.parse(disk.get(key)).entries,[])
  assert.equal(disk.get(oldKey),legacy)
})

test('private fields require a second opt-in, previews are inert and restores only add recognized histories',async()=>{
  const env=storage()
  const a=await tab()
  const {id}=await a.saveVersion({...draft,lesson:'My lesson'})
  const full=a.exportJournal(true,true)
  assert.equal(a.exportJournal(),a.exportJournal(false,true))
  assert.deepEqual(JSON.parse(a.exportJournal()).entries,[])
  assert.match(full,/Confidential basis/)
  assert.match(full,/My lesson/)
  const trimmed=a.exportJournal(true)
  assert.match(trimmed,/My first view/)
  assert.doesNotMatch(trimmed,/Confidential basis|My lesson/)
  const file=JSON.parse(full)
  const current=file.entries[0]
  const added={...current,id:'other',versions:[{...current.versions[0],id:'other-version'}]}
  file.entries.push(added,{...current,title:'Different'},null,{id})
  const count=env.writes
  const preview=a.previewJournal(JSON.stringify(file))
  assert.equal(env.writes,count)
  assert.deepEqual(preview,{added:1,repeated:1,conflicts:1,unrecognized:2})
  assert.equal(await a.restoreJournal({...preview}),false)
  assert.equal(await a.restoreJournal(preview),true)
  assert.equal(await a.restoreJournal(preview),false)
  const entries=(await tab()).snapshot().entries
  assert.equal(entries.length,2)
  assert.equal(entries.find(e=>e.id===id).title,'Initial title')
  assert.equal(env.disk.get(oldKey),legacy)
  assert.throws(()=>a.previewJournal(legacy))
  assert.throws(()=>a.previewJournal('{'))
  assert.throws(()=>a.previewJournal(' '.repeat(a.maxJournalBytes+1)),/size/)
})

test('reject extra fields, untrusted routes, malformed joins and unknown options without partially importing a history',async()=>{
  storage()
  const a=await tab()
  const {id,version:first}=await a.saveVersion(draft)
  await a.recordExposure(id,first.id,advice)
  await a.saveVersion({...draft,id,parent:first,event,note:{...note,advice}})
  const file=JSON.parse(a.exportJournal(true,true))
  const [entry]=file.entries
  file.entries=[
    e=>e.secret='unspecified',
    e=>e.versions[0].packet.metadata=null,
    e=>e.versions[0].packet.facts.E1[0]='different',
    e=>e.versions[0].packet.route='https://example.org/',
    e=>e.versions[0].packet.route+='&country=USA',
    e=>e.versions[0].packet.route+='&reason=private',
    e=>e.versions[0].packet.options.judgment.J1.refs=['missing'],
    e=>e.versions[0].packet.options.judgment.J1.refs=['constructor'],
    e=>e.versions[1].parentId='missing',
    e=>e.versions[1].note.deadline='2026-02-31',
    e=>e.events[0].route='?daily=1&edition=issue&idea=id&redirect=https://example.org',
    e=>e.events[0].versionId='missing',
    e=>e.events.push(e.events[0]),
    e=>e.exposures[0].advice.packetId='missing',
    e=>e.exposures[0].advice.selection.judgment='other',
    e=>e.exposures[0].advice.source='simulated',
    e=>e.exposures[0].advice.source='model',
    e=>e.exposures[0].advice.selection.judgment=null,
    e=>e.versions[1].note.advice.source='model',
    e=>e.versions[1].note.advice.selection.judgment=null,
    e=>e.versions[1].note.advice.policy='unknown',
  ].map(change=>{const copy=structuredClone(entry);change(copy);return copy})
  const preview=a.previewJournal(JSON.stringify(file))
  assert.deepEqual(preview,{added:0,repeated:0,conflicts:0,unrecognized:file.entries.length})
  assert.deepEqual(a.snapshot().entries,[entry])
})

test('two tabs serialize additions, detect stale edits and never apply stale restore plans',async()=>{
  const env=storage()
  const a=await tab(), b=await tab()
  a.snapshot()
  b.snapshot()
  const [{id:first,version:parent},{id:second}]=await Promise.all([a.saveVersion(draft),b.saveVersion(draft)])
  assert.deepEqual(b.snapshot().entries.map(e=>e.id),[second,first])
  assert.equal((await b.saveVersion({...draft,id:first,parent}))?.id,first)
  const raw=env.disk.get(key)
  assert.equal(await a.deleteEntry(first),false)
  assert.equal(await a.saveVersion({...draft,id:first,parent}),null)
  assert.equal(a.snapshot().conflict,true)
  assert.equal(env.disk.get(key),raw)
  const preview=a.previewJournal(raw)
  assert.ok(await b.renameEntry(first,'Fresh title'))
  assert.equal(await a.restoreJournal(preview),false)
  assert.equal(a.snapshot().entries[0].title,'Fresh title')
  let updates=0
  const stop=a.subscribe(()=>updates++)
  assert.ok(await b.renameEntry(first,'Another edit'))
  window.dispatchEvent(Object.assign(new Event('storage'),{key}))
  stop()
  assert.equal(updates,1)
  assert.equal(a.snapshot().entries[0].title,'Another edit')
})

test('an editor cannot revive private reasons after another tab restores a redacted backup',async()=>{
  const env=storage()
  const a=await tab(), b=await tab()
  const {id,version:original}=await a.saveVersion(draft)
  const stop=a.subscribe(()=>{})
  try{
    const reduced=b.exportJournal(true)
    assert.ok(await b.deleteEntry(id))
    assert.ok(await b.restoreJournal(b.previewJournal(reduced)))
    window.dispatchEvent(Object.assign(new Event('storage'),{key}))
    const [restored]=a.snapshot().entries[0].versions
    assert.equal(restored.id,original.id)
    assert.equal(restored.note.reason,'')
    const raw=env.disk.get(key)
    assert.equal(await a.saveVersion({id,parent:original,packet,note:{...original.note,text:'Stale revision'}}),null)
    assert.equal(a.snapshot().conflict,true)
    assert.equal(env.disk.get(key),raw)
    assert.doesNotMatch(raw,/Confidential basis/)
    assert.equal((await a.saveVersion({id,parent:restored,packet,note:{...restored.note,text:'Fresh revision'}}))?.id,id)
    assert.equal(a.snapshot().entries[0].versions.length,2)
    assert.doesNotMatch(env.disk.get(key),/Confidential basis/)
  }finally{stop()}
})

test('blocked, damaged, unrecognized and lockless storage permit only session changes',async()=>{
  for(const mode of ['disabled','broken','unknown','lockless']){
    const env=storage()
    if(mode==='disabled')env.denied=true
    if(mode==='broken')env.disk.set(key,'{')
    if(mode==='unknown')env.disk.set(key,'{"version":2}')
    if(mode==='lockless')Object.defineProperty(navigator,'locks',{value:undefined})
    const a=await tab()
    const {id}=await a.saveVersion(draft)
    assert.ok(id)
    assert.equal(a.snapshot().temporary,true)
    assert.match(a.exportJournal(true,true),/My first view/)
    assert.deepEqual((await tab()).snapshot().entries,[])
    assert.ok(await a.deleteEntry(id))
    assert.equal(env.writes,0)
    assert.deepEqual(a.snapshot().entries,[])
  }
})

test('quota failure preserves stored entries, failed restore leaves both lists unchanged',async()=>{
  const env=storage()
  const a=await tab()
  const {id}=await a.saveVersion(draft)
  const before=env.disk.get(key)
  env.full=true
  assert.ok(await a.saveVersion(draft))
  assert.equal(a.snapshot().entries.length,2)
  assert.equal(a.snapshot().temporary,true)
  assert.equal(await a.deleteEntry(id),false)
  const b=await tab()
  const saved=b.snapshot().entries
  const preview=b.previewJournal(a.exportJournal(true,true))
  assert.equal(preview.added,1)
  assert.equal(await b.restoreJournal(preview),false)
  assert.deepEqual(b.snapshot().entries,saved)
  assert.equal(env.disk.get(key),before)
  assert.equal(env.disk.get(oldKey),legacy)
})

test('only confirmed original claims in a single language bind to the waiting daily rule',async()=>{
  const env=storage()
  const a=await tab()
  const daily={...packet,kind:'daily',state:'waiting',target:['若只是利率整体调整，利差就不应持续扩大。',
    'If rates simply adjusted across the market, the upper-tail spread should not widen persistently.'],
    route:'?page=research&edition=issue-A&idea=us-funding',
    metadata:{edition:'issue-A',kind:'idea',id:'us-funding'},
    rule:{edition:'issue-A',idea:'us-funding',asOf:'2026-12-17',origin:['fed:9','sofr:16','sofr:17'],
      day:'2026-12-17',limit:9,version:1,fingerprint:'a'.repeat(64),
      support:['支持','Support'],weaken:['削弱','Weaken']}}
  daily.packet_id=packetId({...daily,packet_id:''})
  const original={...note,stance:'agree',binding:'original',text:daily.target[0],condition:'支持 削弱'}
  for(const change of [{text:'Other claim'},{condition:'Different test'},{condition:'Support Weaken'},
    {stance:'doubt'},{status:'draft'}]){
    assert.equal(await a.saveVersion({packet:daily,note:{...original,...change}}),null)
  }
  assert.equal(await a.saveVersion({packet:{...daily,state:'reviewed'},note:original}),null)
  assert.equal(env.writes,0)
  assert.ok(await a.saveVersion({packet:daily,note:original}))
  assert.ok(await a.saveVersion({packet:daily,note:{...original,text:daily.target[1],condition:'Support Weaken'}}))
  const file=JSON.parse(a.exportJournal(true,true))
  file.entries[0].versions[0].note.text='Reworded after export'
  const forged=file.entries[1].versions[0]
  forged.packet.target[0]=forged.note.text='Changed claim with the same rule'
  forged.packet.packet_id=packetId({...forged.packet,packet_id:''})
  assert.equal(a.previewJournal(JSON.stringify(file)).unrecognized,2)
})

test('study receipts reopen with only their public settings and matching metadata',async()=>{
  storage()
  const a=await tab()
  const settings={mode:'time_series',x:'unemployment_rate',y:'cpi_inflation',tx:'level',ty:'yoy',
    lag:'0',annual:'',start:'1999-01-01',end:'',windows:'1999-2008,2009-2019',other:'2',bandwidth:'4',common:'1'}
  function study(options,yCountry){
    const route='?'+new URLSearchParams({page:'research',country:'USA',opt_study:JSON.stringify(options)})
    const metadata={...settings,country:'USA',frequency:'annual',peers:'USA',unitX:'pct',unitY:'pct',sample_id:'abc',
      research_run_id:'test',batch_id:'123',upstream:'',code:'',cached:'false'}
    if(yCountry)Object.assign(metadata,{yCountry,peers:'USA,'+yCountry})
    const value={...packet,packet_id:'',kind:'study',metadata,route}
    value.packet_id=packetId(value)
    return value
  }
  assert.ok(await a.saveVersion({note,packet:study(settings)}))
  const file=JSON.parse(a.exportJournal(true,true))
  const [entry]=file.entries
  file.entries=[entry,...[{lag:'1'},{private:'data'},{y:'policy_rate'}].map(change=>({
    ...entry,versions:[{...entry.versions[0],packet:study({...settings,...change})}],
  }))]
  const b=await tab()
  assert.deepEqual(b.previewJournal(JSON.stringify(file)),{added:0,repeated:1,conflicts:0,unrecognized:3})
  const pair={...settings,yCountry:'CHN'}
  assert.ok(await a.saveVersion({note,packet:study(pair,'CHN')}))
  assert.equal(await a.saveVersion({note,packet:study(pair,'JPN')}),null)
})
