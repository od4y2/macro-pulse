import { useRef, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { queryId, type Snapshot } from '../shared/model.ts'
import type { Okun } from '../research/okun.ts'
import type { Matrix } from '../comparison/comparisonTypes.ts'
import type { FindingVersion, SavedFinding } from './findingEvidence.ts'
import { reviewFinding, reviewQuery } from './findingReview.ts'
import { appendFinding } from './findingJournal.ts'
import { SavedFacts } from './SaveFinding.tsx'

type Result=ReturnType<typeof reviewFinding>
const signed=(v:number)=>(v>0?'+':'')+v
function Changes({r,v}:{r:Result,v:FindingVersion}){
  const {zh}=useLanguage()
  const d=r.delta
  const notes={
    unchanged:zh?'原窗内没有观测值变化。':'No readings changed in the original window.',
    incompatible:zh?'规则、来源或口径不兼容，暂停条件判断。':'Incompatible method or series. Condition paused.',
    lost:zh?'原样本有读数缺失，暂停条件判断。':'Original observations unavailable. Condition paused.',
    waiting:zh?'仅一方更新，等待另一方同期读数。':'One series updated. Waiting for the other.',
    gap:zh?'紧邻的下一年缺少可比读数，暂停判断。':'The next calendar year is missing. No condition assessed.',
    revised:zh?'历史值修订，不据此判断新趋势。':'Historical revision. No new trend inferred.',
    new:zh?'紧邻的下一年两国均有读数。':'Both readings are available for the immediately following year.',
    both:zh?'原窗有修订，紧邻的下一年两国均有读数。':'This batch revises earlier values and adds both readings for the following year.',
  }
  const unit=zh?' 个百分点':' pp'
  return <>
    <p>{notes[r.kind]}</p>
    {!!r.revised?.length&&<p>{zh?'修订或补录':'Revised or filled'} · {r.revised.join(', ')}</p>}
    {d&&d.baseline!==null&&v.evidence.kind==='gap'&&<>
      <p>{v.evidence.data.latest.year} · {zh?'原差距':'Original gap'} {d.old} → {zh?'同年现值':'Updated baseline'} {d.baseline}{unit} ({signed(d.revision!)})</p>
      {d.next!==null&&<p>{d.added[0]} · {d.next}{unit} · {zh?'较更新后基线 ':'vs updated baseline '}{signed(d.fromBaseline!)}{unit}
        {' · '}{zh?'较原快照 ':'vs original '}{signed(d.fromOriginal!)}{unit}</p>}
      {d.next!==null&&<strong>{d.triggered?(zh?'相对更新后基线，差距扩大。':'The gap widened from the updated baseline.'):
        (zh?'相对更新后基线，差距没有扩大。':'No widening from the updated baseline.')}</strong>}
      {d.next!==null&&(d.fromOriginal!>0)!==d.triggered&&<p className="jWarning">{zh?
        '修订改变了对比方向，应先核对同年基线，不能直接判为趋势反转。':
        'Revisions change the comparison. Check the revised year before inferring a reversal.'}</p>}
    </>}
    {r.current&&r.kind!=='unchanged'&&<details><summary>{zh?'查看这次复查的输入':'Inspect updated inputs'}</summary>
      <SavedFacts e={r.current}/></details>}
  </>
}

export function ReviewFinding({entry,snapshot}:{entry:SavedFinding,snapshot:Snapshot}){
  const {zh}=useLanguage()
  const v=entry.versions.at(-1)!
  const [attempt,retry]=useState(0)
  const [editing,change]=useState<string|null>(null)
  const [failed,fail]=useState(false)
  const lock=useRef(false)
  const {data,error,loading}=useQuery<Matrix|Okun>(reviewQuery(v),queryId(snapshot),attempt)
  const r=data?reviewFinding(v,data,snapshot):null
  const event=r?snapshot.batch_id+'/'+r.kind:undefined
  const revision=v.id+'/'+event
  const pending=r&&(['revised','both','incompatible','lost'].includes(r.kind)||r.delta?.triggered)&&
    !entry.versions.some(p=>p.event===event&&p.action!=='defer')
  async function act(action:Exclude<FindingVersion['action'],'initial'>,text=v.view,condition=v.condition){
    if(!r||lock.current||!text.trim()||(action==='revise'&&editing!==revision))return
    lock.current=true
    try{
      const ok=await appendFinding({view:text.trim(),condition,track:v.track,
        reviewed:action!=='rebase'&&r.kind!=='unchanged'?r.current:undefined,
        evidence:action==='rebase'&&r.current?r.current:v.evidence},{entry,action,event})
      fail(!ok)
      if(ok)change(null)
    }finally{lock.current=false}
  }
  return <div className="findingCheck">
    <div className="jRow">
      <strong>{zh?'复查批次':'Review batch'} · {snapshot.batch_id.slice(0,12)}</strong>
      <button type="button" disabled={loading} onClick={()=>retry(x=>x+1)}>{zh?'刷新复查':'Check again'}</button>
    </div>
    {loading?<p role="status">{zh?'核对中…':'Checking…'}</p>:error||!r?
      <p role="alert">{zh?'暂时无法核对，原快照未改动。':'Cannot check now. Original snapshot retained.'}</p>:<>
      {pending&&<strong className="jWarning" role="status">{zh?'待复查':'Review needed'}</strong>}
      <Changes r={r} v={v}/>
      <div className="jRow">
        <button onClick={()=>void act('maintain')}>{zh?'保留原判':'Maintain'}</button>
        <button onClick={()=>change(revision)}>{zh?'修订判断':'Revise'}</button>
        <button onClick={()=>void act('defer')}>{zh?'暂缓':'Defer'}</button>
        <button onClick={()=>void act('withdraw')}>{zh?'撤回判断':'Withdraw'}</button>
        {r.current&&r.kind!=='unchanged'&&r.kind!=='lost'&&<button onClick={()=>void act('rebase')}>
          {zh?'用新证据建立基线':'Use new evidence as baseline'}</button>}
      </div>
      {editing&&editing!==revision&&<p role="alert">{zh?'记录或批次已变化，请核对后重新修订。':'The entry or batch changed. Review it before editing again.'}</p>}
      {editing===revision&&<form key={revision} onSubmit={event=>{
        event.preventDefault()
        const fields=new FormData(event.currentTarget)
        void act('revise',String(fields.get('view')),String(fields.get('condition')))
      }}>
        <label>{zh?'我认为':'My interpretation'}<textarea required name="view" defaultValue={v.view} maxLength={4096}/></label>
        <label>{zh?'什么会让我改变想法':'What would change my mind'}<textarea name="condition" defaultValue={v.condition} maxLength={4096}/></label>
        <div className="jRow"><button type="submit">{zh?'保存新版本':'Save new version'}</button>
          <button type="button" onClick={()=>change(null)}>{zh?'取消':'Cancel'}</button></div>
      </form>}
      {failed&&<p role="alert">{zh?'写入失败或记录已变，请重新核对。':'Storage failed or the entry changed. Recheck first.'}</p>}
    </>}
  </div>
}
