import { features } from '../shared/features.ts'
import { rememberPublicBatch, type PublicBatches } from '../shared/publicHistory.ts'
import { hosted } from '../shared/runtime.ts'
import { restore } from "./Continue.tsx"
import { useLanguage } from '../shared/Language.tsx'
import { useLayoutEffect, useRef, useState } from 'react'
import { queryId, type Metric, type Snapshot } from '../shared/model.ts'
import { prepareStartup, request, startStudy } from '../shared/request.ts'
import { annualStartupPath } from '../research/guideRoute.ts'
import { snapshotCatalog } from './snapshotCatalog.ts'
import { currentMetric, dashboardEdition } from './workspaceRoutes.ts'

if(typeof window!=='undefined'&&window.mpOverview)prepareStartup('/api/overview?metric='+currentMetric())

// Only reissue the pending read when its batch expires. Writes stay user-initiated.
export function useSnapshot(){
  const {zh}=useLanguage()
  const history=useRef<PublicBatches>({current:null,previous:null})
  const [snapshot,set] = useState<Snapshot|null>(null)
  const [error,fail] = useState('')
  const [loading,busy] = useState(false)
  const [slow,showIndependent]=useState(false)
  const cancel=useRef<(()=>void)|null>(null)
  const pending=useRef<Metric|null>(null)
  const lastRead=useRef(0)
  const recovering=useRef<{from:string,to?:string,path:string}|null>(null)
  function recover(batch:string,path:string,expired:boolean){
    if(!snapshot||queryId(snapshot)!==batch)return
    // Changing a year while recovery is in flight replaces the query. A
    // success on its new parameters still completes this endpoint's retry.
    const endpoint=path.split('?')[0]
    if(!expired){
      if(recovering.current?.to===batch&&recovering.current.path===endpoint)recovering.current=null
      return
    }
    if(pending.current)return
    if(recovering.current?.to===batch){
      fail(zh?'数据批次再次变化，请手动刷新。':'The data changed again. Refresh to retry.')
      return
    }
    recovering.current={from:batch,path:endpoint}
    // Read the server's current batch without forcing another upstream refresh.
    // The changed ID re-runs only still-mounted queries with their latest inputs.
    load(currentMetric(),false,'recover')
  }
  function load(metric:Metric,refresh=false,mode?:'recover'|(()=>boolean)){
    const recovery=mode==='recover'
    const guard=typeof mode==='function'?mode:null
    if(guard&&pending.current)return
    if(!refresh&&pending.current===metric)return
    if(!refresh&&!recovery&&snapshot&&!error&&!pending.current&&Date.now()-lastRead.current<60000&&
      snapshot.economies.every(e=>e.cards.every(c=>c.indicator_id!==metric||!c.latest||c.points.length)))return
    if(!recovery)recovering.current=null
    cancel.current?.()
    // Background work never takes precedence over a foreground request.
    if(!guard){
      pending.current=metric
      fail('')
      busy(true)
    }
    const failed=(message:string)=>{
      if(guard)return
      if(!snapshot&&dashboardEdition()!==null)showIndependent(true)
      pending.current=null;fail(message);busy(false)
    }
    // The public server releases complete editions. A retry only needs the current one.
    const force=refresh&&!hosted
    cancel.current=request<unknown>('/api/overview?metric='+metric+(force?'&refresh=1':''),'',data=>{
      if(guard&&!guard())return
      const current=snapshotCatalog(data)
      if(!current){
        failed('The service returned an incomplete catalog.')
        return
      }
      if(recovery&&recovering.current){
        if(queryId(current)===recovering.current.from){
          failed(zh?'数据批次尚未恢复，请手动刷新。':'The batch is still unavailable. Refresh to retry.')
          return
        }
        recovering.current.to=queryId(current)
      }
      pending.current=null
      lastRead.current=Date.now()
      if(!snapshot){
        restore(current)
        const study=!location.hash&&annualStartupPath(new URLSearchParams(location.search),current)
        if(study)startStudy(queryId(current),study)
      }
      if(features.C)history.current=rememberPublicBatch(history.current,current)
      set(current)
      busy(false)
    },failed)
  }
  useLayoutEffect(()=>{
    load(currentMetric())
    // Do not mount a second Daily reader during an ordinary overview fetch.
    const timer=dashboardEdition()!==null?setTimeout(()=>{if(!lastRead.current)showIndependent(true)},500):undefined
    return ()=>{
      clearTimeout(timer)
      cancel.current?.()
      pending.current=null
    }
  },[])
  return {snapshot,previousSnapshot:history.current.previous,error,loading,slow,recover,load}
}
