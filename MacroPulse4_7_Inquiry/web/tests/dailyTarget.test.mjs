import test from 'node:test'
import assert from 'node:assert/strict'
import {dailyTarget,dailyHref,blindSample,archiveDate,recentArchiveReadings,policyTarget,sinceEvents} from '../src/daily/dailyModel.ts'
import {rememberDailyView,readDailyView} from '../src/daily/dailyContext.ts'

const edition='2026-12-19-120000-abcdef'
const entry={id:'nyfed:2026-12-17'}
const idea={id:'us-funding'}
const issue={edition,entries:[entry],links:[idea]}
test('since reading links point to the first reporting edition and exclude reissued versions already read',()=>{
  const original=['fed','a','v1',false,'Initial']
  const correction=['fed','a','v2',true,'Correction']
  const fresh=['fed','b','v1',false,'New release']
  const report=sinceEvents([
    {edition:'03',changes:[fresh,['fed','a','v2',false,'Reprint'],original]},
    {edition:'02',changes:[correction]},
    {edition:'01',changes:[original]},
  ],'01')
  assert.deepEqual(report,{partial:false,revised:1,rows:[
    {edition:'03',entry:fresh},{edition:'02',entry:correction},
  ]})
})
test('since reading distinguishes an empty verified interval from missing, older, and unverified archives',()=>{
  const latest={edition:'03',changes:[]}
  const old={edition:'01',changes:[['x','y','v1',false]]}
  const empty={rows:[],revised:0,partial:false}
  assert.deepEqual(sinceEvents([latest,old],'01'),empty)
  assert.deepEqual(sinceEvents([latest,old],'02'),{...empty,partial:true})
  assert.deepEqual(sinceEvents([latest,{edition:'02',incomplete:true,changes:[]},old],'01'),{...empty,partial:true})
  const damaged={...old,incomplete:true}
  assert.deepEqual(sinceEvents([latest,{...damaged,changes:[]}],'01'),{...empty,partial:true})
  assert.deepEqual(sinceEvents([{...latest,changes:old.changes},damaged],'01'),{...empty,partial:true})
})
test('Policy links follow edition evidence, and a disabled view cannot be restored',()=>{
  const policy={decisions:[{id:'fed',ideas:[idea.id]}],windows:[{fx:'fx',ust:'ust',ideas:[],roles:{fed:'背景'}}]}
  assert.deepEqual(policyTarget(policy,entry.id,[idea.id]),{decision:'fed',window:'fx'})
  assert.equal(policyTarget(policy,'ppi',['cn-prices']),undefined)
  const params=new URLSearchParams(dailyHref(edition,'entry',entry.id))
  rememberDailyView({edition,kind:'entry',id:entry.id},{section:'政策观察',policyWindow:'unknown',policyBank:'fed'})
  assert.equal(readDailyView(params,issue),undefined)
  assert.equal(readDailyView(params,{...issue,policy}).policyWindow,undefined)
})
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

test('archive dates prefer the observation period, then publication, then record date',()=>{
  const entry={id:'1',metric:'wages',day:'2026-06-10',org:'A',urls:['https://example.org'],stale:true}
  const published={...entry,published:'2026-06-09T10:00:00+02:00'}
  assert.deepEqual(archiveDate(entry),{date:entry.day,kind:'record'})
  assert.deepEqual(archiveDate(published),{date:'2026-06-09',kind:'publication'})
  assert.deepEqual(archiveDate({...published,period:'2026-05'}),{date:'2026-05',kind:'observation'})
})

test('Daily series and scroll position stay with the original edition, record and library',()=>{
  const params=new URLSearchParams(dailyHref(edition,'entry',entry.id))
  const view={section:'全部资料',text:'SOFR',filters:{region:'美国'},expanded:'',series:'open',outcome:'repeated',rowTop:183.5}
  const ref={edition,kind:'entry',id:entry.id}
  rememberDailyView(ref,view)
  const other={id:'nyfed:2026-12-16'}
  const local={...issue,entries:[{...entry,region:'美国'},other]}
  assert.deepEqual(readDailyView(params,local),view)
  assert.equal(readDailyView(new URLSearchParams(),local),undefined)
  const later=new URLSearchParams(dailyHref('other','entry',entry.id))
  assert.equal(readDailyView(later,{...local,edition:'other'}),undefined)
  assert.equal(readDailyView(new URLSearchParams(dailyHref(edition,'entry',other.id)),local),undefined)
  assert.equal(readDailyView(new URLSearchParams(dailyHref(edition,'idea',idea.id)),local),undefined)
  rememberDailyView(ref,{...view,section:'跟踪'})
  const restored=readDailyView(params,local)
  assert.equal(restored.rowTop,undefined)
  assert.equal(restored.series,undefined)
  assert.equal(restored.outcome,undefined)
})

test('invalid scroll offsets and inherited outcome names do not discard valid search state',()=>{
  const ref={edition,kind:'entry',id:entry.id}
  const params=new URLSearchParams(dailyHref(edition,'entry',entry.id))
  const view={section:'全部资料',filters:{},text:'SOFR',series:'closed',expanded:''}
  for(const invalid of [{outcome:'toString'},{rowTop:-23},{rowTop:'10'},{rowTop:null}]){
    rememberDailyView(ref,{...view,...invalid})
    assert.deepEqual(readDailyView(params,issue),{...view,rowTop:undefined})
  }
})
