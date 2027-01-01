import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {cross} from '../src/home/cross.ts'
import {crossChanges,compareCross,validCross,crossLink} from '../src/workspace/crossEvidence.ts'
import {appendFinding,crossKey,readFindings} from '../src/workspace/findingJournal.ts'
import {localReview} from '../src/workspace/findingReview.ts'
import {pack,previewTransfer,restoreTransfer} from '../src/workspace/transfer.ts'

const {batch_id,payload:p}=JSON.parse(readFileSync(process.env.MP_SNAPSHOT??new URL('../.cache/batch.json',import.meta.url)))
const original={batch_id,retrieved:p.retrieved,revision:p.revision,economies:p.countries.map(({iso3:iso})=>({
  iso,cards:['unemployment_rate','youth_unemployment_rate'].map(indicator_id=>{
    const rows=p.rows.filter(r=>r.country_iso3===iso&&r.indicator_id===indicator_id&&r.period>='2022'&&r.period<'2026')
    return {indicator_id,latest:rows.at(-1),points:rows.map(r=>({...r,provider:r.source.system,code:r.source.code}))}
  })
}))}
const proof=s=>({...cross(s,'CHN',2023,'gap'),target:'DEU'})
const d=proof(original)
const next=()=>({...structuredClone(original),batch_id:'b'.repeat(64)})
const card=(s,iso)=>s.economies.find(e=>e.iso===iso).cards[1]
const edit=(s,iso,v)=>{card(s,iso).points.find(p=>p.period==='2023-01-01').value=v;return s}
const report=(a,s)=>crossChanges(a,compareCross(a,s).current.data,true).join('\n')
const draft={evidence:{kind:'cross',data:d},view:'',condition:'',track:false,rolling:false,rank:false}
const disk=()=>{
  const storage=new Map()
  globalThis.localStorage={getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v)}
  return storage
}

test('fixed year, source-only change, released-year extension and missing verification',()=>{
  assert(validCross(d))
  const s=next()
  for(const e of s.economies)for(const c of e.cards){
    const row={...c.points.at(-1),period:'2026-01-01'}
    c.points.push(row);c.latest=row
  }
  assert.equal(compareCross(d,s).kind,'unchanged')
  for(const e of s.economies)for(const c of e.cards)for(const row of c.points)row.vintage='2026-11-01'
  assert.match(report(d,s),/来源版本 2026-09-10 → 2026-11-01/)
  card(s,'CHN').points[1].vintage=null
  assert.equal(compareCross(d,s),undefined)
  card(s,'CHN').points=[]
  assert.equal(compareCross(d,s),undefined)
  assert.equal(compareCross(d,{...s,economies:[]}),undefined)
})

test('revision only, two-way substitution at 3/10, signed reference reversal and coverage outside fixed list',()=>{
  const s=edit(next(),'DEU',6.021)
  assert.match(report(d,s),/DEU Δ\(Y−U\) 0.037 → 0.038 个百分点\n参照方向与成员未变/)
  edit(s,'DEU',5.980);edit(s,'JPN',4.5)
  assert.deepEqual(compareCross(d,s).current.data.hits,['CHN','GBR','JPN'])
  assert.match(report(d,s),/加入 · JPN\n退出 · DEU\n.*3\/10.*3\/10/)
  edit(s,'CHN',14)
  assert.match(report(d,s),/参照方向 升 → 降/)
  const t=next()
  t.economies.find(e=>e.iso==='DEU').iso='ZZZ'
  const {data}=compareCross(d,t).current
  assert.equal(data.n,9);assert.equal(data.rows.length,10)
  assert.match(report(d,t),/清单新增 · ZZZ\n清单移除 · DEU/)
})

test('lost response and backfill alter eligibility; incomplete reference never gets a ratio',()=>{
  const s=edit(next(),'DEU',null)
  const old=proof(s)
  assert.match(report(d,s),/不再可比 · DEU[\s\S]*2\/9/)
  assert.match(report(old,original),/补齐 — → 6.02%[\s\S]*新可比 · DEU[\s\S]*3\/10/)
  assert.equal(compareCross(d,edit(next(),'CHN',null)).current.data.hits,null)
})

test('separate file, preview and consent, optimistic conflict, unchanged original and reversible withdrawal',async()=>{
  const a=disk()
  assert(await appendFinding(draft))
  const [first]=readFindings()
  assert.deepEqual([...a.keys()],[crossKey])
  const undo={entry:first,event:'undo',action:'withdraw'}
  assert(await appendFinding(draft,undo))
  assert(!await appendFinding(draft,undo))
  const [withdrawn]=readFindings()
  assert(!localReview(withdrawn,original))
  assert(await appendFinding(draft,{entry:withdrawn,event:'restore',action:'maintain'}))
  const s=edit(next(),'DEU',5.98),[entry]=readFindings()
  const event=localReview(entry,s)
  assert(event.pending)
  assert(await appendFinding({...draft,view:'LOCAL-SYNTHETIC',reviewed:event.review.current},{entry,event:event.event,action:'revise'}))
  assert(!localReview(readFindings()[0],s).pending)
  assert.equal(crossLink(d).includes('LOCAL-'),false)
  const later=edit(s,'JPN',4.5),[revised]=readFindings()
  const second=localReview(revised,later)
  assert(second.pending)
  assert(await appendFinding({...draft,evidence:second.review.current},{entry:revised,event:second.reset,action:'rebase'}))
  assert.deepEqual(readFindings()[0].versions[0],first.versions[0])
  const file=pack(['cross']),before=a.get(crossKey)
  assert.equal(JSON.parse(file).manifest.length,7)
  assert.equal(JSON.parse(pack(['studies'])).manifest.length,4)
  const c=disk()
  const plan=previewTransfer(file)
  assert.equal(plan[0].added,1);assert.equal(c.size,0)
  assert.deepEqual((await restoreTransfer(plan)).done,['cross'])
  assert.equal(c.get(crossKey),before)
  assert.equal(previewTransfer(file)[0].repeated,1)
  assert.equal(previewTransfer(file.replace('LOCAL-SYNTHETIC','CHANGED'))[0].conflicts,1)
})

test('invalid reference, rule, conditions, sample, signature, source, cell or arithmetic never import',async()=>{
  disk()
  await appendFinding(draft)
  const f=pack(['cross']),target=disk()
  for(const swap of [d=>d.country='JPN',d=>d.mode='other',d=>d.target='PRIVATE',d=>d.version=2,
    d=>d.rows.push(d.rows[1]),d=>d.rows.reverse(),d=>d.rows[1].match=false,d=>d.hits.reverse(),d=>d.n--,
    d=>d.rows[1].cells[2].vintage=null,d=>d.rows[1].cells[3].value=70,d=>d.rows[1].dg=.038,
    d=>d.rows[1].cells[0].year++,d=>d.rows[1].cells[2].code='bad']){
    const file=JSON.parse(f)
    swap(file.parts.cross[0].versions[0].evidence.data)
    const plan=previewTransfer(JSON.stringify(file))
    assert.equal(plan[0].unrecognized,1,swap.toString())
    assert.equal(plan[0].save,undefined)
  }
  assert.equal(target.size,0)
})
