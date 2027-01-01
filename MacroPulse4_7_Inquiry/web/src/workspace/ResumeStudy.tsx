import { lazy, Suspense, useSyncExternalStore } from 'react'
import type { Snapshot } from '../shared/model.ts'

// Keep evaluation of personal evidence out of a first visit. Only the journal
// reader parses these documents and decides whether a return link is valid.
const Study=lazy(()=>import('./PendingFindings.tsx'))
function hasStudy(){
  try{
    return ['findings','contrasts','studies','cross'].some(name=>{
      const raw=localStorage.getItem('macropulse.personal.'+name+'.v1')
      return !!raw&&raw!=='[]'
    })
  }catch{return false}
}
function listen(refresh:()=>void){
  window.addEventListener('storage',refresh)
  return ()=>window.removeEventListener('storage',refresh)
}
export function ResumeStudy({snapshot}:{snapshot:Snapshot}){
  return useSyncExternalStore(listen,hasStudy)?<Suspense fallback={null}><Study snapshot={snapshot}/></Suspense>:null
}
