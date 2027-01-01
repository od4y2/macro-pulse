import test from 'node:test'
import assert from 'node:assert/strict'
import {appendHistory,confirm,follow,getHistory,latestConfirmed,listHistory,privateBackup} from '../src/research/factors/factorHistory.ts'
import {checkFactor,factorReviewHref} from '../src/research/factors/factorRecheck.ts'

const retrieved='2026-01-02T00:00:00Z'
const snapshot={batch_id:'test',retrieved,cached:false,economies:[{iso:'USA',cards:
  ['unemployment_rate','gdp_real_growth','cpi_inflation'].map(indicator_id=>({indicator_id,
    latest:{frequency:'annual',period:'2026-01-01'}}))}]}
function run(end,skip=0){
  return {schema:'mp-factors-1',country:'USA',id:'growth-jobs-1-USA-1992-'+end,batch_id:'test',
    start:1992,end,retrieved,revision:null,method:'same',rows:Array.from({length:end-1991},(_,i)=>({
      year:1992+i,unemployment:5,previous:5,delta:0,growth:i/2,lag_growth:(i-1)/2,inflation:2,
    })).filter(row=>row.year!==skip)}
}
function mock(){
  const database=new Map()
  const requests=[]
  globalThis.localStorage={getItem:k=>database.get(k)??null,setItem:(k,v)=>database.set(k,v)}
  globalThis.fetch=async(path,{headers})=>{
    assert.equal(headers['X-MacroPulse-Batch'],snapshot.batch_id)
    const year=Number(new URL(path,'http://localhost').searchParams.get('end'))
    requests.push(year)
    return Response.json(run(year,2025))
  }
  return requests
}
test('preview recomputes exact cutoff, stops at missing CPI and does not mutate a saved study',async()=>{
  const requests=mock()
  const history=await follow(run(2023),{text:'Private original',exposure:'first'})
  const before=privateBackup()
  const check=await checkFactor(history,snapshot)
  assert.deepEqual(requests,[2023,2025,2024])
  assert.equal(privateBackup(),before)
  assert.deepEqual([check.prior.rows.length,check.extension.rows.length,check.available],[32,33,2024])
  assert.deepEqual(check.diff.newYears,[2024])
  assert.doesNotMatch(factorReviewHref(history),/Private|note|draft/)
  const appended=await appendHistory(history,check.extension)
  assert.deepEqual(appended.original,history.original)
  assert.equal(appended.reviews.length,1)
  assert.equal(latestConfirmed(appended).run.end,2024)
  assert.equal((await checkFactor(appended,snapshot)).extension,null)
  const again=await confirm(history.id,run(2023))
  assert.deepEqual(again,appended)
  const changed=run(2023)
  changed.rows[0].growth+=1
  const revised=await confirm(history.id,changed)
  assert.equal(latestConfirmed(revised).run.end,2024)
  assert.equal(latestConfirmed(revised,2023).run.rows[0].growth,1)
  await follow(run(2024))
  assert.equal(listHistory().length,2)
})
test('rejects stale previews, different methods, incomplete periods and conflicting batches',async()=>{
  mock()
  const history=await follow(run(2023))
  await assert.rejects(appendHistory(history,run(2025,2024)))
  await assert.rejects(appendHistory(history,run(2026)))
  await assert.rejects(appendHistory(history,{...run(2024),method:'different'}))
  await assert.rejects(checkFactor(history,{...snapshot,cached:true}))
  globalThis.fetch=async()=>Response.json({...run(2023),batch_id:'unverified'})
  await assert.rejects(checkFactor(history,snapshot))
  await confirm(history.id,run(2023),{text:'Another tab',exposure:'read'})
  await assert.rejects(appendHistory(history,run(2024)),/changed/)
  assert.equal(getHistory(history.id).reviews.length,1)
})

test('a gap at the first new year lists the source or coverage reason without writing',async()=>{
  mock()
  const history=await follow(run(2024))
  const before=privateBackup()
  globalThis.fetch=async()=>Response.json({...run(2025,2025),excluded:[{year:2025,reasons:{inflation:'missing'}}]})
  const gap=await checkFactor(history,snapshot,undefined,history.original.run)
  assert.deepEqual(gap.appended,[])
  assert.deepEqual(gap.gaps,[{year:2025,reasons:{inflation:'missing'}}])
  const short=structuredClone(snapshot)
  short.economies[0].cards[2].latest.period='2024-01-01'
  const bounded=await checkFactor(history,short,undefined,history.original.run)
  assert.deepEqual(bounded.gaps,[{year:2025,reasons:{inflation:'coverage'}}])
  assert.equal(privateBackup(),before)
})

test('confirming a revision at an appended cutoff leaves the original and future extension separate',async()=>{
  mock()
  const original=await follow(run(2023),{text:'Private original',exposure:'first'})
  const appended=await appendHistory(original,run(2024))
  globalThis.fetch=async path=>{
    const next=run(Number(new URL(path,'http://localhost').searchParams.get('end')))
    next.rows.find(row=>row.year===2024).growth+=0.375
    return Response.json(next)
  }
  const check=await checkFactor(appended,snapshot,undefined,original.original.run)
  assert.equal(check.current.end,2024)
  assert.equal(check.extension.end,2025)
  assert.deepEqual(check.diff.revisedYears,[2024])
  const updated=await confirm(appended.id,check.current,null,appended)
  assert.deepEqual(updated.original,original.original)
  assert.deepEqual(updated.reviews[0],appended.reviews[0])
  assert.equal(latestConfirmed(updated).run.end,2024)
  const again=await checkFactor(updated,snapshot,undefined,original.original.run)
  assert.deepEqual(again.diff.revisedYears,[])
  assert.deepEqual(again.diff.newYears,[2025])
  await assert.rejects(confirm(appended.id,check.current,null,appended),/changed/)
})
