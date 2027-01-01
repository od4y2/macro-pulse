import { useEffect, useMemo, useSyncExternalStore } from 'react'
import { checkStudy, currentChecks, subscribeStudies } from './studyReview.ts'
import type { Snapshot } from '../shared/model.ts'
import { journalLock, maxJournalBytes, newId } from './journalStorage.ts'
import { validHistory, type DraftFinding, type SavedFinding, type FindingVersion } from './findingEvidence.ts'

// v1 rejects unknown fields in any entry. Keep 4.1 evidence in a separate
// local document so the original reader and its backups stay usable.
export const findingKey='macropulse.personal.findings.v1'
// Older readers require every matched member in the calculation. Keep
// contrasts out of their document, even when updating a reviewed version.
export const contrastKey='macropulse.personal.contrasts.v1'
export const studyKey='macropulse.personal.studies.v1'
export const crossKey='macropulse.personal.cross.v1'
export function findingDocument({evidence:e}:DraftFinding){
  if(e.kind==='cross')return crossKey
  return e.kind==='study'||e.kind==='gap'&&e.data.origin?studyKey:e.kind==='gap'&&e.data.omit?contrastKey:findingKey
}
export function isContrast(v:DraftFinding){
  return v.evidence.kind==='gap'&&!!v.evidence.data.omit
}
const documents=[findingKey,contrastKey,studyKey,crossKey]
function raw(key:string){
  try{return localStorage.getItem(key)??'[]'}catch{return null}
}
function decode(source:string|null,key:string):SavedFinding[]|null{
  if(source===null||source.length>maxJournalBytes)return null
  try{
    const data=JSON.parse(source)
    return validHistory(data)&&data.every((e:SavedFinding)=>e.versions.every(v=>findingDocument(v)===key))?data:null
  }catch{return null}
}
export function readFindings(source=raw(findingKey),variants=raw(contrastKey),studies=raw(studyKey),comparisons=raw(crossKey)){
  const parts=[source,variants,studies,comparisons].map((raw,i)=>decode(raw,documents[i]))
  const rows=parts.flatMap(part=>part??[]).sort((x,y)=>y.versions[0].time.localeCompare(x.versions[0].time))
  if(parts.includes(null))return rows.length?Object.assign(rows,{partial:true}):null
  return rows as SavedFinding[]&{partial?:boolean}
}
function subscribe(listener:()=>void){
  const refresh=(e:StorageEvent)=>{if(!e.key||documents.includes(e.key))listener()}
  window.addEventListener('storage',refresh)
  return ()=>window.removeEventListener('storage',refresh)
}
function subscribeChecks(fn:()=>void){
  const remove=subscribeStudies(fn)
  window.addEventListener('online',fn)
  window.addEventListener('offline',fn)
  return ()=>{remove();window.removeEventListener('online',fn);window.removeEventListener('offline',fn)}
}
export function useFindings(snapshot?:Snapshot){
  const a=useSyncExternalStore(subscribe,()=>raw(findingKey))
  const b=useSyncExternalStore(subscribe,()=>raw(contrastKey))
  const c=useSyncExternalStore(subscribe,()=>raw(studyKey))
  const d=useSyncExternalStore(subscribe,()=>raw(crossKey))
  const entries=useMemo(()=>readFindings(a,b,c,d),[a,b,c,d])
  const online=useSyncExternalStore(subscribeChecks,()=>navigator.onLine?currentChecks():-1)>=0
  // A reading completion only updates the presentation. Retry failed requests
  // on reconnect or when a saved record changes, never on a response loop.
  useEffect(()=>{
    if(snapshot&&online)for(const e of entries??[]){
      const v=e.versions.at(-1)!
      if(v.action!=='withdraw'&&v.evidence.kind==='study')checkStudy(v.evidence.data,snapshot)
    }
  },[entries,snapshot,online])
  return entries
}

type Update={entry:SavedFinding,action:Exclude<FindingVersion['action'],'initial'>,event?:string}
export async function appendFinding(input:DraftFinding,update?:Update,receipt?:(entry:SavedFinding)=>void){
  const version:FindingVersion={...structuredClone(input),time:new Date().toISOString(),id:newId(),schema:2,
    parent:update?.entry.versions.at(-1)?.id??null,
    action:update?.action??'initial',event:update?.event}
  const key=findingDocument(input)
  return journalLock(key,allowed=>{
    if(!allowed)return false
    const source=raw(key),all=decode(source,key)
    if(!all)return false
    if(update){
      const entry=all.find(e=>e.id===update.entry.id)
      if(!entry||entry.versions.at(-1)?.id!==update.entry.versions.at(-1)?.id)return false
      entry.versions.push(version)
    }else all.unshift({id:newId(),versions:[version]})
    const next=JSON.stringify(all)
    if(!decode(next,key)||new TextEncoder().encode(next).length>maxJournalBytes||raw(key)!==source)return false
    try{localStorage.setItem(key,next)}catch{return false}
    if(raw(key)!==next)return false
    if(typeof StorageEvent!=='undefined')window.dispatchEvent(new StorageEvent('storage',{key}))
    if(!update)receipt?.(all[0])
    return true
  })
}
