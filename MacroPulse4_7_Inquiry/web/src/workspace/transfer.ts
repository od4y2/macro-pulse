import { annualRates } from '../shared/evidence.ts'
import { originalRows, rateEvidence } from '../research/annualGap.ts'
import { validYear } from '../research/guideRoute.ts'
import * as factors from '../research/factors/factorHistory.ts'
import * as journal from './journal.ts'
import { journalLock } from './journalStorage.ts'
import { contrastKey, findingKey, studyKey, crossKey, findingDocument } from './findingJournal.ts'
import { validHistory, type SavedFinding, type Evidence } from './findingEvidence.ts'
import { readStorage, storageKey } from './desk.ts'
import { localDesk, mergeBackup, readBackup, maxBackupBytes, maxBackupItems, type DeskData } from './deskModel.ts'

// Workspace and journal chunks can load in either order. Resolve bindings
// only for the requested section after the user opens Local Transfer.
const keys={
  get findings(){return findingKey},
  get legacy(){return journal.storageKey},
  get desk(){return storageKey},
  get factors(){return factors.factorStorageKey},
  get contrasts(){return contrastKey},
  get studies(){return studyKey},
  get cross(){return crossKey},
}
type Group=keyof typeof keys
export const groups=Object.keys(keys) as Group[]
type Counts={added:number,repeated:number,conflicts:number,unrecognized:number}
type Section=Counts&{name:Group,save?:()=>Promise<boolean>}
const stats=():Counts=>({added:0,repeated:0,conflicts:0,unrecognized:0})
const equal=(a:unknown,b:unknown)=>{
  const stable=(v:unknown)=>JSON.stringify(v,(_,x)=>x&&typeof x==='object'&&!Array.isArray(x)?
    Object.fromEntries(Object.keys(x).sort().map(k=>[k,x[k]])):x)
  return stable(a)===stable(b)
}

function check(value:unknown):asserts value{
  if(!value)throw Error('invalid')
}
function parse(raw:string){
  check(raw.length<=maxBackupBytes&&new TextEncoder().encode(raw).length<=maxBackupBytes)
  const data=JSON.parse(raw)
  function guard(value:unknown,depth:number){
    check(depth<=32&&(typeof value!=='number'||Number.isFinite(value)))
    if(value&&typeof value==='object'){
      if(Array.isArray(value))check(value.length<=maxBackupItems)
      for(const [key,v] of Object.entries(value)){
        check(!['__proto__','constructor','prototype'].includes(key))
        guard(v,depth+1)
      }
    }
  }
  guard(data,0)
  return data
}

function audit(e:Evidence){
  if(e.kind==='study'||e.kind==='cross')return // validHistory replays every input slot and computation.
  if(e.kind==='okun'){
    const d=e.data,{rows,n,diagnostics:f}=d
    const close=(value:number|null,x:number)=>value!==null&&Math.abs(value-x)<=1e-8*Math.max(1,Math.abs(value))
    check(d.frequency==='annual'&&d.method==='okun/1'&&equal(d.units,{g:'%',u:'%',change:'pp'})&&
      Number.isFinite(Date.parse(d.retrieved))&&d.sources.length===2&&d.sources.every(s=>typeof s.system==='string'&&
        (!s.adjustments||Array.isArray(s.adjustments)&&s.adjustments.every(x=>typeof x==='string')))&&
      rows.every((r,i)=>Number.isInteger(r.year)&&r.year>(rows[i-1]?.year??d.start!)&&r.year<=d.end!&&
        (r.lag===null||Number.isFinite(r.lag))&&close(r.change,r.u-r.previous)&&
        (rows[i-1]?.year!==r.year-1||r.previous===rows[i-1].u&&r.lag===rows[i-1].g)))
    if(!f){check(d.status==='missing');return}
    // Recompute the displayed OLS fit and bandwidth-one Bartlett interval
    // from the saved pairs. A restored record never needs a network refit.
    const x=rows.reduce((s,r)=>s+r.g,0)/n,y=rows.reduce((s,r)=>s+r.change,0)/n
    const xx=rows.reduce((s,r)=>s+(r.g-x)**2,0)
    const b=rows.reduce((s,r)=>s+(r.g-x)*(r.change-y),0)/xx,a=y-b*x
    check(n>=10&&close(f.slope,b)&&close(f.intercept,a))
    if(d.status==='descriptive'){check(f.se===null&&f.lower===null&&f.upper===null);return}
    const score=rows.map(r=>(r.g-x)*(r.change-a-b*r.g)/xx)
    const se=Math.sqrt(score.reduce((s,z,i)=>s+z*(z+(score[i-1]??0)),0)*n/(n-2))
    check(d.status==='estimated'&&n>=20&&rows.at(-1)!.year-rows[0].year===n-1&&
      close(f.se,se)&&close(f.lower,b-1.96*se)&&close(f.upper,b+1.96*se))
    return
  }
  const d=e.data
  if(d.origin)audit({kind:'gap',data:d.origin})
  const [code,unit]=annualRates[d.metric]
  const original=originalRows(d)
  check(d.frequency==='annual'&&d.transform==='level'&&d.unit===unit&&d.source==='World Bank '+code&&
    d.rule==='annual-distance/1'&&Number.isFinite(Date.parse(d.stamp.retrieved))&&
    original.length===d.references.length&&original.every((r,i)=>r.year>(original[i-1]?.year??'')&&
      r.year===d.references[i].year&&d.references[i].vintages.length===2&&
      d.references[i].vintages.every(s=>s===null||typeof s==='string')))
  const rebuilt=rateEvidence({countries:d.order,frequency:d.frequency,raw_unit:unit,cross_currency:false,
    periods:original.map(r=>r.year),cells:d.order.map((_,i)=>original.map(r=>({source:d.source,vintage:null,
      evidence_label:null,value:i?r.b:r.a})))},d.order,d.metric,
    {batch_id:d.stamp.batch,retrieved:d.stamp.retrieved,revision:d.stamp.revision},'All',{...d,ten:undefined})
  check(!('reason' in rebuilt))
  for(const key of ['rows','skipped','latest','total','tail','move','run','streak','split','sensitivity','headline','sameRoundedMean','per100'] as const)
    check(equal(d[key],rebuilt[key]))
  check(validYear(d.first)&&validYear(d.lastYear!)&&d.first<=d.total.first&&d.lastYear!>=d.total.last&&
    d.missing.every(y=>y>=d.first&&y<=d.lastYear!)&&
    Number(d.lastYear)-Number(d.first)+1===original.length+d.missing.length&&
    new Set([...original.map(r=>r.year),...d.missing]).size===original.length+d.missing.length&&
    original[0].year>=d.first&&original.at(-1)!.year<=d.lastYear!&&
    d.excluded.every((x,i)=>x.year===d.missing[i]&&x.missing.length&&equal(x.missing,d.order.filter(s=>x.missing.includes(s))))&&
    d.excluded.length===d.missing.length&&
    (typeof d.window==='string'||d.window.from===d.first&&d.window.through===d.lastYear))
}
function validFinding(item:SavedFinding,name:Group){
  try{
    check(validHistory([item]))
    const subject=(e:Evidence)=>e.kind==='cross'?
      [e.kind,e.data.country,e.data.year,e.data.mode,e.data.target,e.data.rows.map(r=>r.iso).sort()]:e.kind==='gap'?[e.data.metric,e.data.order,e.data.intent,e.data.omit,e.data.sample,
      ...(e.data.omit?[e.data.window,e.data.timeMode]:[])]:[e.data.country,e.data.start,e.data.end,
      ...(e.kind==='study'?[e.data.topic,e.data.year,e.data.alternate,e.data.swapped,e.data.follow,e.data.originalYear,!!e.data.sample]:[])]
    const first=item.versions[0]
    check(item.versions.every(v=>findingDocument(v)===keys[name]))
    for(const [i,v] of item.versions.entries()){
      check(new Date(v.time).toISOString()===v.time)
      if(!i)check(!v.reviewed&&!v.beforeRoll&&!v.event)
      else {
        const prior=item.versions[i-1]
        check((prior.action!=='withdraw'||name==='cross'&&v.action==='maintain'&&v.event==='restore')&&!!v.event&&v.question===prior.question&&v.track===prior.track&&
          v.rank===prior.rank&&v.below===prior.below&&v.rolling===prior.rolling&&
          (v.action==='rebase'?!v.reviewed:equal(v.evidence,prior.evidence)))
      }
      for(const e of [v.evidence,v.beforeRoll,v.reviewed])if(e){
        check(equal(subject(first.evidence),subject(e)))
        audit(e)
      }
    }
    return true
  }catch{return false}
}

function decode(name:Group,value:unknown){
  if(name==='legacy')return journal.decode(JSON.stringify(value))
  if(name==='factors')return factors.decode(JSON.stringify(value))
  check(Array.isArray(value))
  return value as SavedFinding[]
}
function known(name:Group,row:unknown){
  return name==='legacy'?journal.validEntry(row as journal.Entry):name==='factors'||validFinding(row as SavedFinding,name)
}
function deskData(value:DeskData&{version:number}){
  check(value?.version===1)
  const backup=readBackup(JSON.stringify({...value,format:'macropulse-personal-workspace'}))
  const desk=localDesk(value,null,null)
  if(value.alerts?.observedAt&&!Object.keys(value.alerts.observedAt).length)desk.alerts.observedAt={}
  check(!backup.unrecognized&&(!value.alerts||equal(value.alerts,desk.alerts))&&
    desk.research.length===value.research.length&&desk.pins.length===value.pins.length&&
    desk.indicators.length===value.indicators.length&&desk.countries.length===value.countries.length)
  for(const row of desk.alerts.rows){
    const q=new URLSearchParams(row.href)
    check(!row.href.includes('#')&&q.size===new Set(q.keys()).size&&[...q.keys()].every(k=>
      ['page','country','metric','range','opt_interval','opt_calendar','daily','edition','record','idea'].includes(k)))
  }
  return desk
}
const deskCount=(d:DeskData)=>d.countries.length+d.indicators.length+d.pins.length+d.research.length+
  Number(!!(d.alerts.lastChecked||d.alerts.rows.length||d.alerts.enabled.length||Object.keys(d.alerts.states).length||Object.keys(d.alerts.baseline).length))
function local(name:Group){
  const raw=localStorage.getItem(keys[name])
  if(name==='desk'){
    const current=readStorage()
    check(!current.temporary)
    const d=raw===null?current.data:deskData(parse(raw))
    return {raw,value:{version:1,...d},count:deskCount(d)}
  }
  const value=raw===null?null:parse(raw)
  const rows=raw===null?[]:decode(name,value)
  check(rows.every(row=>known(name,row))&&new Set(rows.map(r=>r.id)).size===rows.length)
  return {raw,value,count:rows.length}
}
const format='macropulse-local-transfer'
export function inventory(){
  return groups.map(name=>{
    try{return local(name).count}catch{return null}
  })
}
export function pack(selected:Group[],expected?:(number|null)[]){
  const manifest=inventory()
  check(!expected||equal(expected,manifest))
  const parts:Partial<Record<Group,unknown>>={}
  let total=0
  groups.forEach((name,i)=>{
    if(selected.includes(name)){
      check(manifest[i]!==null)
      if(!manifest[i])return
      const {count,value}=local(name)
      total+=count
      check(count===manifest[i]&&total<=maxBackupItems)
      parts[name]=value
    }
  })
  const raw=JSON.stringify({format,version:1,manifest:manifest.slice(0,parts.cross?7:parts.studies?6:parts.contrasts?5:4),parts})
  parse(raw)
  return raw
}

function mergeDesk(value:ReturnType<typeof local>['value'],input:Parameters<typeof deskData>[0]){
  const incoming=deskData(input)
  const current=deskData(value)
  const result=mergeBackup(current,{...incoming,unrecognized:0})
  const count=deskCount(incoming)
  // Existing dismissals and watch settings always win. Treat the reminder
  // document as a unit so no state can become attached to a different record.
  if(count>result.changes.length){
    if(equal(incoming.alerts,current.alerts))result.repeated++
    else if(equal(current.alerts,localDesk(null,null,null).alerts)&&!result.conflicts){
      result.data.alerts=incoming.alerts
      result.added++
    }else result.conflicts++
  }
  return {counts:result,next:JSON.stringify({version:1,...result.data})}
}
// Both evidence documents feed one review list and one set of focus targets.
// An ID already owned by the other document must never be assigned twice.
function occupied(name:Group,parts?:Partial<Record<Group,unknown>>){
  const ids=new Set<string>()
  const shared:Group[]=['findings','contrasts','studies','cross']
  if(shared.includes(name))for(const other of shared)if(other!==name){
    const raw=localStorage.getItem(keys[other])
    for(const entries of [parts?.[other],raw&&parse(raw)])if(Array.isArray(entries))
      for(const e of entries)ids.add(e?.id)
  }
  return ids
}
function mergeRows(name:Group,before:unknown,input:unknown,used:Set<string>){
  const rows=new Map((before===null?[]:decode(name,before)).map(row=>[row.id,row]))
  const counts=stats()
  for(const row of decode(name,input)){
    if(!known(name,row)){counts.unrecognized++;continue}
    const existing=rows.get(row.id)
    if(existing)counts[equal(existing,row)?'repeated':'conflicts']++
    else if(used.has(row.id))counts.conflicts++
    else {rows.set(row.id,row);counts.added++}
  }
  const all=[...rows.values()]
  const next=name==='legacy'?journal.encode(all as journal.Entry[]):name==='factors'?
    factors.encode(all as factors.FactorHistory[]):JSON.stringify(all)
  return {counts,next}
}

function preview(name:Group,input:unknown,parts:Partial<Record<Group,unknown>>):Section{
  const {raw,value}=local(name)
  const used=occupied(name,parts)
  const {counts,next}=name==='desk'?mergeDesk(value,input as Parameters<typeof deskData>[0]):mergeRows(name,value,input,used)
  const {added,repeated,conflicts,unrecognized}=counts
  const section:Section={name,added,repeated,conflicts,unrecognized}
  if(added){
    parse(next)
    section.save=async()=>journalLock(keys[name],allowed=>{
      if(!allowed)return false
      const now=local(name)
      if(raw!==now.raw||!equal(value,now.value))return false
      const other=occupied(name)
      if(other.size&&Array.isArray(input)&&input.some(e=>other.has(e?.id)&&!used.has(e?.id)))return false
      localStorage.setItem(keys[name],next)
      if(localStorage.getItem(keys[name])!==next)return false
      if(typeof StorageEvent!=='undefined')window.dispatchEvent(new StorageEvent('storage',{key:keys[name]}))
      return true
    })
  }
  return section
}
export function previewTransfer(raw:string){
  const {format:id,version,manifest,parts}=parse(raw)
  check(id===format&&version===1&&Array.isArray(manifest)&&[4,5,6,7].includes(manifest.length)&&
    manifest.every(n=>n===null||Number.isInteger(n)&&n>=0&&n<=maxBackupItems)&&
    parts&&typeof parts==='object'&&!Array.isArray(parts)&&Object.keys(parts).every(k=>groups.includes(k as Group)))
  const sections:Section[]=[]
  let total=0
  groups.forEach((name,i)=>{
    if(!Object.hasOwn(parts,name))return
    const count=manifest[i]
    check(count>0)
    total+=count
    check(total<=maxBackupItems)
    const section=preview(name,parts[name],parts)
    check(count===section.added+section.repeated+section.conflicts+section.unrecognized)
    sections.push(section)
  })
  return sections
}
export async function restoreTransfer(sections:Section[]){
  const done:Group[]=[],failed:Group[]=[]
  for(const s of sections)if(s.save){
    try{if(await s.save()){done.push(s.name);continue}}catch{/* report section without exposing private content */}
    failed.push(s.name)
  }
  return {done,failed}
}
