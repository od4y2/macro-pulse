import { useSyncExternalStore } from 'react'
import { factorStorageKey, listHistory, type FactorHistory } from './factorHistory.ts'

const none:FactorHistory[]=[]
let last:string|null=null
let histories:FactorHistory[]|null=none
function read(){
  try{
    const raw=localStorage.getItem(factorStorageKey)
    if(raw!==last){
      histories=raw===null?none:listHistory()
      last=raw
    }
    return histories
  }catch{return null}
}
function listen(refresh:()=>void){
  function changed(event:StorageEvent){
    if(event.key===null||event.key===factorStorageKey)refresh()
  }
  window.addEventListener('storage',changed)
  window.addEventListener(factorStorageKey,refresh)
  return ()=>{
    window.removeEventListener('storage',changed)
    window.removeEventListener(factorStorageKey,refresh)
  }
}
export function useFactorHistory(){
  return useSyncExternalStore(listen,read,()=>none)
}
