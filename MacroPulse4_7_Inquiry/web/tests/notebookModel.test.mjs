import test from 'node:test'
import assert from 'node:assert/strict'
import {analyze,defaultPlan,validWindow,initialTask,review,interpret} from '../src/workspace/notebookModel.ts'

const rows=Array.from({length:12},(_,i)=>{
  const period=(2000+i+(i>5?2:0))+'-01-01'
  return {country_iso3:'TST',x_period:period,y_period:period,x_value:i,y_value:i<6?i:12-i}
})
const plan={start:1,split:6,end:10}
const note=analyze(rows,plan)

test('confirmed split uses matching dates and no invented gap observations',async()=>{
  assert.deepEqual([note.left.rows.length,note.right.rows.length,note.verdict],[5,5,'reversed'])
  assert.equal(note.right.rows[0].y_period,'2008-01-01')
  assert.equal(validWindow({...plan,split:1},rows.length),false)
  assert.equal(validWindow({...plan,end:12},rows.length),false)
  assert.equal(await interpret(note),'verified')
  const short=analyze(rows.slice(0,4),defaultPlan(4))
  let called=false
  assert.equal(await interpret(short,async()=>{called=true}),'insufficient')
  assert.equal(called,false)
})

test('timeout, invented claim and invalid citations cannot alter local evidence',async()=>{
  const before=structuredClone(note)
  for(const reply of [{verdict:'reversed',refs:[3,99]},{verdict:'aligned',refs:[3,4]},
    {verdict:'reversed',refs:[3,4],text:'untrusted'},null]){
    assert.equal(await interpret(note,async()=>reply),'invalid')
  }
  assert.equal(await interpret(note,()=>new Promise(()=>{}),5),'unavailable')
  assert.deepEqual(note,before)
})

test('review policy, version identity and immutable revision snapshots',()=>{
  const baseline=review(initialTask,'original',note,rows,false)
  assert.equal(review(baseline,'original',note,rows,false),baseline)
  for(const settings of [{quota:1},{status:'paused'},{status:'cancelled'},{source:'base'},{cadence:'once'}]){
    const locked={...baseline,...settings}
    assert.equal(review(locked,'revision',note,rows,true),locked)
  }
  const revised=review(baseline,'revision',note,rows,true)
  assert.equal(revised.reports[0].note.full.rows.at(-1).y_value,2)
  assert.equal(revised.reports[1].note.full.rows.at(-1).y_value,2.1)
  assert.equal(rows[10].y_value,2)
  for(const settings of [{source:'synthetic'},{trigger:'revision'}]){
    const filtered={...initialTask,...settings}
    assert.equal(review(filtered,'original',note,rows,false),filtered)
  }
})
