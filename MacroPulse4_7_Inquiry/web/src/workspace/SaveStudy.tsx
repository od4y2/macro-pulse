import { lazy, Suspense, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import type { StudyProps } from './studyEvidence.ts'
import type { Cross } from '../home/cross.ts'

const Compose=lazy(()=>import('./StudyDialog.tsx'))
export type CrossProps={data:Cross,target:string}
export type Confirm=(saved:boolean,undo?:()=>Promise<boolean>)=>void

export function SaveCross(props:CrossProps){
  const {data:d,target}=props
  return <SaveStudy {...props} key={[d.batch_id,d.country,d.year,d.mode,target].join()}/>
}
export function SaveStudy(props:StudyProps|CrossProps){
  const {zh}=useLanguage()
  const [open,set]=useState(false)
  const [saved,confirmed]=useState('')
  const [undo,keep]=useState<()=>Promise<boolean>>()
  const [error,fail]=useState(false)
  const cross='data' in props
  const id=cross?'cross':props.snapshot.batch_id+props.topic+('iso' in props?props.iso+props.selected+props.alternate+props.sample:props.country+props.year)
  return <>
    <button type="button" className="studySave saveFinding secondary" onClick={()=>{confirmed('');fail(false);set(true)}}>
      {cross?(zh?'保存这次对照':'Save this comparison'):zh?'存为我的判断':'Save my judgment'}</button>
    {saved===id&&<>
      <a role="status" href="?page=research&journal=1">{zh?'已保存 · 我的判断':'Saved · My judgments'} →</a>
      {undo&&<button type="button" onClick={async()=>{
        if(await undo()){confirmed('undo');keep(undefined)}else fail(true)
      }}>{zh?'撤销保存':'Undo save'}</button>}
    </>}
    {saved==='undo'&&<a role="status" href="?page=research&journal=1">{zh?'已撤回，可在我的判断恢复':'Withdrawn. Restore in My judgments.'}</a>}
    {error&&<span role="alert">{zh?'未撤回，请核对最新版本。':'Could not withdraw. Check the latest version.'}</span>}
    {open&&<Suspense fallback={<span role="status">{zh?'读取证据…':'Reading evidence…'}</span>}>
      <Compose input={props} close={(ok,withdraw)=>{if(ok){confirmed(id);keep(()=>withdraw)}set(false)}}/>
    </Suspense>}
  </>
}
