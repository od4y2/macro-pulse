import { useSyncExternalStore } from 'react'
import { backupOf, type DeskData } from '../workspace/deskModel.ts'

// A browser download request does not tell us whether a file was written.
// Keep only the request time. No filenames, contents or private notes.
type Receipt='workspace'|'journal'|'journalReasons'|'factors'|`zip.${string}`
const prefix='macropulse.export-request.v1.'
const event='macropulse-export-request'
const temporary=new Map<string,string>()

export function recordExport(kind:Receipt){
  const key=prefix+kind
  const at=new Date().toISOString()
  try{localStorage.setItem(key,at);temporary.delete(key)}
  catch{temporary.set(key,at)}
  globalThis.window?.dispatchEvent(new Event(event))
}
export function recordZipExport(run:string){
  if(/^[a-zA-Z0-9._-]{1,160}$/.test(run))recordExport(`zip.${run}`)
}
export function exportWorkspace(data:DeskData){
  const raw=backupOf(data)
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([raw],{type:'application/json'}))
  link.download='macropulse-workspace.json'
  link.click()
  recordExport('workspace')
  setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
export function exportTime(kind:Receipt){
  const key=prefix+kind
  const fallback=temporary.get(key)??''
  try{
    const value=localStorage.getItem(key)
    return value&&value>fallback&&Number.isFinite(Date.parse(value))&&new Date(value).toISOString()===value?value:fallback
  }catch{return fallback}
}
function subscribe(refresh:()=>void){
  const storage=(change:StorageEvent)=>{
    if(change.key===null||change.key.startsWith(prefix))refresh()
  }
  window.addEventListener(event,refresh)
  window.addEventListener('storage',storage)
  return ()=>{window.removeEventListener(event,refresh);window.removeEventListener('storage',storage)}
}
export function useExportTime(kind:Receipt){
  return useSyncExternalStore(subscribe,()=>exportTime(kind),()=>'')
}
