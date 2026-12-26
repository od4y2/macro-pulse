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
    <small>v{index+1} · {actions[v.action]} · {new Date(v.time).toLocaleString(zh?'zh-CN':'en')}</small>
    <SavedFacts e={v.evidence}/>
    {v.reviewed&&<details><summary>{zh?'本次复查时的证据':'Evidence at review time'}</summary>
      <SavedFacts e={v.reviewed}/></details>}
    <p>{zh?'我认为':'My interpretation'}</p>
    <blockquote>{v.view}</blockquote>
    {v.condition&&<p>{zh?'改变想法的条件':'What would change my mind'} · {v.condition}</p>}
    {v.track&&<p>{zh?'关注下一年绝对差距是否扩大':'Watch for a wider gap next year'}</p>}
    <small>{zh?'这是本机快照，上游版本未锁定。':'Local snapshot. Upstream vintage unpinned.'}</small>
    {(features.B||v.evidence.kind==='gap')&&<a href={reopen(v.evidence)}>
      {zh?'按原条件重开，读取当前批次':'Reopen filters with current data'} →</a>}
  </>
}

export function FindingEntry({entry,snapshot}:{entry:SavedFinding,snapshot?:Snapshot}){
  const {zh}=useLanguage()
  const last=entry.versions.at(-1)!
  return <article className="jPanel savedFinding">
    <SavedVersion v={last} index={entry.versions.length-1}/>
    {entry.versions.length>1&&<details className="findingHistory">
      <summary>{zh?'历史版本':'Earlier versions'} · {entry.versions.length-1}</summary>
      {entry.versions.slice(0,-1).map((v,i)=><section key={v.id}><SavedVersion v={v} index={i}/></section>)}
    </details>}
    {features.B&&last.action!=='withdraw'&&(snapshot&&!snapshot.cached?
      <ReviewFinding entry={entry} snapshot={snapshot}/>:<p>{zh?'离线时保留快照，暂不核对。':'Offline. Snapshot retained, checking paused.'}</p>)}
  </article>
}
