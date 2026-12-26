import assert from 'node:assert/strict'
import test from 'node:test'
import {backupOf, localDesk, mergeBackup, readBackup, researchResultKey} from '../src/workspace/deskModel.ts'
import {saveResearch, editDesk, restoreBackup} from '../src/workspace/desk.ts'

const key='macropulse.personal.desk.v2'
const plan={
  kind:'employment',question:'失业率如何变化？',options:{country:'USA',year:'2023',source_codes:'U · Y'},
  route:'?page=research&guide=1&topic=labor&country=USA&draftYear=2023',
  version:{batch_id:'a',configuration:'labor-1',retrieved:'2026-01-01T00:00:00Z'},
}
const english={...plan,question:'Has unemployment changed?',options:{year:2023,source_codes:'Y·U',country:'USA'},
  version:{...plan.version,retrieved:'2026-02-01T00:00:00Z'}}

test('normalized keys exclude presentation but keep scope, units, source and result identifiers',()=>{
  assert.equal(researchResultKey(plan),researchResultKey(english))
  for(const version of [{configuration:'labor-2'},{batch_id:'b'},{upstream:'release2'},{sample_id:'2'},{research_run_id:'r'}]){
    assert.notEqual(researchResultKey(plan),researchResultKey({...plan,version:{...plan.version,...version}}))
  }
  for(const options of [{year:2024},{country:'CAN'},{unit:'points'},{source_codes:'Z'}]){
    assert.notEqual(researchResultKey(plan),researchResultKey({...plan,options:{...plan.options,...options}}))
  }
})

test('lock scopes all workspace mutations, re-reads external edits, and leaves private judgments untouched',async()=>{
  const storage=new Map([['macropulse.journal.v1','private words']])
  let writes=0,locks=0,tail=Promise.resolve()
  globalThis.localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>{writes++;storage.set(k,v)}}
  globalThis.window={navigator:{locks:{request(k,task){
    assert.equal(k,key)
    locks++
    return tail=tail.then(task)
  }}}}
  const [first,second]=await Promise.all([saveResearch(plan),saveResearch(english)])
  assert.equal(second.existing,true)
  assert.deepEqual(second.saved,first.saved)
  assert.equal(writes,1)
  const external=JSON.parse(storage.get(key))
  external.research[0].name='Renamed'
  storage.set(key,JSON.stringify(external))
  const repeated=await saveResearch(english)
  assert.equal(repeated.saved.name,'Renamed')
  assert.equal(repeated.saved.savedAt,first.saved.savedAt)
  assert.equal(writes,1)
  const next=await saveResearch({...english,version:{...english.version,batch_id:'b'}})
  assert.notEqual(next.saved.id,first.saved.id)
  assert.equal(JSON.parse(storage.get(key)).research.length,2)
  const backup=readBackup(backupOf(external))
  await editDesk(data=>({...data,research:[]}))
  const before=mergeBackup(localDesk(JSON.parse(storage.get(key))),backup)
  assert.equal((await restoreBackup(backup,before)).done,true)
  assert.deepEqual((await saveResearch(plan)).saved,repeated.saved)
  assert.equal(locks,7)
  assert.equal(storage.get('macropulse.journal.v1'),'private words')
})

test('restore accepts old records, warns on renamed duplicates, never replaces a local version',()=>{
  const legacy={...plan,id:'old',name:'My title',savedAt:'2025-01-01T00:00:00.000Z'}
  const desk=localDesk({version:1,countries:[],research:[legacy]})
  const input=readBackup(backupOf({...desk,research:[{...legacy,id:'other'},{...legacy,id:'third',name:'Different'}]}))
  const preview=mergeBackup(desk,input)
  assert.deepEqual([preview.added,preview.repeated,preview.conflicts],[0,1,1])
  assert.deepEqual(preview.data.research,desk.research)
})
