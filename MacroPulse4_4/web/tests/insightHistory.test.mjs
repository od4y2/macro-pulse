import test from 'node:test'
import assert from 'node:assert/strict'
import {archiveInsights,compareInsights,insightVersion,readLaborArchive} from '../src/workspace/insightHistory.ts'
import {follow,confirm,privateBackup,savedAnalysis} from '../src/research/factors/factorHistory.ts'

const snapshot={country:'USA',start:2022,end:2023,definition:'annual',rules:'jobs-1',batch:'b',
  source:'wdi',collected:null,finding:'labor',years:[2023],focus:2023,exceptions:[],declines:[2023],
  unusual:[],candidates:[],split:null,issue:null,
  facts:{'u.2022':5,'u.2023':4.5,'e.2022':61.75,'e.2023':61.12}}
const saved=archiveInsights({insights:snapshot})
test('history separates observations, revisions, definition, rule and text changes',()=>{
  for(const [patch,kind,news] of [
    [{facts:{...snapshot.facts,'u.2023':4}},'revision',true],
    [{end:2024,facts:{...snapshot.facts,'u.2024':3}},'new',true],
    [{definition:'ages 15–24'},'definition',false],
    [{country:'JPN'},'definition',false],
    [{rules:'jobs-2'},'rules',false],
    [{batch:'next'},'same',false],
    [{facts:{}},'missing',false],
  ]){
    const result=compareInsights(saved,{...saved,snapshot:{...snapshot,...patch}})
    assert.deepEqual([result.kind,result.economics],[kind,news])
  }
  const rendered={...saved,summary:['Other','Wording']}
  assert.deepEqual(insightVersion(saved),insightVersion(rendered))
  assert.equal(compareInsights(saved,rendered).kind,'wording')
  assert.equal(compareInsights(saved,rendered).economics,false)
})
test('missing evidence leads a mixed update while all revisions and additions remain visible',()=>{
  const {['e.2022']:missing,...facts}=snapshot.facts
  const current={...snapshot,rules:'jobs-2',issue:'gap',facts:{...facts,'u.2023':0,'p.2023':56}}
  const after={summary:['修改','Changed'],snapshot:current}
  assert.deepEqual(compareInsights(saved,after),{
    kind:'missing',revised:['u.2023'],added:['p.2023'],missing:['e.2022'],economics:true,ruleChange:true,
  })
  current.facts['e.2022']=missing
  assert.equal(compareInsights(saved,after).kind,'revision')
  current.facts=snapshot.facts
  assert.equal(compareInsights(saved,after).kind,'rules')
  current.rules=snapshot.rules
  assert.equal(compareInsights(saved,after).kind,'coverage')
})
test('only bind the exact original country, batch, and period with no future evidence',()=>{
  assert.deepEqual(readLaborArchive(saved,'USA',2023,'b'),saved)
  for(const args of [['JPN',2023,'b'],['USA',2024,'b'],['USA',2023,'bad']]){
    assert.equal(readLaborArchive(saved,...args),null)
  }
  assert.equal(archiveInsights({insights:{...snapshot,facts:{'u.2024':1}}}),undefined)
})
test('factor history freezes original explanation alongside the original data when revised',async()=>{
  const storage=new Map()
  globalThis.localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)}
  const run={schema:'mp-factors-1',country:'USA',start:2022,end:2023,id:'growth-jobs-1-USA-2022-2023',
    retrieved:'2025-11-01T00:00:00Z',revision:null,batch_id:'b',rows:[],insights:{...snapshot,finding:'factors'}}
  const {original}=await follow(run)
  run.insights.exceptions=[2023]
  run.insights.facts={...snapshot.facts,'e.2023':62}
  await confirm(run.id,run)
  const [history]=JSON.parse(privateBackup()).histories
  assert.deepEqual(history.original,original)
  assert.notDeepEqual(savedAnalysis(history.original).summary,savedAnalysis(history.reviews[0]).summary)
  assert.equal(savedAnalysis({...original,summary:undefined}),undefined)
})

test('labor backup retains summary and versions, rejects mismatched evidence, leaves legacy plans readable',async()=>{
  const {backupOf,localDesk,readBackup,readResearch,researchResultKey}=await import('../src/workspace/deskModel.ts')
  const draft={id:'old',name:'My plan',question:'Labor',kind:'employment',savedAt:'2025-01-01T00:00:00Z',
    options:{country:'USA',year:2023},version:{batch_id:'b'},route:'?page=research&guide=1&topic=labor&country=USA&draftYear=2023'}
  assert.ok(readResearch(draft))
  const row={...draft,analysis:saved}
  const restored=readBackup(backupOf({...localDesk(null),research:[row]})).research[0]
  assert.deepEqual(restored.analysis,saved)
  assert.notEqual(researchResultKey(restored),researchResultKey(draft))
  assert.equal(readResearch({...row,version:{batch_id:'other'}}),null)
  const revised=archiveInsights({insights:{...snapshot,facts:{...snapshot.facts,'u.2023':4.1}}})
  assert.notEqual(researchResultKey(row),researchResultKey({...row,analysis:revised}))
  assert.equal(restored.analysis.snapshot.facts['u.2023'],4.5)
})
