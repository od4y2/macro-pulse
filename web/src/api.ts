import {useState,useEffect} from 'react'
import {request} from './request.ts'

export function useQuery<T>(path:string|null,batch_id:string) {
  const key=JSON.stringify([path,batch_id])
  const [result,set] = useState<{key:string,data:T|null,error:string}|null>(null)
  useEffect(()=>{
    if(!path){set(null);return}
    return request<T>(path,batch_id,data=>set({key,data,error:''}),error=>set({key,data:null,error}))
  },[path,batch_id,key])
  return result?.key===key?{...result,loading:false}:{data:null,error:'',loading:!!path}
}
