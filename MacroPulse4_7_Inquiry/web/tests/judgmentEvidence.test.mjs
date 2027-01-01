import test from 'node:test'
import assert from 'node:assert/strict'
import {fromDaily, fromLabor, isOriginalClaim, packetId, reviewDaily} from '../src/workspace/judgmentEvidence.ts'
import {ruleAdvice} from '../src/workspace/judgmentAdvisor.ts'

const batch={batch_id:'local',revision:null,retrieved:'2026-12-19T11:42:25.587074+00:00'}
const snapshot={...batch,cached:false,economies:[{iso:'CHN',cards:[]}]}
function rates(values=[4.98,4.67,14.673,15.562]) {
  const [a,b,c,d]=values
  const inputs=values.map((value,i)=>({
    indicator_id:i<2?'unemployment_rate':'youth_unemployment_rate',country_iso3:'CHN',
    period:(2022+i%2)+'-01-01',value,unit:'percent',frequency:'annual',vintage:'2026-09-10',
    quality_grade:'A',evidence_label:'observed',publication:null,retrieval_time:null,
    source:{system:'world_bank',code:i<2?'SL.UEM.TOTL.ZS':'SL.UEM.1524.ZS'},
  }))
  const round=x=>Number(x.toFixed(4))
  const headline=round(b-a),youth=round(d-c)
  return {...batch,method:'labor-v1',country:'CHN',year:2023,inputs,issues:[],
    gaps:[round(c-a),round(d-b)],changes:{headline,youth,gap:round(youth-headline)},
    direction:!headline||!youth?'flat':headline*youth<0?'opposite':'same'}
}

test('E01 E05 · traceable annual inputs, local-only replay, stable identity',()=>{
  const raw=rates()
  const p=fromLabor(raw,snapshot)
  assert.equal(p.state,'observed')
  assert.equal(p.remoteEligible,false)
  assert.match(p.facts.K1[0],/−0.310.*\+0.889/)
  assert.match(p.facts.K2[1],/9.693.*10.892.*\+1.199/)
  assert.match(p.facts.E1[0],/SL\.UEM\.TOTL\.ZS/)
  assert.match(p.facts.E2[0],/SL\.UEM\.1524\.ZS/)
  assert.match(p.use[0],/首发值未核实.*上游未锁定/)
  assert.equal(p.metadata.period,'2022–2023')
  assert.equal(p.metadata.vintage,'2026-09-10')
  assert.equal(p.metadata.published1,'')
  assert.equal(ruleAdvice(p).selection.challenge,'C1')
  raw.inputs.reverse()
  assert.equal(fromLabor(raw,snapshot).packet_id,p.packet_id)
  const cached=fromLabor(raw,{...snapshot,cached:true})
  assert.notEqual(cached.packet_id,p.packet_id)
  assert.match(cached.use[1],/Cached/)
  assert.equal(packetId({a:1,b:2}),packetId({b:2,a:1}))
})

test('E02 · a widening gap does not imply opposite directions',()=>{
  const p=fromLabor(rates([5,4,12,11.5]),snapshot)
  assert.equal(ruleAdvice(p).selection.challenge,null)
  assert.match(p.options.judgment.J1.text[0],/总体下降，青年下降/)
  assert.match(p.facts.K2[0],/扩大.*\+0.500/)
  const flat=fromLabor(rates([5,4,12,12]),snapshot)
  assert.match(flat.options.challenge.C1.text[0],/青年失业率不变/)
  const head=fromLabor(rates([5,6,12,11]),snapshot)
  assert.match(head.options.challenge.C1.text[0],/总体失业率上升/)
})

test('E03 · missing, mixed or inconsistent cells do not carry over a conclusion',()=>{
  for(const mutate of [
    d=>d.inputs.pop(),d=>d.inputs[0].frequency='monthly',d=>d.inputs[0].unit='percent_per_annum',
    d=>d.inputs[3].country_iso3='USA',d=>d.inputs[0].period='2021-01-01',
    d=>d.inputs[1].vintage='2026-09-11',d=>d.inputs[1].source.code='SL.UEM.1524.ZS',
    d=>d.batch_id='other',d=>d.inputs[2].batch_id='other',d=>d.changes.gap=0,
    d=>d.changes.youth=NaN,d=>d.direction='same',d=>d.issues=[{period:'2022',reason:'conflict'}],
  ]){
    const d=rates()
    mutate(d)
    const p=fromLabor(d,snapshot)
    assert.equal(p.state,'blocked',String(mutate))
    assert.ok(p.blocked[0]&&p.blocked[1])
    assert.equal(ruleAdvice(p),null)
    assert.match(p.route,/country=CHN&laborYear=2023/)
  }
})

// Synthetic DailyReview records stand in for the existing Python replay.
// The browser is only allowed to report a matching published direction.
const date=n=>'2026-12-'+n
const edition=n=>date(n)+'-120000-abcdef'
const cutoff=n=>date(n)+'T12:00:00+08:00'
const route=(d,entry)=>'?'+new URLSearchParams({page:'research',edition:d.edition,...(entry?
  {record:entry.id,linkedIdea:'us-funding'}:{idea:'us-funding'})})
const packet=d=>fromDaily(d,undefined,d.links[0],route(d))
function issue(tails=[],state='待验证',gap,n=22){
  function row(day,tail,source='nyfed'){
    return {id:source+':'+day,source,region:'美国',metric:source==='fed'?'policy':'sofr',day,
      values:source==='fed'?{change:25}:{rate:4,tail,change:1,threshold:day>date(17)?12:9},
      published:'',stale:false,badge:'新增',version:'v1',urls:['https://example.org'],title:'美国隔夜融资利率的高价端'}
  }
  const first=[row('2026-12-09',0,'fed'),row('2026-12-09',8),row(date(17),7)]
  const origin=first.map(e=>e.id)
  const after=tails.map((tail,i)=>row(date([18,21,22][i]),tail))
  const days=after.map(e=>({id:e.id,day:e.day,tail:e.values.tail,change:1}))
  const evidence=[...origin,...days.map(v=>v.id)]
  const idea={id:'us-funding',origin,evidence:origin,as_of:date(19),through:date(19),state:'待验证',test:{day:date(17),limit:9},
    title:'美联储决议后，高价回购与一般交易的利差会扩大吗？',
    hypothesis:'美联储公布决议。从 12-09 到 12-17，SOFR 变动 +26 个基点，第 99 百分位与 SOFR 的利差从 8 变为 7 个基点。若只是利率整体调整，利差就不应持续扩大。',
    support:'随后三个有效日，高价端利差均不超过 9 个基点（本次观察前 60 个有效日的第 90 百分位）。',
    weaken:'三天中至少两天利差高于 9 个基点，且当天 SOFR 变动不超过 2 个基点。'}
  const start={edition:edition(19),through:date(19),cutoff:cutoff(19),days:[],evidence:origin,
    state:'待验证',archivedState:'待验证',fingerprint:'a'.repeat(64)}
  const end={edition:edition(n),through:date(n),cutoff:cutoff(n),days,evidence,gap,state,archivedState:state,fingerprint:'b'.repeat(64)}
  const reviews=n===19?[start]:[start,end]
  return {edition:edition(n),cutoff:cutoff(n),rule_version:1,entries:[...first,...after],
    links:[{...idea,through:date(n),evidence,state}],sources:['fed','nyfed'].map(key=>({key,status:'正常'})),
    timelines:[{...idea,rule_version:1,edition:edition(19),editions:reviews.map(r=>r.edition),reviews}]}
}
const original=()=>issue([],'待验证',undefined,19)

test('E04 · bind one edition and an actual citation, retain unknown release precision',()=>{
  const d=original(),entry=d.entries[2],idea=d.links[0]
  const p=fromDaily(d,entry,idea,route(d,entry))
  assert.equal(p.state,'waiting')
  assert.equal(p.metadata.id,entry.id)
  assert.equal(p.metadata.linked_idea,idea.id)
  assert.equal(p.metadata.published,'')
  assert.equal(p.rule.limit,9)
  assert.equal(ruleAdvice(p).selection.challenge,null)
  assert.match(p.facts.K1[0],/0\/3/)
  assert.match(p.target[0],/不应持续扩大/)
  assert.match(p.question[0],/会扩大吗/)
  assert.equal(p.remoteEligible,false)
  for(const url of [route(d),route(d,entry)+'&idea=us-funding',route(d,entry).replace('120000','120001'),
    route(d,entry)+'&reason=private',route(d,entry)+'&edition='+d.edition]){
    const bad=fromDaily(d,entry,idea,url)
    assert.equal(bad.state,'blocked')
    assert.ok(!JSON.stringify(bad).includes('private'))
  }
  const noLink={...idea,evidence:[]}
  assert.equal(fromDaily({...d,links:[noLink]},entry,noLink,route(d,entry)).state,'blocked')
  assert.equal(fromDaily(d,entry,undefined,route(d,entry).split('&linkedIdea')[0]).state,'blocked')
  for(const mutate of [
    x=>x.links[0].hypothesis='每天都走高',x=>x.links[0].test.limit=12,
    x=>x.entries[0].published=date(19),x=>x.entries[1].published=date(19)+'T10:00:00Z',
    x=>x.entries[2].stale=true,x=>x.cutoff=date(19),x=>x.timelines=[],
    x=>x.links.push({...x.links[0]}),x=>x.entries[2].values.threshold=12,
  ]){
    const wrong=original()
    mutate(wrong)
    assert.equal(packet(wrong).state,'blocked',String(mutate))
  }
})

test('T01 T02 · pending, duplicates, weekend, expiration and no publication',()=>{
  const p=packet(original())
  assert.equal(reviewDaily(p,original()).status,'waiting')
  assert.equal(reviewDaily(packet(ratesIssue()),original()).status,'manual')
  function ratesIssue(){const d=original();d.links[0].hypothesis='每天都走高';return d}
  const two=issue([10,10])
  two.entries.push({...two.entries[3]})
  assert.equal(reviewDaily(p,two).status,'waiting')
  assert.equal(reviewDaily(p,issue([10,10,10])).direction,'none')
  assert.equal(reviewDaily(p,issue([10,10],'削弱')).direction,'none')
  for(const n of [18,19,20,26]){
    const d=issue([10,10,10],'削弱',undefined,27)
    const v=d.timelines[0].reviews[1].days[1]
    v.day=date(n)
    assert.equal(reviewDaily(p,d).direction,'none')
  }
  assert.equal(reviewDaily(p,issue([],'已过期','expired',27)).status,'expired')
})

test('T03 T05 · only matching archived reviews, stable identity across entry points and refresh',()=>{
  const d=original(), p=packet(d), e=d.entries[2]
  const viaEntry=fromDaily(d,e,d.links[0],route(d,e))
  for(const [tails,state,direction] of [[[9,9,9],'支持','support'],[[10,10,10],'削弱','weaken'],[[10,8,8],'证据混合','mixed']]){
    const latest=issue(tails,state)
    const reviewed=packet(latest)
    assert.equal(reviewed.state,'reviewed')
    assert.ok(!reviewed.rule)
    assert.equal(!!ruleAdvice(reviewed).selection.challenge,direction==='weaken')
    const event=reviewDaily(p,latest)
    assert.equal(event.status,'ready')
    assert.equal(event.direction,direction)
    assert.match(event.detail[0],/原线 9 个基点/)
    assert.equal(event.evidence.length,3)
    assert.equal(event.id,reviewDaily(viaEntry,latest).id)
    for(let i=0;i<3;i++)assert.deepEqual(reviewDaily(p,structuredClone(latest)),event)
    latest.timelines[0].reviews[1].archivedState='待验证'
    const conflict=reviewDaily(p,latest)
    assert.equal(conflict.direction,'none')
    assert.match(conflict.detail[0],/待验证/)
  }
})

test('T04 · later evidence cannot retroactively establish visibility in the first issue',()=>{
  const retro=issue([10,10,10],'削弱')
  retro.entries[0].published='2026-12-21T10:00:00+08:00'
  assert.equal(packet(retro).state,'blocked')
  assert.equal(reviewDaily(packet(original()),retro).direction,'none')
})

test('T04 · revisions, changed thresholds, reused topics, missing sources and past cutoffs',()=>{
  const p=packet(original())
  const revision=issue([10,10,10],'待复核','revision')
  revision.entries[2].values.tail=11
  const change=reviewDaily(p,revision)
  assert.equal(change.status,'revision')
  assert.match(change.evidence.join(),/tail 7.*→.*tail 11/)
  const moved=issue([10,10,10],'待复核','rule')
  moved.links[0].test={day:date(17),limit:12}
  assert.match(reviewDaily(p,moved).evidence.join(),/9 bp.*12 bp/)
  const reused=issue([10,10,10],'削弱')
  reused.links[0].hypothesis='每天都走高'
  assert.equal(reviewDaily(p,reused).direction,'none')
  assert.equal(reviewDaily(p,issue([],'资料不足','source')).status,'missing')
  const back=original()
  back.timelines[0]=issue([10,10,10],'削弱').timelines[0]
  assert.deepEqual(reviewDaily(p,back),reviewDaily(p,original()))
  assert.deepEqual(packet(back),p)
  assert.equal(p.rule.limit,9)
})

test('E03 E05 · reject contradictory vintage, ingestion, and release times at full precision',()=>{
  const d=rates()
  d.inputs.forEach(row=>row.vintage='2030-01-01')
  assert.equal(fromLabor(d,snapshot).state,'blocked')
  const later='2026-12-19T19:42:25.587075+08:00'
  for(const [publication,retrieval_time] of [
    [null,later],[later,batch.retrieved],[batch.retrieved,batch.retrieved],
    [later,null],['2026-02-30T12:00Z',batch.retrieved],
  ]){
    const raw=rates()
    Object.assign(raw.inputs[1],{publication,retrieval_time})
    assert.equal(fromLabor(raw,snapshot).state,'blocked')
  }
  const valid=rates()
  Object.assign(valid.inputs[1],{publication:'2026-12-19T11:42:25.587073Z',retrieval_time:'2026-12-19 11:42:25.587074'})
  assert.equal(fromLabor(valid,snapshot).state,'observed')
})

test('T04 · revision status never exposes unverifiable or post-cutoff rows',()=>{
  const p=packet(original())
  for(const mutate of [
    (d,r)=>r.days.push({day:'2031-01-01',id:'nyfed:2031-01-01',tail:1234,change:1}),
    d=>d.entries[3].published='2026-12-22T04:00:00.000001Z',
    d=>d.entries[3].stale=true,
    d=>d.entries[3].values.tail=1234,
    d=>d.entries.pop(),
  ]){
    const d=issue([10,10,10],'待复核','revision')
    mutate(d,d.timelines[0].reviews[1])
    const result=reviewDaily(p,d)
    assert.equal(result.status,'revision')
    assert.deepEqual(result.evidence,[])
  }
  const d=issue([],'待复核','revision',23)
  Object.assign(d.entries[2],{published:'2026-12-22T12:01:00+08:00',version:'too-late'})
  d.timelines[0].reviews[1].edition=edition(22)
  d.timelines[0].reviews[1].cutoff=cutoff(22)
  d.timelines[0].reviews[1].through=date(22)
  assert.deepEqual(reviewDaily(p,d).evidence,[])
})

test('T01 · only the exact bilingual claim can bind, even after resealing a changed packet',()=>{
  const p=packet(original())
  assert.ok(isOriginalClaim(p))
  for(const mutate of [x=>x.target[0]='每天都走高',x=>x.target[1]='Always rises',x=>x.rule.idea='us-jobs']){
    const edited=structuredClone(p)
    mutate(edited)
    edited.packet_id=packetId({...edited,packet_id:''})
    assert.equal(isOriginalClaim(edited),false)
    assert.equal(reviewDaily(edited,issue([10,10,10],'削弱')).status,'manual')
  }
})

test('T04 · edition and cutoff are inseparable, including intra-day cutoffs and unchanged reposts',()=>{
  const p=packet(original())
  const d=issue([10,10,10],'削弱')
  for(const mutate of [
    x=>x.edition=edition(19),
    x=>x.edition=x.edition.replace('120000','115959'),
    x=>x.timelines[0].reviews[1].edition=edition(19),
    x=>x.timelines[0].editions.reverse(),
  ]){
    const wrong=structuredClone(d)
    mutate(wrong)
    assert.equal(packet(wrong).state,'blocked',String(mutate))
    assert.equal(reviewDaily(p,wrong).direction,'none')
  }
  const repost=structuredClone(d)
  repost.edition=edition(23)
  repost.cutoff=cutoff(23)
  repost.timelines[0].editions.push(repost.edition)
  repost.links[0].through=date(23)
  assert.equal(packet(repost).state,'reviewed')
  assert.deepEqual(reviewDaily(p,repost),reviewDaily(p,d))
  const pending=original()
  pending.edition=edition(20)
  pending.cutoff=cutoff(20)
  pending.timelines[0].editions.push(pending.edition)
  pending.links[0].through=date(20)
  pending.links[0].evidence.splice(1,1)
  assert.equal(packet(pending).state,'waiting')
  assert.equal(reviewDaily(p,pending).status,'waiting')
})
