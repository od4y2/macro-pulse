import type { RateEvidence } from '../research/annualGap.ts'
import { comparisonHref, okunHref, type Okun } from '../research/okun.ts'
import { isRate } from '../shared/evidence.ts'
import { windows } from '../shared/model.ts'
import { validYear } from '../research/guideRoute.ts'

export type Evidence={kind:'gap',data:RateEvidence}|{kind:'okun',data:Okun}
export type DraftFinding={evidence:Evidence,view:string,condition:string,track:boolean,reviewed?:Evidence}
export type FindingVersion=DraftFinding&{
  id:string,time:string,action:'initial'|'maintain'|'revise'|'withdraw'|'defer'|'rebase',event?:string
}
export type SavedFinding={id:string,versions:FindingVersion[]}

// Only a fresh public query is constructed. Never retain the address bar,
// draft text, an arbitrary redirect, or private evidence in a shareable URL.
export function reopen(e:Evidence){
  if(e.kind==='gap')return comparisonHref(e.data)
  const {country,start,end}=e.data
  return okunHref({country,start:String(start),end:String(end)},true)
}

const iso=(s:string)=>typeof s==='string'&&/^[A-Z]{3}$/.test(s)
const text=(s:unknown)=>typeof s==='string'&&s.length<=4096
function validEvidence(e:Evidence){
  if(e?.kind==='gap'){
    const d=e.data,w=d.window
    return isRate(d.metric)&&d.order.length===2&&d.order.every(iso)&&d.order[0]!==d.order[1]&&
      (typeof w==='string'?windows.includes(w):validYear(w.from)&&validYear(w.through)&&w.from<=w.through)&&
      text(d.stamp.batch)&&text(d.rule)&&text(d.unit)&&text(d.source)&&text(d.stamp.retrieved)&&
      d.rows.length>0&&d.rows.length<=400&&d.rows.every(r=>validYear(r.year)&&[r.a,r.b,r.gap,r.distance].every(Number.isFinite))&&
      d.latest.year===d.rows.at(-1)?.year&&d.latest.distance===d.rows.at(-1)?.distance&&
      d.total.n===d.rows.length&&d.missing.every(validYear)&&d.references.every(r=>validYear(r.year)&&Array.isArray(r.vintages))
  }
  if(e?.kind!=='okun')return false
  const d=e.data
  return iso(d.country)&&validYear(String(d.start))&&validYear(String(d.end))&&text(d.batch)&&text(d.method)&&
    d.n===d.rows.length&&d.n>0&&d.n<=400&&d.rows.every(r=>[r.year,r.g,r.previous,r.u,r.change].every(Number.isFinite))&&
    text(d.formula)&&d.sources.every(s=>text(s.code)&&s.versions.every(text))&&
    (!d.diagnostics||Number.isFinite(d.diagnostics.slope))
}
export function validHistory(entries:SavedFinding[]){
  return Array.isArray(entries)&&new Set(entries.map(e=>e.id)).size===entries.length&&entries.every(e=>
    text(e.id)&&Array.isArray(e.versions)&&e.versions.length>0&&e.versions.every((v,i)=>
      text(v.id)&&Number.isFinite(Date.parse(v.time))&&text(v.view)&&text(v.condition)&&
      (i===0?v.action==='initial':['maintain','withdraw','revise','defer','rebase'].includes(v.action))&&
      (v.event===undefined||text(v.event))&&typeof v.track==='boolean'&&(!v.track||v.evidence.kind==='gap')&&validEvidence(v.evidence)&&
      (v.reviewed===undefined||validEvidence(v.reviewed))))
}
