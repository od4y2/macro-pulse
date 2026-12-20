import test from 'node:test'
import assert from 'node:assert/strict'
import {dailyTarget,dailyHref,blindSample,archiveDate,archiveCandidates,recentArchiveReadings} from '../src/dailyModel.ts'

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

test('archived readings retain source units and observation dates without duplicating providers',()=>{
  const row={id:'1',day:'2026-12-18',org:'A',region:'美国',metric:'ust',urls:['https://example.org'],
    metrics:[['两年期美国国债收益率','4.81%'],['十年期美国国债收益率','4.98%']]}
  const older={...row,id:'2',day:'2026-12-17'}
  const second={...older,id:'3',org:'B',metric:'sofr',metrics:[['有担保隔夜融资利率','3.5%']]}
  const third={...older,id:'4',org:'C',region:'中国',metric:'breadth',period:'2026-12-10',metrics:[['上涨占比','38%']]}
  const input=[older,row,second,third]
  const result=recentArchiveReadings(input)
  assert.deepEqual(result.map(r=>[r.entry.id,r.quantity]),[['1','4.98%'],['4','38%'],['3','3.5%']])
  assert.equal(result[1].entry.period,third.period)
  assert.equal(input[0],older)
  for(const patch of [{warning:'gap'},{provisional:true},{urls:[]},{metrics:[]},{day:''}]){
    assert.deepEqual(recentArchiveReadings([{...row,...patch}]),[])
  }
})

test('retained entries cannot acquire a publication date or hide a provisional value',()=>{
  const entry={id:'1',metric:'wages',day:'2026-06-10',org:'A',urls:['https://example.org'],stale:true}
  assert.deepEqual(archiveDate(entry),{date:entry.day,kind:'record'})
  assert.deepEqual(archiveDate({...entry,published:'2026-06-09T10:00:00+02:00'}),{date:'2026-06-09',kind:'publication'})
  assert.deepEqual(archiveDate({...entry,period:'2026-05'}),{date:'2026-05',kind:'observation'})
  assert.deepEqual(archiveCandidates([{...entry,provisional:true}]),[])
})
