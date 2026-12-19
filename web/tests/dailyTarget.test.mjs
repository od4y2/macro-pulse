import test from 'node:test'
import assert from 'node:assert/strict'
import {dailyTarget,dailyHref,blindSample} from '../src/dailyModel.ts'

const edition='2026-12-19-120000-abcdef'
const entry={id:'nyfed:2026-12-17'}
const idea={id:'us-funding'}
const issue={edition,entries:[entry],links:[idea]}
test('Only identify one target in one exact edition',()=>{
  for(const [kind,target] of [['entry',entry],['idea',idea]]){
    const params=new URLSearchParams(dailyHref(edition,kind,target.id))
    assert.equal(dailyTarget(params,issue)[kind],target)
    assert.equal(dailyTarget(params,{...issue,edition:'other'}).error,'invalid')
    params.append('record',entry.id)
    assert.equal(dailyTarget(params,issue).error,'invalid')
  }
  const params=new URLSearchParams(dailyHref(edition,'entry',entry.id))
  for(const entries of [[],[entry,entry]])assert.equal(dailyTarget(params,{...issue,entries}).error,'missing')
  params.delete('edition')
  assert.equal(dailyTarget(params,issue).error,'invalid')
})
test('Blind comparison freezes equal arms and never infers publication times',()=>{
  const entries=['2026-12-08','2026-12-14T09:00Z','','2026-12-19T09:00+08:00','2026-12-19T09:00Z','2026-12-17T09:00Z']
    .map((published,i)=>({id:String(i),published}))
  const d={edition,entries,cutoff:'2026-12-19T12:00:00+08:00',rule_version:1,major:['0','1','2'],signals:['5']}
  const result=blindSample(d)
  assert.deepEqual(result.rule,[entries[1],entries[5]])
  assert.deepEqual(result.recent,[entries[3],entries[5]])
  assert.equal(result.sample.length,3)
  assert.equal(result.unknown.length,2)
  assert.equal(blindSample({...d,rule_version:undefined}).sample.length,0)
  assert.deepEqual(blindSample(d),result)
})
