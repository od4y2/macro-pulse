import { rateEvidence, summarizeYears, type AnnualMatrix, type RateEvidence } from '../research/annualGap.ts'
import { researchNumber } from '../research/researchFormat.ts'
import { comparableFrom, compareRates } from '../research/rateUpdates.ts'
import { okunQuery, type Okun } from '../research/okun.ts'
import type { Snapshot } from '../shared/model.ts'
import type { Evidence, FindingVersion, SavedFinding } from './findingEvidence.ts'
import { compareStudy, studyCheck } from './studyReview.ts'
import { packetId } from './judgmentEvidence.ts'
import { compareCross } from './crossEvidence.ts'
import { annualRates } from '../shared/evidence.ts'

export function reviewQuery({evidence:e,track,rolling}:FindingVersion){
  if(e.kind==='study'||e.kind==='cross')return null
  if(e.kind==='okun'){
    const {country,start,end}=e.data
    return okunQuery({country,start:String(start),end:String(end)},true)
  }
  const {order,metric,lastYear}=e.data
  const first=comparableFrom(e.data)
  const q=new URLSearchParams({country:order[0],countries:order.join(','),metric})
  if(track||rolling)q.set('range','All')
  else {q.set('cmp_from',first);q.set('cmp_through',lastYear!)}
  return '/api/comparison?'+q
}

type Mean=RateEvidence['total']
type Review={background?:string,backgroundFills?:RateEvidence['rows'],kind:ReturnType<typeof compareRates>['kind'],current?:Evidence,switched?:boolean,
  delta?:ReturnType<typeof compareRates>,revised?:string[],fixed?:Mean,rolled?:Mean,filled?:string[],
  added?:string[],removed?:string[],paused?:boolean,beforeRoll?:Evidence,fills?:RateEvidence['rows']}
function reviewStudy(old:Okun,study:Okun):Review{
  const basis=(d:Okun)=>JSON.stringify([d.country,d.start,d.end,d.method,d.frequency,d.units,d.formula,
    d.synthetic,d.sources.map(s=>[s.indicator,s.system,s.code,s.adjustments])])
  const current={kind:'okun',data:study} as const
  if(!study.n)return {kind:study.reason==='no_pairs'?'lost':'incompatible'}
  if(basis(old)!==basis(study))return {kind:'incompatible'}
  const rows=new Map(study.rows.map(r=>[r.year,r]))
  if(old.rows.some(r=>!rows.has(r.year)))return {kind:'lost'}
  const past=new Map(old.rows.map(r=>[r.year,r]))
  const revised=study.rows.filter(r=>{
    const prior=past.get(r.year)
    return !prior||r.g!==prior.g||r.u!==prior.u||r.previous!==prior.previous||r.lag!==prior.lag
  }).map(r=>String(r.year))
  return {kind:revised.length?'revised':'unchanged',current,revised}
}
const direction=(s:Mean)=>Math.abs(s.gap)<.005||researchNumber(s.a)===researchNumber(s.b)?0:Math.sign(s.gap)
export function reviewFinding(version:FindingVersion,response:AnnualMatrix|Okun,batch:Snapshot):Review{
  const e=version.evidence
  if(e.kind==='cross')return compareCross(e.data,batch)??{kind:'incompatible'}
  if(e.kind==='study')return compareStudy(e.data,batch,response)
  if(e.kind==='okun')return 'method' in response&&response.batch===batch.batch_id?
    reviewStudy(e.data,response):{kind:'incompatible'}
  if(!('cells' in response)||response.blocked)return {kind:'incompatible'}
  const old=e.data
  const {metric,order,lastYear,intent}=old
  const timeMode=old.timeMode==='legacy'?'fixed':old.timeMode
  const first=comparableFrom(e.data)
  // A tracked sample can extend to the right; it cannot silently acquire
  // years before the original selection or slide its left boundary.
  const start=response.periods.findIndex(p=>p.slice(0,4)>=first)
  if(start<0)return {kind:'lost'}
  const matrix={...response,periods:response.periods.slice(start),cells:response.cells.map(row=>row.slice(start))}
  const through=version.track||version.rolling?matrix.periods.at(-1)!.slice(0,4):lastYear!
  // All-history responses can omit leading years with no reports on either side.
  const from=matrix.periods[0].slice(0,4)
  // Keep the original paired years fixed. Neither a backfill nor a new
  // observation outside that set should replace the deliberately omitted year.
  if(old.omit){
    const cells=matrix.cells.map((row,i)=>row.map((c,j)=>
      old.excluded.some(x=>x.year===matrix.periods[j].slice(0,4)&&x.missing.includes(order[i]))?{...c,value:null}:c))
    const data=rateEvidence({...matrix,cells},order,metric,batch,old.window,old)
    if('reason' in data)return {kind:data.reason==='period'||data.reason==='empty'?'lost':'incompatible'}
    const delta=compareRates(old,data,false)
    if(delta.kind==='lost'||delta.kind==='incompatible')return {kind:delta.kind}
    const switched=direction(old.total)*direction(data.total)<0
    delta.triggered=!!version.rank&&switched
    const background=old.skipped&&data.skipped&&(old.skipped.a!==data.skipped.a||old.skipped.b!==data.skipped.b)?
      old.omit+' · '+old.skipped.a+' / '+old.skipped.b+' → '+data.skipped.a+' / '+data.skipped.b+'%':undefined
    // Recheck the unmasked columns separately. A late pair is informative,
    // but neither changes this fixed trial nor reopens a settled reminder.
    const all=old.missing.length?rateEvidence(matrix,order,metric,batch,old.window):data
    if('reason' in all)return {kind:'incompatible'}
    const backgroundFills=all.rows.filter(r=>old.missing.includes(r.year))
    return {kind:delta.kind,delta,switched,background,backgroundFills,revised:delta.revised,current:{kind:'gap',data},fixed:data.total}
  }
  const fact=rateEvidence(matrix,order,metric,batch,{from,through})
  if('reason' in fact)return {kind:['empty','period'].includes(fact.reason)?'lost':'incompatible'}
  const delta=compareRates(old,fact,version.track||!!version.rolling)
  if(delta.kind==='lost'||delta.kind==='incompatible')return {kind:delta.kind}
  // An all-history response can contain several subsequent releases. Preserve
  // the exact rows behind a rule, including years that later leave the window.
  function subset(rows:RateEvidence['rows']):Evidence|undefined{
    const members=rows.map(r=>r.year)
    const first=members[0],end=members.at(-1)!
    const i=matrix.periods.findIndex(p=>p.slice(0,4)===first)
    const j=matrix.periods.findIndex(p=>p.slice(0,4)===end)+1
    const periods=matrix.periods.slice(i,j)
    const cells=matrix.cells.map(row=>row.slice(i,j).map((c,k)=>
      members.includes(periods[k].slice(0,4))||matrix.cells.some(s=>s[i+k].value===null)?c:{...c,value:null}))
    const mode=timeMode==='matched'&&members.length>99?'fixed':timeMode
    const data=rateEvidence({...matrix,periods,cells},order,metric,batch,{from:first,through:end},
      {intent,timeMode:mode,members:mode==='matched'?members:undefined})
    if(!('reason' in data))return {kind:'gap',data}
  }
  const current:Evidence={kind:'gap',data:{...fact,intent,timeMode}}
  const result:Review={kind:delta.kind,current,delta,revised:delta.revised}
  const original=new Set(old.rows.map(r=>r.year))
  const sameYears=fact.rows.filter(r=>original.has(r.year))
  result.filled=delta.revised.filter(y=>!original.has(y))
  if(result.filled.length)result.fills=fact.rows.filter(r=>result.filled!.includes(r.year))
  if(intent!=='mean'){
    if(version.below!==undefined)delta.triggered=delta.next!==null&&delta.next<version.below
    if(timeMode==='matched'||version.track||result.filled.length)
      result.current=subset(fact.rows.filter(r=>original.has(r.year)||version.track&&+r.year===+old.latest.year+1))
    if(version.track&&delta.next===null&&delta.revised.length){
      if(delta.added.length)result.kind='gap'
      else if(fact.excluded.some(r=>r.year>old.latest.year&&r.missing.length===1))result.kind='waiting'
    }
    return result
  }
  // Recalculate exactly the saved denominator first. Backfills are disclosed
  // separately and must never change a fixed assessment.
  const fixed=summarizeYears(sameYears)
  if(!fixed||fixed.n!==old.total.n)return {kind:'lost'}
  result.fixed=fixed
  delta.triggered=false
  if(version.rolling||timeMode==='matched'||result.filled.length)result.current=subset(sameYears)
  if(version.rolling){
    const end=timeMode==='matched'?+fact.latest.year:Number(batch.retrieved.slice(0,4))-1
    const kept=fact.rows.filter(r=>+r.year<=end).slice(-10)
    const adjacent=kept.every((r,i)=>!i||+r.year===+kept[i-1].year+1)
    const partial=fact.excluded.some(r=>r.year>fact.latest.year&&r.missing.length===1&&(timeMode==='matched'||+r.year<=end))
    if(kept.length!==10||+kept[9].year!==end||(!adjacent&&timeMode!=='matched')||partial||delta.kind==='gap'){
      result.kind=partial?'waiting':'gap'
      result.paused=true
      return result
    }
    result.rolled=summarizeYears(kept)!
    result.added=kept.filter(r=>!original.has(r.year)).map(r=>r.year)
    result.removed=[...original].filter(y=>y<kept[0].year)
    if(result.removed.length&&delta.revised.length)result.beforeRoll=result.current
    result.current=subset(kept)
    if(!result.added.length)result.kind=delta.revised.length?'revised':'unchanged'
  }
  result.switched=direction(old.total)*direction(result.rolled??fixed)<0
  delta.triggered=!!version.rank&&result.switched
  return result
}

export function reviewState(entry:SavedFinding,r:Review,batch?:string){
  const v=entry.versions.at(-1)!
  const base=entry.versions.findLast(p=>p.action==='initial'||p.action==='rebase')!
  const current=r.current
  const affected=current?.kind==='gap'?current.data.rows.filter(x=>r.revised?.includes(x.year)||
    (v.rolling?r.added?.includes(x.year):v.track&&r.delta?.added[0]===x.year)):current?.kind==='study'?
    current.data.rows.map(r=>[r.year,r.issue,r.inputs.map(p=>p?.value)]):current?.kind==='cross'?[current.data.rows,current.data.roster]:current?.data.rows
  const event=packetId([base.id,v.track,v.below,v.rolling,v.rank,r.kind,r.revised,r.fixed,r.removed,affected,
    r.beforeRoll?.data.rows,...(r.fills?[r.fills]:[])])
  // A rebase can adopt a revision without adding backfilled years to the
  // denominator. Remember only the fills still outside the new sample.
  const outside=current?.kind==='gap'&&r.fills?.filter(x=>current.data.missing.includes(x.year))
  const seen=outside&&outside.length?'/'+packetId(outside):''
  const same=!!r.fills&&packetId(current?.data.rows)===packetId(v.evidence.data.rows)
  const reset=current&&!(v.evidence.kind==='gap'&&v.evidence.data.origin)&&!same&&!r.paused&&['both','new','revised'].includes(r.kind)?event+seen:undefined
  const needsReview=v.action!=='withdraw'&&!(same&&seen&&base.event?.endsWith(seen))&&
    !!(r.revised?.length||['incompatible','lost'].includes(r.kind)||r.delta?.triggered)
  // 4.4 keyed decisions by batch/kind. Match the saved values as well, so
  // a different batch with identical evidence cannot revive a settled item.
  const history=entry.versions.slice(entry.versions.indexOf(base)+1)
  const last=needsReview&&history.findLast(p=>{
    if(p.event===event)return true
    if(p.schema||!p.event?.endsWith('/'+r.kind))return false
    if(!p.reviewed||!current)return p.event===batch+'/'+r.kind
    if(p.reviewed.kind==='cross'||current.kind==='cross')return false
    const rows=p.reviewed.data.rows.filter(x=>!v.track||v.evidence.kind!=='gap'||+x.year<=+v.evidence.data.latest.year+1)
    const now=[...current.data.rows,...(r.fills??[])].sort((a,b)=>+a.year- +b.year)
    return packetId(rows)===packetId(now)
  })
  const deferred=!!last&&last.action==='defer'
  return {event,reset,deferred,pending:needsReview&&(!last||deferred)}
}

// Match the public cells already in memory. Missing card history means
// unknown, never a withdrawn series. No request discloses a local watch list.
export function localReview(entry:SavedFinding,snapshot?:Snapshot){
  const v=entry.versions.at(-1)!
  if(v.action==='withdraw')return
  if(!snapshot||snapshot.cached||snapshot.warning||globalThis.navigator?.onLine===false)return
  const e=v.evidence
  const card=(iso:string,key:string)=>snapshot.economies.find(x=>x.iso===iso)?.cards.find(c=>c.indicator_id===key)
  const check=(review:Review)=>({review,...reviewState(entry,review,snapshot.batch_id)})
  const incompatible=()=>check({kind:'incompatible'})
  if(e.kind==='cross'){
    const result=studyCheck(e.data,snapshot)
    if(!result||result.pending)return
    const s=('wire' in result?result.wire:snapshot) as Snapshot|undefined
    if(!s||s.batch_id!==snapshot.batch_id||s.retrieved!==snapshot.retrieved||s.revision!==snapshot.revision||s.cached||s.warning)return
    const r=compareCross(e.data,s)
    return r&&check(r)
  }
  if(e.kind==='study'){
    const result=studyCheck(e.data,snapshot)
    if(!result||result.pending||'wire' in result&&!result.wire)return
    return check(compareStudy(e.data,snapshot,result.wire))
  }
  if(e.kind==='okun'){
    const d=e.data
    const keys=['gdp_real_growth','unemployment_rate'] as const
    const series=keys.map(key=>card(d.country,key))
    if(series.some((s,i)=>{
      const last=s?.latest,source=d.sources.find(x=>x.indicator===keys[i])
      return last&&(!source||last.frequency!=='annual'||last.unit!==annualRates[keys[i]][1]||
        last.source.system!==source.system||last.source.code!==source.code||
        s?.adjustments?.join()!==source.adjustments?.join()||s?.points.some(p=>{
          const year=+p.period.slice(0,4)
          return year>=d.start!&&year<=d.end!&&(p.provider!==source.system||p.code!==source.code)
        }))
    }))return incompatible()
    if(series.some(s=>!s?.points.length||!s.latest))return
    const synthetic=series.some(s=>s!.points.some(p=>p.evidence_label==='synthetic'&&
      +p.period.slice(0,4)>=d.start!&&+p.period.slice(0,4)<=d.end!))
    const [g,u]=series.map(s=>new Map(s!.points.map(p=>[+p.period.slice(0,4),p.value])))
    const rows=[]
    for(let year=d.start!+1;year<=d.end!;year++){
      const x=g.get(year),a=u.get(year),b=u.get(year-1)
      if(x!=null&&a!=null&&b!=null)rows.push({year,g:x,u:a,previous:b,change:a-b,lag:g.get(year-1)??null})
    }
    // Use the same calendar join for matching; estimation always runs in the lab.
    return check(reviewStudy(d,{...d,synthetic,n:rows.length,rows,reason:rows.length?d.reason:'no_pairs'}))
  }
  const {order,metric,lastYear}=e.data
  const [code,unit]=annualRates[metric]
  const cards=order.map(iso=>card(iso,metric))
  if(cards.some(s=>s?.latest&&(s.latest.frequency!=='annual'||s.latest.unit!==unit||
    s.latest.source.system!=='world_bank'||s.latest.source.code!==code)))return incompatible()
  if(cards.some(s=>!s?.points.length||!s.latest))return
  const series=cards.map(s=>new Map(s!.points.map(p=>[p.period.slice(0,4),p])))
  if(cards.some((s,i)=>series[i].size!==s!.points.length))return incompatible()
  const from=comparableFrom(e.data)
  const end=v.track||v.rolling?Math.max(...series.flatMap(s=>[...s.keys()].map(Number))):+lastYear!
  if(!Number.isInteger(end)||end>2200||end<+from)return
  const periods=Array.from({length:end-Number(from)+1},(_,i)=>String(+from+i))
  const cells=series.map(s=>periods.map(y=>{
    const p=s.get(y)
    return {source:p?.provider==='world_bank'?'World Bank '+p.code:null,value:p?.value??null,
      vintage:p?.vintage??null,evidence_label:p?.evidence_label??null}
  }))
  const r=reviewFinding(v,{countries:order,frequency:'annual',raw_unit:unit,cross_currency:false,periods,cells,
    adjustments:[...new Set(cards.flatMap(c=>c?.adjustments??[]))]},snapshot)
  return check(r)
}

export function pendingHere(entry:SavedFinding,snapshot?:Snapshot,alertsOnly=false){
  if(entry.versions.at(-1)!.action==='withdraw')return false
  const state=localReview(entry,snapshot)
  return state&&state.pending&&!(alertsOnly&&state.deferred)
}
