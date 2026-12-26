import test from 'node:test'
import assert from 'node:assert/strict'
import {
  compareRuns, confirm, follow, getHistory, listHistory, privateBackup, previewPrivate, restorePrivate,
} from '../src/research/factors/factorHistory.ts'

const observed = (year, extra = {}) => ({
  year, delta:.25, growth:2, inflation:3, lag_growth:2.5, unemployment:5, previous:4.75, ...extra,
})
const report = (rows, end = 2025, country = 'USA') => ({
  schema:'mp-factors-1',id:`growth-jobs-1-${country}-1992-${end}`,country,start:1992,end,
  batch_id:'batch',revision:null,retrieved:'2026-07-01T09:00:00+00:00',rows,
  fit:{description:'Public calculation'},
})
const note = {text:'  My own words.\nMy private observation.  ',exposure:'first'}
const base = () => report([observed(2024),observed(2025)])

async function storage(run) {
  const original = Object.getOwnPropertyDescriptor(globalThis,'localStorage')
  const state = new Map()
  let fail = false
  Object.defineProperty(globalThis,'localStorage',{configurable:true,value:{
    getItem:key=>state.get(key)??null,
    setItem:(key,value)=>{
      if(fail)throw Error('quota')
      state.set(key,value)
    },
  }})
  try{await run({state,block:()=>{fail=true}})}finally{
    if(original)Object.defineProperty(globalThis,'localStorage',original)
    else delete globalThis.localStorage
  }
}

test('follow without a judgment and append immutable reviews of original scope',async()=>{
  await storage(async()=>{
    const first = base()
    const entry = await follow(first)
    assert.equal(entry.original.note,null)
    first.rows[0].growth=99
    entry.original.run.rows[0].growth=88
    assert.equal(getHistory(first.id).original.run.rows[0].growth,2)
    assert.equal((await follow(first)).reviews.length,0)
    await assert.rejects(follow(first,note),/confirmed review/)
    const next=report([observed(2024),observed(2025),observed(2026)],2026)
    await confirm(first.id,next,note)
    await confirm(first.id,next,{text:'Private draft',exposure:'read',draft:true})
    const current=getHistory(first.id)
    assert.equal(listHistory().length,1)
    assert.deepEqual(current.reviews.map(r=>r.note),[note,{text:'Private draft',exposure:'read',draft:true}])
    assert.equal(current.original.run.end,2025)
    assert.equal(current.reviews[0].run.end,2026)
    await assert.rejects(confirm(first.id,report([],2026,'JPN')),/does not match/)
  })
})

test('private restore rejects other packages and incompatible id, scope, rows or history',async()=>{
  let older,newer
  await storage(async()=>{
    const entry=await follow(base())
    older=privateBackup()
    await confirm(entry.id,base(),note)
    newer=privateBackup()
    await assert.rejects(restorePrivate(JSON.stringify(base())),/Invalid private/)
    await assert.rejects(restorePrivate(JSON.stringify({schema:'mp-journal-1',histories:[]})),/Invalid private/)
    for(const mutate of [
      run=>{run.id='growth-jobs-1-JPN-1992-2025'},
      run=>{run.country='JPN'},
      run=>{run.end=2024},
      run=>{run.rows.push(observed(2026))},
      run=>{run.rows.push(observed(2025))},
      run=>{run.rows[0].previous='invalid'},
    ]){
      const invalid=JSON.parse(newer)
      mutate(invalid.histories[0].original.run)
      await assert.rejects(restorePrivate(JSON.stringify(invalid)),/Invalid private/)
    }
    const fork=JSON.parse(newer)
    fork.histories[0].reviews[0].note.text='Forked note'
    await assert.rejects(restorePrivate(JSON.stringify(fork)),/conflicting/)
    assert.equal(privateBackup(),newer)
  })
  await storage(async()=>{
    await restorePrivate(older)
    await restorePrivate(newer)
    await restorePrivate(older)
    assert.equal(privateBackup(),newer)
  })
})

test('quota errors and malformed storage preserve the entire earlier document',async()=>{
  await storage(async({state,block})=>{
    const original=await follow(base())
    const prior=privateBackup()
    block()
    await assert.rejects(confirm(original.id,base(),note),/quota/)
    await assert.rejects(follow(report([],2025,'JPN')),/quota/)
    await assert.rejects(restorePrivate(prior),/quota/)
    assert.equal(privateBackup(),prior)
    const key=[...state.keys()][0]
    state.set(key,'unreadable history')
    await assert.rejects(follow(base()))
    assert.equal(state.get(key),'unreadable history')
  })
})

test('factor restore checks the exact preview again under the write lock, without exposing private notes',async()=>{
  let imported
  await storage(async()=>{
    await follow(base(),note)
    imported=privateBackup()
  })
  await storage(async()=>{
    const preview=previewPrivate(imported)
    assert.equal(preview.added,1)
    assert.equal(listHistory().length,0)
    assert.ok(!JSON.stringify(preview).includes('My private observation'))
    await follow(report([],2025,'JPN'))
    await assert.rejects(preview.confirm(),/changed/)
    await previewPrivate(imported).confirm()
    assert.equal(listHistory().length,2)
    assert.equal(previewPrivate(imported).repeated,1)
    const before=privateBackup()
    const conflict=previewPrivate(imported.replace('My private observation','Changed'))
    assert.equal(conflict.conflicts,1)
    await assert.rejects(conflict.confirm(),/conflicting/)
    assert.equal(privateBackup(),before)
  })
})

test('coverage, flat new observations and simultaneous evidence changes stay distinct',()=>{
  const original=base()
  const same=report(original.rows.toReversed())
  assert.equal(compareRuns(original,same).status,'unchanged')
  assert.equal(compareRuns(original,null).status,'missing')
  assert.equal(compareRuns(original,new Error('offline')).status,'failed')
  assert.equal(compareRuns(original,report(original.rows,2025,'JPN')).status,'failed')
  const flat=compareRuns(original,report([...original.rows,observed(2026)],2026))
  assert.equal(flat.status,'flat')
  assert.deepEqual(flat.newYears,[2026])
  assert.deepEqual(flat.flatYears,[2026])
  const different=compareRuns(original,report([...original.rows,observed(2026,{inflation:9})],2026))
  assert.equal(different.status,'new')
  const combined=compareRuns(original,report([
    observed(2025,{unemployment:6,previous:5.75}),
    observed(2026,{unemployment:6,previous:5.75}),
    observed(2027,{growth:9}),
  ],2027))
  assert.deepEqual(combined,{
    status:'missing',newYears:[2026,2027],flatYears:[2026],
    revisedYears:[2025],missingYears:[2024],unchangedYears:[],
  })
  assert.equal(compareRuns(original,report([observed(2024),observed(2025,{previous:9})])).status,'revision')
})
