import {createContext,useContext,useState,useEffect,useEffectEvent} from 'react'
import {request} from './request.ts'

export const BatchRecovery=createContext<(batch:string,path:string,expired:boolean)=>void>(()=>{})

export function useQuery<T>(path:string|null,batch_id:string) {
  const recover=useContext(BatchRecovery)
  const report=useEffectEvent((expired:boolean)=>{
    if(path&&batch_id&&path.split('?')[0]!=='/api/briefing')recover(batch_id,path,expired)
  })
  const key=JSON.stringify([path,batch_id])
  const [result,set] = useState<{key:string,data:T|null,error:string}|null>(null)
  useEffect(()=>{
    if(!path){set(null);return}
    return request<T>(path,batch_id,data=>{
      report(false)
      set({key,data,error:''})
    },(error,status)=>{
      set({key,data:null,error})
      if(status===409)report(true)
    })
  },[path,batch_id,key])
  return result?.key===key?{...result,loading:false}:{data:null,error:'',loading:!!path}
}
