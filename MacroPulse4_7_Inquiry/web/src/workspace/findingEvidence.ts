import { crossLink, validCross, type CrossProof } from './crossEvidence.ts'
import { studyHref, validStudy, type StudyData } from './studyEvidence.ts'
import { validFive, originalRows, summarizeYears, type RateEvidence } from '../research/annualGap.ts'
import { comparisonHref, okunHref, type Okun } from '../research/okun.ts'
import { isRate } from '../shared/evidence.ts'
import { windows } from '../shared/model.ts'
import { validYear } from '../research/guideRoute.ts'

export type Evidence={kind:'cross',data:CrossProof}|{kind:'study',data:StudyData}|{kind:'gap',data:RateEvidence}|{kind:'okun',data:Okun}
export type DraftFinding={
  evidence:Evidence,view:string,condition:string,track:boolean,reviewed?:Evidence,
  question?:string,rolling?:boolean,rank?:boolean,below?:number,beforeRoll?:Evidence,
}
export type FindingVersion=DraftFinding&{
  id:string,time:string,action:'initial'|'maintain'|'revise'|'withdraw'|'defer'|'rebase',event?:string
  schema?:2,parent?:string|null
}
export type SavedFinding={id:string,versions:FindingVersion[]}

// Only a fresh public query is constructed. Never retain the address bar,
// draft text, an arbitrary redirect, or private evidence in a shareable URL.
export function reopen(e:Evidence){
  if(e.kind==='cross')return crossLink(e.data)
  if(e.kind==='study')return studyHref(e.data)
  if(e.kind==='gap')return comparisonHref(e.data)
  const {country,start,end}=e.data
  return okunHref({country,start:String(start),end:String(end)},true)
}

const iso=(s:string)=>typeof s==='string'&&/^[A-Z]{3}$/.test(s)
const text=(s:unknown)=>typeof s==='string'&&s.length<=4096
function validEvidence(e:Evidence){
  if(e?.kind==='cross')return validCross(e.data)
  if(e?.kind==='study')return validStudy(e.data)
  if(e?.kind==='gap'){
    const d=e.data,w=d.window
    if((d.origin!==undefined||d.ten!==undefined)&&(!validFive(d)||!validEvidence({kind:'gap',data:d.origin!})))return false
    const years=originalRows(d).map(r=>r.year)
    if(d.omit!==undefined||d.skipped!==undefined||d.sample!==undefined){
      const total=summarizeYears(d.rows)
      if(d.intent!=='mean'||!d.omit||!validYear(d.omit)||d.skipped?.year!==d.omit||
        ![d.skipped.a,d.skipped.b,d.skipped.gap,d.skipped.distance].every(Number.isFinite)||
        !Array.isArray(d.sample)||d.sample.length<3||d.sample.some((y,i)=>!validYear(y)||i>0&&y<=d.sample![i-1])||
        years.join()!==d.sample.join()||d.references.map(r=>r.year).join()!==years.join()||
        d.missing.some(y=>years.includes(y))||!d.id.endsWith('/omit/'+d.omit+'/'+years)||
        !total||Object.entries(total).some(([k,v])=>d.total[k as keyof typeof total]!==v))return false
    }
    return isRate(d.metric)&&d.order.length===2&&d.order.every(iso)&&d.order[0]!==d.order[1]&&
      (d.intent===undefined||['mean','count','trend','last','distance'].includes(d.intent))&&
      (d.timeMode===undefined||['calendar','fixed','legacy','matched'].includes(d.timeMode))&&
      (d.timeMode==='matched'?d.members?.join()===years.join():d.members===undefined)&&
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
function validOptions(v:FindingVersion){
  if(v.question!==undefined&&!text(v.question))return false
  const intent=v.evidence.kind==='gap'?v.evidence.data.intent:undefined
  if(v.evidence.kind==='gap'&&(v.evidence.data.omit||v.evidence.data.origin)&&(v.rolling||v.track))return false
  if([v.rolling,v.rank].some(x=>x!==undefined&&typeof x!=='boolean'))return false
  if(v.rolling||v.rank)return intent==='mean'&&!v.track&&v.below===undefined
  return (!v.track||!intent||intent==='distance')&&(v.below===undefined||v.track&&Number.isFinite(v.below)&&v.below>=0)
}
export function validHistory(entries:SavedFinding[]){
  return Array.isArray(entries)&&new Set(entries.map(e=>e.id)).size===entries.length&&entries.every(e=>
    text(e.id)&&!!e.id&&Array.isArray(e.versions)&&e.versions.length>0&&
    new Set(e.versions.map(v=>v.id)).size===e.versions.length&&e.versions.every((v,i)=>
      text(v.id)&&!!v.id&&text(v.time)&&Number.isFinite(Date.parse(v.time))&&text(v.view)&&text(v.condition)&&validOptions(v)&&
      (v.schema===2?v.parent===(i?e.versions[i-1].id:null):v.schema===undefined&&v.parent===undefined&&(!i||!e.versions[i-1].schema))&&
      (i===0?v.action==='initial':['maintain','withdraw','revise','defer','rebase'].includes(v.action))&&
      (v.event===undefined||text(v.event))&&typeof v.track==='boolean'&&(!v.track||v.evidence.kind==='gap')&&validEvidence(v.evidence)&&
      (v.beforeRoll===undefined||!!v.rolling&&v.beforeRoll.kind==='gap'&&validEvidence(v.beforeRoll))&&
      (v.reviewed===undefined||validEvidence(v.reviewed))))
}
