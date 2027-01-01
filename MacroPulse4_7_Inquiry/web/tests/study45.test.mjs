import assert from 'node:assert/strict'
import {test} from 'node:test'
import {topicSeries} from '../src/home/topicModel.ts'
import {makeStudy,validStudy,studyPath,studyHref} from '../src/workspace/studyEvidence.ts'
import {studyAnswer,studyDetails,changedInputs} from '../src/workspace/studyReading.ts'
import {compareStudy} from '../src/workspace/studyReview.ts'
import {reviewFinding,reviewState,localReview} from '../src/workspace/findingReview.ts'
import {appendFinding,readFindings,findingKey,studyKey} from '../src/workspace/findingJournal.ts'
import {pack,inventory,previewTransfer,restoreTransfer} from '../src/workspace/transfer.ts'
import {reopen} from '../src/workspace/findingEvidence.ts'
import {rateEvidence} from '../src/research/annualGap.ts'
import {annualRates} from '../src/shared/evidence.ts'

const stamp={revision:null,retrieved:'2026-12-22T04:40:38.091240+00:00',batch_id:'123456789012xxxx'}
const iso='CHN',vintage='2026-09-10'
function snapshot(batch_id=stamp.batch_id){
  const cards=['cpi_inflation','gdp_real_growth','unemployment_rate','policy_rate_international'].map((indicator_id,i)=>{
    const [code,unit]=annualRates[indicator_id]??['WS_CBPOL','percent_per_annum']
    const provider=i===3?'bis':'world_bank'
    const points=Array.from({length:14},(_,j)=>({value:[j/10,j%3+1,6-j/10,3+j%2][i],period:(2012+j)+(i===3?'-12-01':'-01-01'),
      code,provider,vintage,evidence_label:'real'}))
    return {indicator_id,points,latest:{...points.at(-1),unit,frequency:i===3?'monthly':'annual',source:{system:provider,code}}}
  })
  return {...stamp,batch_id,economies:[{iso,cards}]}
}
const source=snapshot(),changed=snapshot('another-batch')
const clone=x=>JSON.parse(JSON.stringify(x))
const pair=2023
function jobs(batch,change=false){
  const levels=Array.from({length:20},(_,i)=>[2013+i,...[5+i/10,7+i/10+(i===6&&change?2:0)]
    .map(x=>[x,vintage,vintage,'2026-11-11','real'])])
  return {...batch,method:'labor-v1',country:iso,year:pair,issues:[],levels,
    timeline:levels.slice(1).map(([t],i)=>[t,.1,change&&i===5?2.1:change&&i===6?-1.9:.1]),
    inputs:[5.9,6,7.9,8].map((value,i)=>({
      value,vintage,version:vintage,retrieval_time:'2026-11-11',country_iso3:iso,frequency:'annual',
      unit:'percent',indicator_id:i<2?'unemployment_rate':'youth_unemployment_rate',period:2022+i%2+'-01-01',
      evidence_label:'real',source:{system:'world_bank',code:i<2?'SL.UEM.TOTL.ZS':'SL.UEM.1524.ZS'}
    })),changes:{headline:.1,youth:.1,gap:0},direction:'same',gaps:[2,2]}
}
const ratios={country:iso,method:'ilo-share-v1',share:'check',definition:'annual-%-ILOEST-15+-labor-force-vs-population',
  ...stamp,source:'2026-12-16',collected:'2026-12-20T06:35:17+00:00',
  codes:{u:'SL.UEM.TOTL.ZS',p:'SL.TLF.CACT.ZS',e:'SL.EMP.TOTL.SP.ZS'},
  rows:[{year:2023,u:4.67,p:65.83,e:62.756},{year:2024,u:4.59,p:64.91,e:61.931,issue:null,vintage,version:vintage,decline:true,exception:true}]}
const revived={...stamp,batch_id:'another-batch'}
function audit(d,s,wire,edited,updated,bad,failed){
  const stored=clone(d)
  assert(validStudy(stored))
  const a=compareStudy(stored,s,wire)
  assert.equal(a.kind,'unchanged')
  assert.equal(a.current.data.stamp.batch,'another-batch')
  const b=compareStudy(stored,edited,updated)
  assert.equal(b.kind,'revised')
  assert(changedInputs(stored,b.current.data,true).length)
  assert(['lost','incompatible'].includes(compareStudy(stored,bad,failed).kind))
  assert(!studyHref(d).includes('private'))
  const dirty=clone(d)
  dirty.rows[0].a+=.01
  assert(!validStudy(dirty))
  const forged=clone(d)
  forged.rows[0].inputs[0].period='2000-01-01'
  assert(!validStudy(forged))
  assert.deepEqual(clone(d),stored)
  return b
}
const job=makeStudy({topic:'jobs',country:iso,year:pair,end:2025,follow:true,jobs:jobs(stamp),snapshot:stamp})
const share=makeStudy({topic:'shares',country:iso,year:2024,shares:ratios,snapshot:stamp})
test('4.6 jobs archive · matching direction denominators, ties, tiny signs, incomplete history',()=>{
  const rows=[[0,1],[0,0],[1,2],[-3,-4],[2,1],[-1,-1],[null,null],[.001,-.001]]
    .map(([a,b],i)=>({year:2016+i,a,b}))
  const sample={...job,rows}
  for(const zh of [true,false]){
    const lines=studyDetails(sample,zh)
    assert.match(lines[1],/2\/4 \(2018, 2019\)/)
    assert.match(lines[2],/1\/7 \(2023\)/)
    assert.match(studyAnswer(sample,zh),zh?/差值变化.*-0.002/:/change in gap.*-0.002/)
    assert.match(studyDetails({...job,rows:rows.slice(0,2)},zh)[1],zh?/无符合条件的样本/:/No qualifying observations/)
    assert.equal(studyDetails({...job,rows:[rows[7]]},zh).length,2)
  }
})
test('J2 follow-latest and pinned end reopen differently for the same stored year',()=>{
  const last={...job,year:job.end}
  assert(validStudy(last))
  assert.equal(studyHref(last),'?story=jobs&country=CHN')
  assert.equal(studyHref({...last,follow:false}),'?story=jobs&country=CHN&year=2025')
  assert.match(studyPath(last,stamp),/country=CHN&year=2025/)
})
test('J2 full decade: 11 levels, 40 cells, original anchor, same numbers / historical change / broken timeline',()=>{
  assert.equal(job.rows.length,10)
  assert.equal(job.rows[0].inputs.length,4)
  assert.match(studyHref(job),/year=2023&jobEnd=2025&jobFollow=1/)
  const b=audit(job,revived,jobs(revived),revived,jobs(revived,true),revived,{...jobs(revived),timeline:[]})
  assert.deepEqual(b.revised,['2019','2020'])
  assert(!studyAnswer(job,true).includes('NaN'))
})
test('J6 frozen 2023/24 pair, six WDI cells, signed residual / meaningful revision / impossible identity',()=>{
  const p={...ratios,...revived}
  assert.deepEqual(share.rows.map(r=>[r.year,r.a,r.b]),[[2023,62.755739,.000261],[2024,61.930631,.000369]])
  const newer=clone(p)
  newer.rows[1].p=64
  newer.rows[1].e=61.062
  const invalid=clone(p)
  invalid.rows[0].e=63
  assert.deepEqual(audit(share,revived,p,revived,newer,revived,invalid).revised,['2024'])
  assert.match(studyPath(share,revived),/from=2023&through=2024/)
})
function topic(topic,alternate,s=source){
  const rows=topicSeries(s.economies[0],topic,2022,2013,alternate)
  return makeStudy({topic,iso,selected:2020,alternate,rows,snapshot:s})
}
for(const [name,alternatives,index] of [['prices',[true],0],['growth',[true,false],2],['rates',[true,false],3]])
  for(const alternate of alternatives)test(name+' alternate='+alternate+' · same values / revision / issuer mismatch with frozen inputs',()=>{
    const d=topic(name,alternate)
    const edit=snapshot('b'),bad=snapshot('b')
    edit.economies[0].cards[index].points[8].value+=.5
    bad.economies[0].cards[index].points[8].provider='mismatch'
    const b=audit(d,changed,undefined,edit,undefined,bad,undefined)
    assert(b.revised.includes('2020'))
    assert.equal(d.rows.length,10)
    assert.equal(d.rows[0].inputs.length,name==='prices'?1:name==='rates'?4:alternate?2:3)
    assert.match(studyHref(d),/year=2020&topicEnd=2022/)
    assert.equal(studyHref(d).includes('topicMode=1'),alternate)
    if(name==='prices'){
      let product=100
      for(let i=1;i<=10;i++){
        product*=1+i/1000
        assert.equal(d.rows[i-1].b,product)
      }
    }else if(name==='rates'){
      const first=d.rows[0]
      assert.equal(first.inputs[3].period.slice(0,4),alternate?'2015':'2014')
      assert.equal(first.a,1)
      assert.equal(first.b,alternate?-2:1)
    }else assert.equal(d.rows[0].b,alternate?5.9:-.1)
  })
test('an earlier CPI gap breaks the path, backfill is distinct from revision and consequent recalculation',()=>{
  const gap=snapshot()
  gap.economies[0].cards[0].points[4].value=null
  const old=topic('prices',true,gap)
  assert(validStudy(clone(old)))
  assert.equal(old.rows[8].b,null)
  const r=compareStudy(old,changed)
  assert.deepEqual(r.filled,['2016'])
  assert.equal(r.current.data.rows[8].b,topic('prices',true).rows[8].b)
})
const goal={intent:'mean',timeMode:'calendar'}
const m=(start,n)=>({countries:[iso,'JPN'],raw_unit:'percent_per_year',frequency:'annual',
  periods:Array.from({length:n},(_,i)=>String(start+i)),cells:[2,1].map(value=>Array.from({length:n},()=>({value,vintage,source:'World Bank FP.CPI.TOTL.ZG'})))})
const full=m(2016,10),short=m(2021,5),period={from:'2016',through:'2025'}
const original=rateEvidence(full,full.countries,'cpi_inflation',stamp,period,goal)
const trial=rateEvidence(short,full.countries,'cpi_inflation',stamp,{from:'2021',through:'2025'},
  {...goal,requested:5,ten:{timeMode:'calendar',period,years:full.periods,batch:stamp.batch_id.slice(0,12)}},full)
const draft=data=>({view:'private',condition:'private',question:'private',track:false,
  evidence:{kind:data.topic?'study':'gap',data}})
const disk=()=>{
  const data=new Map()
  globalThis.localStorage={getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,v)}
  return data
}
test('five-year fixed member review keeps the original ID and inputs, rank change, transfer and tamper rejection',async()=>{
  const data=disk()
  assert(await appendFinding(draft(original)))
  const baseline=data.get(findingKey)
  const v={...draft(trial),rank:true}
  assert(!await appendFinding({...v,rolling:true}))
  assert(await appendFinding(v))
  const [entry]=JSON.parse(data.get(studyKey))
  assert.notEqual(entry.id,JSON.parse(baseline)[0].id)
  assert.match(reopen(v.evidence),/mp_v=3/)
  assert.equal(reviewFinding(v,short,revived).kind,'unchanged')
  const changed=clone(short)
  changed.cells[1][3].value=10
  const review=reviewFinding(v,changed,revived)
  assert.equal(review.fixed.n,5)
  assert(review.switched&&review.delta.triggered)
  const state=reviewState(entry,review)
  assert(state.pending&&!state.reset)
  assert(await appendFinding({...v,reviewed:review.current},{entry,action:'maintain',event:state.event}))
  assert.equal(data.get(findingKey),baseline)
  assert.equal(inventory()[5],1)
  const file=JSON.parse(pack(['studies']))
  const altered=clone(file)
  altered.parts.studies[0].versions[0].evidence.data.origin.total.n=9
  assert.equal(previewTransfer(JSON.stringify(altered))[0].unrecognized,1)
})
test('excluded member revisions appear as background only, never count as an active event',()=>{
  const d=rateEvidence(full,full.countries,'cpi_inflation',stamp,period,{...goal,omit:'2018',sample:full.periods})
  const next=clone(full)
  next.cells[0][2].value=5
  const r=reviewFinding(draft(d),next,revived)
  assert.equal(r.kind,'unchanged')
  assert.equal(r.fixed.n,9)
  assert.match(r.background,/2018.*2 \/ 1 → 5 \/ 1/)
})
test('study versions: original, deferred, maintained, revised, rebased, withdrawn, quota, corruption, replay',async()=>{
  const store=disk(),v=draft(topic('growth',false))
  assert(await appendFinding(v))
  const edited=snapshot('next')
  edited.economies[0].cards[2].points[8].value=6
  const read=()=>readFindings()[0]
  const first=read().versions[0]
  assert(!localReview(read(),undefined))
  assert(!localReview(read(),{...edited,cached:true}))
  assert(!localReview(read(),{...edited,warning:'error'}))
  assert(localReview(read(),edited).pending)
  for(const action of ['defer','maintain','revise','rebase','withdraw']){
    const entry=read(),old=entry.versions.at(-1),{review:r,event}=localReview(entry,edited)
    const update={...v,view:action==='revise'?'revised':old.view,
      evidence:action==='rebase'?r.current:old.evidence,reviewed:action!=='rebase'&&r.kind==='revised'?r.current:undefined}
    assert(await appendFinding(update,{action,entry,event}))
    const state=localReview(read(),{...edited,batch_id:'unrelated'})
    if(action==='withdraw')assert(!state)
    else assert.equal(state.pending,action==='defer')
    assert.deepEqual(read().versions[0],first)
  }
  const file=pack(['studies']),raw=store.get(studyKey)
  assert.equal(read().versions.length,6)
  store.clear()
  const plan=previewTransfer(file)
  assert.equal(plan[0].added,1)
  localStorage.setItem=()=>{throw Error('quota')}
  assert.deepEqual(await restoreTransfer(plan),{done:[],failed:['studies']})
  localStorage.setItem=(k,v)=>store.set(k,v)
  assert.deepEqual(await restoreTransfer(previewTransfer(file)),{done:['studies'],failed:[]})
  assert.equal(store.get(studyKey),raw)
  const dirty=JSON.parse(file)
  dirty.parts.studies[0].versions[0].evidence.data.rule='study/2'
  store.set(studyKey,JSON.stringify(dirty.parts.studies))
  assert.equal(readFindings(),null)
  assert.equal(await appendFinding(v),false)
  assert.equal(store.get(studyKey),JSON.stringify(dirty.parts.studies))
})
test('clear history gap vs invented exclusion, original focus and one invalid document do not poison unrelated studies',async()=>{
  const d={...clone(job),originalYear:2025}
  const gap=d.rows[0]
  gap.a=gap.b=null
  gap.issue='missing'
  assert(!validStudy(d))
  gap.inputs[0]=null
  assert(validStudy(d))
  assert(!validStudy({...d,originalYear:2023}))
  const missing=clone(share)
  missing.rows[1].inputs[0].version='other'
  assert(!validStudy(missing))
  const store=disk()
  store.set(findingKey,'damaged')
  assert(await appendFinding(draft(d)))
  assert.deepEqual(readFindings().map(e=>e.versions[0].evidence.data.originalYear),[2025])
  assert(readFindings().partial)
  assert.equal(store.get(findingKey),'damaged')
})
test('deferred public check: one in-flight query, loss then retry, stale completions and explicit overview reload',async t=>{
  const {checkStudy,studyCheck}=await import('../src/workspace/studyReview.ts')
  const calls=[]
  t.mock.method(globalThis,'fetch',(url,options)=>new Promise(resolve=>{calls.push({url,options,resolve})}))
  const s=snapshot('retry')
  const entry={id:'private',versions:[{id:'private',...draft(share),action:'initial'}]}
  checkStudy(share,s)
  checkStudy(share,s)
  assert.equal(calls.length,1)
  assert.equal(calls[0].options.headers['X-MacroPulse-Batch'],'retry')
  assert.doesNotMatch(calls[0].url,/private/)
  const respond=async(i,value,status=200)=>{
    calls[i].resolve(Response.json(value,{status}))
    await new Promise(setImmediate)
  }
  await respond(0,{},503)
  assert(!localReview(entry,s))
  checkStudy(share,s)
  checkStudy(share,s,true)
  await respond(2,{...ratios,batch_id:'retry'})
  await respond(1,{...ratios,batch_id:'stale'})
  assert.equal(localReview(entry,s).review.kind,'unchanged')
  const prices=topic('prices',true)
  checkStudy(prices,s)
  assert.equal(calls.length,3)
  checkStudy(prices,s,true)
  assert(studyCheck(prices,s).pending)
  assert.match(calls[3].url,/^\/api\/overview\?metric=/)
  await respond(3,s)
  assert.equal(studyCheck(prices,s).wire.batch_id,'retry')
})
test('No qualifying price, growth or policy cases never print a 0/0 ratio',async()=>{
  const {studyDetails}=await import('../src/workspace/studyReading.ts')
  const rates=topic('rates',true)
  for(const r of rates.rows)r.a=-1
  const prices=topic('prices',true)
  for(const en of [false,true])for(const d of [rates,prices]){
    const copy=studyDetails(d,!en).join(' ')
    assert(!copy.includes('0/0'))
    assert(copy.includes(en?'No qualifying observations':'无符合条件的样本'))
  }
})
test('Nonpositive growth years leave no cases for the positive-output claim',async()=>{
  const {studyDetails}=await import('../src/workspace/studyReading.ts')
  const d=topic('growth',false)
  for(const r of d.rows)r.a=0
  assert.match(studyDetails(d,true).join(' '),/无符合条件的样本/)
  assert.match(studyDetails(d,false).join(' '),/No qualifying observations/)
})
