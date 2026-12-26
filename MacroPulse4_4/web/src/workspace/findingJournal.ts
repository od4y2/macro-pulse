import { useSyncExternalStore } from 'react'
import { journalLock, maxJournalBytes, newId } from './journalStorage.ts'
import { validHistory, type DraftFinding, type SavedFinding, type FindingVersion } from './findingEvidence.ts'

// v1 rejects unknown fields in any entry. Keep 4.1 evidence in a separate
// local document so the original reader and its backups stay usable.
export const findingKey='macropulse.personal.findings.v1'
const listeners=new Set<()=>void>()
function raw(){
  try{return localStorage.getItem(findingKey)??'[]'}catch{return null}
}
export function readFindings(source=raw()):SavedFinding[]|null{
  if(source===null||source.length>maxJournalBytes)return null
  try{
    const data=JSON.parse(source)
    return validHistory(data)?data:null
  }catch{return null}
}
function subscribe(listener:()=>void){
  const refresh=(e:StorageEvent)=>{if(!e.key||e.key===findingKey)listener()}
  listeners.add(listener)
  window.addEventListener('storage',refresh)
  return ()=>{listeners.delete(listener);window.removeEventListener('storage',refresh)}
}
export function useFindings(){
  return readFindings(useSyncExternalStore(subscribe,raw))
}

type Update={entry:SavedFinding,action:Exclude<FindingVersion['action'],'initial'>,event?:string}
export async function appendFinding(input:DraftFinding,update?:Update){
  const version:FindingVersion={...structuredClone(input),time:new Date().toISOString(),id:newId(),
    action:update?.action??'initial',event:update?.event}
  return journalLock(findingKey,allowed=>{
    if(!allowed)return false
    const source=raw(),all=readFindings(source)
    if(!all)return false
    if(update){
      const entry=all.find(e=>e.id===update.entry.id)
      if(!entry||entry.versions.at(-1)?.id!==update.entry.versions.at(-1)?.id)return false
      entry.versions.push(version)
    }else all.unshift({id:newId(),versions:[version]})
    const next=JSON.stringify(all)
    if(!readFindings(next)||new TextEncoder().encode(next).length>maxJournalBytes||raw()!==source)return false
    try{localStorage.setItem(findingKey,next)}catch{return false}
    listeners.forEach(fn=>fn())
    return true
  })
}
