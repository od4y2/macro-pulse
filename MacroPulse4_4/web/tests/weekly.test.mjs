import test from 'node:test'
import assert from 'node:assert/strict'
import {
  commitWeekly,emptyMinutes,evidenceDiff,factorRun,latestApproved,proposedWeekly,readWeekly,saveWeekly,weekEffort,weeklyHref,weeklyKey,
} from '../src/workspace/weekly.ts'

const t1='2026-12-14T10:00:00.000Z'
const t2='2026-12-15T10:00:00.000Z'
const run={
  schema:'mp-factors-1',id:'study-1',country:'USA',start:1992,end:2025,batch_id:'batch-1',
  rows:[
    {year:2024,delta:.2,growth:2.5,inflation:2.9,lag_growth:2.7},
    {year:2025,delta:.1,growth:2.3,inflation:2.5,lag_growth:2.5},
  ],
}

test('same evidence across different run or batch identifiers produces no new draft',()=>{
  const next={...run,id:'study-2',batch_id:'batch-2',rows:run.rows.toReversed()}
  assert.equal(proposedWeekly(factorRun(next),factorRun(run),[],t1),null)
  assert.equal(factorRun({...run,rows:[...run.rows,run.rows[0]]}),null)
  assert.equal(factorRun({...run,rows:[{...run.rows[0],lag_growth:null}]}),null)
  assert.equal(factorRun({...run,privateComment:'do not persist'}).privateComment,undefined)
})

test('first draft, correction reason, original retention, and approved-only deep link',()=>{
  const first=proposedWeekly(run,null,[],t1)
  assert.equal(first.basis,null)
  assert.equal(latestApproved(saveWeekly([],first,emptyMinutes,null,null)),null)
  const ledger=saveWeekly([],first,emptyMinutes,null,t1)
  assert.equal(weeklyHref(latestApproved(ledger).run),'?page=research&guide=1&factors=1&country=USA&start=1992&end=2025')
  const next={...run,id:'study-2',batch_id:'batch-2',rows:[run.rows[0],{...run.rows[1],lag_growth:2.7}]}
  const correction=proposedWeekly(next,null,ledger,t2)
  assert.equal(correction.priorKey,first.key)
  assert.deepEqual(evidenceDiff(next,correction.basis).changed,[{year:2025,measure:'lag_growth',before:2.5,after:2.7}])
  assert.equal(saveWeekly(ledger,correction,emptyMinutes,null,t2),null)
  const amended=saveWeekly(ledger,correction,emptyMinutes,'source_revision',t2)
  assert.equal(amended[0],ledger[0])
  assert.equal(latestApproved(amended).key,correction.key)
  assert.equal(saveWeekly(amended,first,emptyMinutes,null,t2),null)
  assert.deepEqual(readWeekly(JSON.stringify(amended)),{status:'ready',ledger:amended})
})

test('a saved draft can be resumed and coverage changes remain visible',()=>{
  const next={...run,id:'shorter',rows:[run.rows[1]]}
  const draft=proposedWeekly(next,run,[],t1)
  assert.deepEqual(evidenceDiff(next,run),{added:[],removed:[2024],changed:[]})
  const ledger=saveWeekly([],draft,emptyMinutes,'coverage_change',null)
  assert.deepEqual(proposedWeekly(next,next,ledger,t2),ledger[0])
  assert.equal(proposedWeekly({...run,country:'CHN'},run,[],t2).basis,null)
})

test('weekly effort counts each stored draft once and tracks maintenance separately',()=>{
  const first=proposedWeekly(run,null,[],t1)
  const minutes={verification:50,writing:25,correction:0,maintenance:100}
  const ledger=saveWeekly([],first,minutes,null,t1)
  const next=proposedWeekly({...run,country:'CHN'},null,ledger,t2)
  assert.deepEqual(weekEffort(ledger,next,{...emptyMinutes,writing:46}),{study:121,maintenance:100,overLimit:true})
  assert.deepEqual(weekEffort(ledger,first,minutes),{study:75,maintenance:100,overLimit:false})
})


test('corruption, including one broken row beside an approval, preserves every stored byte',async()=>{
  const draft=proposedWeekly(run,null,[],t1)
  const ledger=saveWeekly([],draft,emptyMinutes,null,t1)
  const locks={request:(key,callback)=>{assert.equal(key,weeklyKey);return Promise.resolve(callback())}}
  assert.equal(readWeekly(null).status,'missing')
  for(const raw of ['{',JSON.stringify([...ledger,{key:'weekly-2'}])]){
    let writes=0
    const storage={getItem:()=>raw,setItem:()=>{writes++}}
    assert.equal(readWeekly(raw).status,'corrupt')
    assert.equal((await commitWeekly(()=>storage,locks,draft,emptyMinutes,null,null)).status,'corrupt')
    assert.equal(writes,0)
    assert.equal(storage.getItem(weeklyKey),raw)
  }
})

test('writers re-read inside the shared lock and cannot overwrite approved or concurrently saved drafts',async()=>{
  let raw=null,writes=0,inLock=false
  const storage={
    getItem:()=>{assert.equal(inLock,true);return raw},
    setItem:(_key,value)=>{assert.equal(inLock,true);raw=value;writes++},
  }
  let queue=Promise.resolve()
  const locks={request:(key,callback)=>{
    assert.equal(key,weeklyKey)
    const work=queue.then(()=>{inLock=true;try{return callback()}finally{inLock=false}})
    queue=work
    return work
  }}
  const draft=proposedWeekly(run,null,[],t1)
  assert.equal((await commitWeekly(()=>storage,undefined,draft,emptyMinutes,null,null)).status,'lock_unavailable')
  const [approved,stale]=await Promise.all([
    commitWeekly(()=>storage,locks,draft,emptyMinutes,null,t1),
    commitWeekly(()=>storage,locks,draft,{...emptyMinutes,writing:5},null,null),
  ])
  assert.equal(approved.status,'saved')
  assert.equal(stale.status,'stale')
  assert.equal(writes,1)
  assert.equal(readWeekly(raw).ledger[0].approvedAt,t1)

  const ledger=readWeekly(raw).ledger
  const other=proposedWeekly({...run,country:'CHN'},null,ledger,t2)
  assert.equal((await commitWeekly(()=>storage,locks,other,{...emptyMinutes,writing:5},null,null)).status,'saved')
  assert.equal((await commitWeekly(()=>storage,locks,other,{...emptyMinutes,writing:7},null,null)).status,'stale')
  assert.equal(readWeekly(raw).ledger[1].minutes.writing,5)
})
