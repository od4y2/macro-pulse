import { useEffect, useState } from 'react'
import { RefreshCw } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import type { Snapshot } from '../shared/model.ts'
import { readExpiry } from '../shared/runtime.ts'
import type { snapshotStatus } from './snapshotStatus.ts'

type Props={
  snapshot:Snapshot, display:ReturnType<typeof snapshotStatus>, date:string,
  available:boolean, loading:boolean, error:string, retry:()=>void
}

export function DataStatus({snapshot,display,date,available,loading,error,retry}:Props){
  const {tr,zh}=useLanguage()
  const {cached,frozen,retrieved}=snapshot
  const {edition,state,progress,status,reload}=display
  const expiry=readExpiry(snapshot)
  const [expired,expire]=useState(false)
  useEffect(()=>{
    const ms=expiry-Date.now()
    expire(ms<=0)
    if(!Number.isFinite(ms)||ms<=0)return
    const timer=setTimeout(()=>expire(true),ms)
    return ()=>clearTimeout(timer)
  },[expiry])
  const outdated=!frozen&&!cached&&expired
  const action=available?(zh?'载入新版数据':'Load published data'):loading?progress:error||cached?tr('Retry'):reload
  return <div className="batchTools">
    <span className="batchSummary" title={tr('Retrieved')+' · '+new Date(retrieved).toISOString()}>
      <span role="status" data-state={state}>
        {available?(zh?'有新版数据':'New data available'):loading?(edition?tr('Loading observations…'):progress):status}
      </span>
      <time dateTime={retrieved} className={outdated?'outdated':undefined}
        title={outdated?tr('The current batch is over 15 minutes old.'):undefined}>
        {outdated?(zh?'读取已超 15 分钟':'Read over 15 min ago'):edition?date:(zh?'读取于 ':'Read ')+date}
      </time>
    </span>
    {(available||!edition||error||cached)&&<button aria-label={action} title={action} aria-busy={loading}
      aria-describedby={error?'batchError':undefined} onClick={retry} disabled={loading}>
      <RefreshCw size={15}/><span>{action}</span>
    </button>}
  </div>
}
