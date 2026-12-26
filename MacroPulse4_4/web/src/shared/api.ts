import { createContext, useContext, useMemo, useState, useLayoutEffect, useEffectEvent } from 'react'
import { request } from './request.ts'

export const BatchRecovery=createContext<(batch:string,path:string,expired:boolean)=>void>(()=>{})

export function useQuery<T>(path:string|null,batch_id:string,attempt=0,jobsWindow=false) {
  const recover=useContext(BatchRecovery)
  const report=useEffectEvent((expired:boolean)=>{
    if(path&&batch_id&&path.split('?')[0]!=='/api/briefing')recover(batch_id,path,expired)
  })
  // Returning to A while B is pending still requires a new confirmation of A.
  const key=useMemo(()=>({path,batch_id,attempt,jobsWindow}),[path,batch_id,attempt,jobsWindow])
  const [result,set] = useState<{key:typeof key,data:T|null,error:string}|null>(null)
  // Start the selected request and cancel the previous one before the first paint.
  // Response processing remains asynchronous.
  useLayoutEffect(()=>{
    if(!path){set(null);return}
    return request<T>(path,batch_id,data=>{
      report(false)
      set({key,data,error:''})
    },(error,status)=>{
      set({key,data:null,error})
      if(status===409)report(true)
    },jobsWindow)
  },[path,batch_id,key])
  return result?.key===key?{...result,loading:false}:{data:null,error:'',loading:!!path}
}
