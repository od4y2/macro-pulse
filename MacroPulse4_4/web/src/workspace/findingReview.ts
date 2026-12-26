import type { Matrix } from '../comparison/comparisonTypes.ts'
import { rateEvidence } from '../research/annualGap.ts'
import { comparableFrom, compareRates } from '../research/rateUpdates.ts'
import { okunQuery, type Okun } from '../research/okun.ts'
import type { Snapshot } from '../shared/model.ts'
import type { Evidence, FindingVersion } from './findingEvidence.ts'

export function reviewQuery({evidence:e,track}:FindingVersion){
  if(e.kind==='okun'){
    const {country,start,end}=e.data
    return okunQuery({country,start:String(start),end:String(end)},true)
  }
  const {order,metric,lastYear}=e.data
  const first=comparableFrom(e.data)
  const q=new URLSearchParams({country:order[0],countries:order.join(','),metric})
  if(track)q.set('range','All')
  else {q.set('cmp_from',first);q.set('cmp_through',lastYear!)}
  return '/api/comparison?'+q
}

type Review={kind:ReturnType<typeof compareRates>['kind'],current?:Evidence,
  delta?:ReturnType<typeof compareRates>,revised?:string[]}
function reviewStudy(old:Okun,study:Okun):Review{
  const basis=(d:Okun)=>JSON.stringify([d.country,d.start,d.end,d.method,d.frequency,d.units,d.formula,
    d.synthetic,d.sources.map(s=>[s.indicator,s.system,s.code,s.adjustments])])
  const current={kind:'okun',data:study} as const
  if(!study.n)return {kind:study.reason==='no_pairs'?'lost':'incompatible'}
  if(basis(old)!==basis(study))return {kind:'incompatible',current}
  const rows=new Map(study.rows.map(r=>[r.year,r]))
  if(old.rows.some(r=>!rows.has(r.year)))return {kind:'lost'}
  const past=new Map(old.rows.map(r=>[r.year,r]))
  const revised=study.rows.filter(r=>{
    const prior=past.get(r.year)
    return !prior||r.g!==prior.g||r.u!==prior.u||r.previous!==prior.previous||r.lag!==prior.lag
  }).map(r=>String(r.year))
  return {kind:revised.length?'revised':'unchanged',current,revised}
}
export function reviewFinding(version:FindingVersion,response:Matrix|Okun,batch:Snapshot):Review{
  const e=version.evidence
  if(e.kind==='okun')return 'method' in response&&response.batch===batch.batch_id?
    reviewStudy(e.data,response):{kind:'incompatible'}
  if(!('cells' in response)||response.blocked)return {kind:'incompatible'}
  const {metric,order,lastYear}=e.data
  const first=comparableFrom(e.data)
  // A tracked sample can extend to the right; it cannot silently acquire
  // years before the original selection or slide its left boundary.
  const start=response.periods.findIndex(p=>p.slice(0,4)>=first)
  if(start<0)return {kind:'lost'}
  const matrix={...response,periods:response.periods.slice(start),cells:response.cells.map(row=>row.slice(start))}
  const through=version.track?matrix.periods.at(-1)!.slice(0,4):lastYear!
  // All-history responses can omit leading years with no reports on either side.
  const from=matrix.periods[0].slice(0,4)
  const fact=rateEvidence(matrix,order,metric,batch,{from,through})
  if('reason' in fact)return {kind:['empty','period'].includes(fact.reason)?'lost':'incompatible'}
  const delta=compareRates(e.data,fact,version.track)
  return {kind:delta.kind,current:{kind:'gap',data:fact},delta,revised:delta.revised}
}
