import { navigate } from '../app/workspaceRoutes.ts'
import { useState } from 'react'
import { appendFinding } from './findingJournal.ts'
import type { Snapshot } from '../shared/model.ts'
import { ReviewFinding } from './ReviewFinding.tsx'
import type { SavedFinding } from './findingEvidence.ts'
import { useLanguage } from '../shared/Language.tsx'
import { features } from '../shared/features.ts'
import { reopen, type FindingVersion } from './findingEvidence.ts'
import { SavedFacts } from './SaveFinding.tsx'

function SavedVersion({v,index}:{v:FindingVersion,index:number}){
  const {zh}=useLanguage()
  const actions={
    initial:zh?'原判':'Original',maintain:zh?'保留':'Maintained',revise:zh?'修订':'Revised',
    defer:zh?'暂缓':'Deferred',withdraw:zh?'已撤回':'Withdrawn',rebase:zh?'新基线':'Rebased',
  }
  return <>
    <small>v{index+1} · {v.event==='restore'?(zh?'已恢复':'Restored'):actions[v.action]} · {new Date(v.time).toLocaleString(zh?'zh-CN':'en')}</small>
    {v.evidence.kind!=='cross'&&<p>{v.question||(zh?'未记录原问':'Original question not recorded')}</p>}
    <SavedFacts e={v.evidence}/>
    {v.beforeRoll&&<details><summary>{zh?'换窗前修订原值':'Revised inputs before rolling'}</summary>
      <SavedFacts e={v.beforeRoll}/></details>}
    {v.reviewed&&<details><summary>{zh?'本次复查时的证据':'Evidence at review time'}</summary>
      <SavedFacts e={v.reviewed}/></details>}
    {v.view&&<><p>{zh?'我认为':'My interpretation'}</p><blockquote>{v.view}</blockquote></>}
    {v.condition&&<p>{zh?'由我判断':'Manual condition'} · {v.condition}</p>}
    {v.track&&<p>{v.below!==undefined?(zh?'下一年绝对差严格低于 ':'Next absolute gap strictly below ')+v.below+' pp':
      zh?'关注下一年绝对差距是否扩大':'Watch for a wider gap next year'}</p>}
    {v.evidence.kind==='gap'&&v.evidence.data.intent==='mean'&&<p>
      {v.rolling?(zh?'滚动十年':'Rolling ten years'):(zh?'固定原年':'Fixed years')}
      {v.rank&&(zh?' · 排序反转时提醒':' · Flag rank reversals')}</p>}
    <small>{zh?'这是本机快照，上游版本未锁定。':'Local snapshot. Upstream vintage unpinned.'}</small>
    {(features.B||v.evidence.kind==='gap')&&<a href={reopen(v.evidence)} onClick={ev=>{
      if(v.evidence.kind!=='cross'||ev.button||ev.ctrlKey||ev.metaKey||ev.altKey||ev.shiftKey)return
      ev.preventDefault()
      const order=Array.from(document.querySelectorAll('.savedFinding')).indexOf(ev.currentTarget.closest('article')!)+1
      const selector='.savedFinding:nth-of-type('+order+') > a'
      history.replaceState({...history.state,restoreCompare:{selector,y:scrollY}},'')
      navigate(ev.currentTarget.search,undefined,{crossFrom:true})
    }}>
      {zh?'按原条件重开，读取当前批次':'Reopen filters with current data'} →</a>}
  </>
}

export function FindingEntry({entry,snapshot}:{entry:SavedFinding,snapshot?:Snapshot}){
  const {zh}=useLanguage()
  const [failed,fail]=useState(false)
  const last=entry.versions.at(-1)!
  return <article className="jPanel savedFinding" id={'finding-'+entry.id} tabIndex={-1}>
    <SavedVersion v={last} index={entry.versions.length-1}/>
    {entry.versions.length>1&&<details className="findingHistory">
      <summary>{zh?'历史版本':'Earlier versions'} · {entry.versions.length-1}</summary>
      {entry.versions.slice(0,-1).map((v,i)=><section key={v.id}><SavedVersion v={v} index={i}/></section>)}
    </details>}
    {last.action==='withdraw'&&last.evidence.kind==='cross'&&<>
      <button type="button" onClick={async()=>fail(!await appendFinding({
        evidence:last.evidence,view:last.view,condition:last.condition,track:false,rank:last.rank,rolling:last.rolling
      },{entry,action:'maintain',event:'restore'}))}>{zh?'恢复对照':'Restore comparison'}</button>
      {failed&&<p role="alert">{zh?'恢复失败，请重新核对。':'Restore failed. Please recheck.'}</p>}
    </>}
    {features.B&&last.action!=='withdraw'&&(snapshot&&!snapshot.cached&&!snapshot.warning&&navigator.onLine!==false?
      <ReviewFinding entry={entry} snapshot={snapshot}/>:<p>{zh?'离线时保留快照，暂不核对。':'Offline. Snapshot retained, checking paused.'}</p>)}
  </article>
}
