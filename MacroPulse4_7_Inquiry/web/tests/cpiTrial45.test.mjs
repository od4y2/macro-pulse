import test from 'node:test'
import assert from 'node:assert/strict'
import {readAnnual,writeAnnual} from '../src/research/annualQuestion.ts'
import {annualTable,originalRows,rateEvidence} from '../src/research/annualGap.ts'
import {annualHeadline,meanRank} from '../src/comparison/annualHeadline.ts'
import {carryCalendar} from '../src/explore/exploration.ts'
import {reopen} from '../src/workspace/findingEvidence.ts'
import {appendFinding,readFindings,findingKey,contrastKey} from '../src/workspace/findingJournal.ts'
import {reviewFinding,reviewQuery} from '../src/workspace/findingReview.ts'
import {groups,pack,previewTransfer,restoreTransfer} from '../src/workspace/transfer.ts'
import {chartRows} from '../src/charts/Freeze.ts'

const countries=['CHN','JPN'],metric='cpi_inflation',batch={batch_id:'synthetic',retrieved:'2026-01-01',revision:null}
const periods=['2020','2021','2022','2023','2024','2025']
const sample=periods.filter(y=>y!=='2023'),window={from:'2020',through:'2025'}
const goal={intent:'mean',timeMode:'matched',members:sample}
const first={...goal,sample,omit:'2020'}
const values=[3,1.12345,1.12,null,1.13,1],japan=periods.map(()=>1.25)
const matrix=(a=values,b=japan,c=countries)=>({periods,countries:c,frequency:'annual',raw_unit:'percent_per_year',
  cells:[a,b].map(row=>row.map((value,i)=>({value,vintage:'test'+i,source:'World Bank FP.CPI.TOTL.ZG'})))})
const build=(q=first,d=matrix())=>rateEvidence(d,d.countries,metric,batch,window,q)
const evidence=data=>({evidence:{kind:'gap',data},view:'local-only',track:false,condition:''})

test('first/middle/last omission, exchange order, unrounded values, original request, natural gaps, cropped export',()=>{
  const full=build(goal)
  assert.deepEqual(full.sensitivity.flips,['2020'])
  for(const omit of ['2020','2022','2025']){
    const d=build({...first,omit}),opposite=build({...first,omit},matrix(japan,values,countries.toReversed()))
    assert.equal(d.total.gap,full.sensitivity.results.find(r=>r.year===omit).gap)
    assert.equal(d.total.gap,-opposite.total.gap)
    assert.equal(d.total.n,4)
    assert.deepEqual(d.window,window)
    assert.deepEqual(originalRows(d),full.rows)
    assert.deepEqual(d.references,full.references)
    assert.deepEqual(d.excluded,[{year:'2023',missing:['CHN']}])
    assert.deepEqual(d.rows.map(r=>r.year),sample.filter(y=>y!==omit))
    const raw=annualTable(matrix(),d)
    assert.equal(raw.length,6)
    assert.equal(raw.find(r=>r.year===omit).cells[0].value,d.skipped.a)
    const [head,...rows]=chartRows({fact:d,d:matrix(),view:'Trend',metric,window:'2020–2025',from:'2021',to:'2024'})
    assert.equal(rows.length,8)
    for(const row of rows){
      const read=k=>row[head.indexOf(k)]
      assert.equal(read('matched_n'),4)
      assert.equal(read('matched_years'),d.rows.map(r=>r.year).join('|'))
      assert.equal(read('omitted_year'),omit)
      assert.equal(read('visible_from'),'2021')
      assert.equal(read('requested'),'2020–2025')
      assert.equal(read('sample_status'),read('period')===omit?'omitted_by_user':read('period')==='2023'?'missing':'included')
    }
  }
})
test('v1/v2, complete member lists, stale observations and changing metrics',()=>{
  const href=reopen(evidence(build()).evidence)
  const p=new URLSearchParams(href)
  assert.deepEqual(readAnnual(p),first)
  assert.equal(p.get('mp_years'),sample.join())
  for(const [k,v] of Object.entries({mp_v:'1',mp_omit:'2023',mp_sample:'2020,2021,2024,2025',mp_goal:'count',mp_years:'2020,2025',mp_x:'x'})){
    const invalid=new URLSearchParams(p)
    invalid.set(k,v)
    assert.equal(readAnnual(invalid),null)
  }
  assert.equal(readAnnual(new URLSearchParams(href+'&mp_omit=2020')),null)
  const next=new URLSearchParams({page:'comparison',metric:'unemployment_rate',country:'CHN'})
  carryCalendar(next,p,false)
  assert.deepEqual(readAnnual(next),goal)
  const filled=matrix(values.with(3,.7))
  assert.equal(build(first,filled).reason,'period')
  writeAnnual(p,goal)
  assert.equal(p.get('mp_v'),'1')
  assert.deepEqual(readAnnual(p),goal)
  assert.equal(build(readAnnual(p),filled).reason,'period')
  assert.equal(build({...first,intent:'trend'}).reason,'period')
  const two=sample.slice(0,2),pair=matrix([1,2,null,null,null,null])
  assert.equal(build({...goal,members:two},pair).sensitivity,null)
  assert.equal(build({...first,members:two,sample:two},pair).reason,'period')
})
test('precision, no reversal, exact ties and near ties',()=>{
  for(const x of [1.25,1.2502,1.4]){
    const m=matrix(values.map(v=>v===null?null:x))
    const d=build(first,m)
    const title=annualHeadline(d,countries,'CPI',false).title
    assert.match(title,x===1.25?/Tied/:x<1.3?/nearly tied/:/CHN higher/)
    assert.equal(meanRank(d.total),x<1.3?0:1)
    assert.deepEqual(build(goal,m).sensitivity.flips,[])
  }
})
test('late pair appears only as context for an omitted-year trial',()=>{
  const prior=build(),v=evidence(prior)
  const patch=values.with(0,0).with(3,100)
  const r=reviewFinding(v,matrix(patch),batch)
  assert.deepEqual(r.backgroundFills.map(x=>[x.year,x.a,x.b]),[['2023',100,1.25]])
  assert.match(r.background,/2020/)
  assert.equal(r.kind,'unchanged')
  assert.deepEqual(r.fixed,prior.total)
  assert.deepEqual(r.current.data.rows,prior.rows)
  assert.equal(r.current.data.omit,'2020')
  assert.deepEqual(r.current.data.missing,['2023'])
  const invalid=matrix(patch)
  invalid.cells[0][3].source='other'
  assert.equal(reviewFinding(v,invalid,batch).kind,'incompatible')
})
test('isolated writing, retry, fixed review, backup and tamper protection across both archives',async()=>{
  const store=new Map()
  globalThis.localStorage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)}
  const original=evidence(build(goal)),trial=evidence(build())
  assert(await appendFinding(original))
  const saved=store.get(findingKey)
  localStorage.setItem=()=>{throw Error('quota')}
  assert.equal(await appendFinding(trial),false)
  assert.equal(store.get(findingKey),saved)
  localStorage.setItem=(k,v)=>store.set(k,v)
  assert.equal(await appendFinding({...trial,rolling:true}),false)
  assert(await appendFinding(trial))
  assert.equal(store.get(findingKey),saved)
  const entry=JSON.parse(store.get(contrastKey))[0],v=entry.versions[0]
  assert.notEqual(entry.id,JSON.parse(saved)[0].id)
  assert.match(reviewQuery(v),/cmp_from=2020&cmp_through=2025/)
  const changed=values.with(0,0).with(3,100)
  const steady=reviewFinding(v,matrix(changed),batch)
  assert.equal(steady.kind,'unchanged')
  assert.equal(steady.fixed.n,4)
  assert.equal(steady.filled,undefined)
  const revision=reviewFinding(v,matrix(changed.with(4,6)),batch)
  assert.deepEqual(revision.revised,['2024'])
  assert.equal(revision.switched,true)
  assert.equal(revision.current.data.omit,'2020')
  assert(await appendFinding({...trial,reviewed:revision.current},{entry,action:'maintain',event:'synthetic'}))
  assert.equal(store.get(findingKey),saved)
  const file=pack(groups)
  store.clear()
  for(const mutate of [d=>d.skipped.a++,d=>d.omit='2021',d=>d.members.splice(1,1),d=>d.sample.reverse(),
    d=>d.total.n++,d=>d.rows[1].a=.1,d=>d.timeMode='calendar',d=>d.skipped.year='2021']){
    const bad=JSON.parse(file)
    mutate(bad.parts.contrasts[0].versions[0].evidence.data)
    assert.equal(previewTransfer(JSON.stringify(bad)).find(s=>s.name==='contrasts').unrecognized,1)
  }
  assert.deepEqual(await restoreTransfer(previewTransfer(file)),{done:['findings','contrasts'],failed:[]})
  assert.deepEqual(readFindings().map(r=>r.versions[0].evidence.data.total.n).sort(),[4,5])
  assert.equal(store.get(findingKey),saved)
  assert.deepEqual(JSON.parse(store.get(contrastKey)),JSON.parse(file).parts.contrasts)
})

test('original and contrast IDs cannot collide on import, including a change between preview and confirmation',async()=>{
  const store=new Map()
  globalThis.localStorage={getItem:k=>store.get(k)??null,setItem:(k,v)=>store.set(k,v)}
  assert(await appendFinding(evidence(build(goal))))
  assert(await appendFinding(evidence(build())))
  const both=JSON.parse(pack(['findings','contrasts']))
  const original=both.parts.findings
  const altered=both.parts.contrasts
  altered[0].id=original[0].id
  store.clear()
  const conflicts=previewTransfer(JSON.stringify(both))
  assert(conflicts.every(s=>s.added===0&&s.conflicts===1))
  assert.deepEqual(await restoreTransfer(conflicts),{done:[],failed:[]})
  delete both.parts.findings
  const single=JSON.stringify(both),pending=previewTransfer(single)
  assert.equal(pending[0].added,1)
  store.set(findingKey,JSON.stringify(original))
  assert.deepEqual(await restoreTransfer(pending),{done:[],failed:['contrasts']})
  assert.equal(previewTransfer(single)[0].conflicts,1)
  assert(!store.has(contrastKey))
  assert.equal(store.get(findingKey),JSON.stringify(original))
})
