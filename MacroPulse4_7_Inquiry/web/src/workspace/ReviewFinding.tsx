import { useRef, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { queryId, type Snapshot } from '../shared/model.ts'
import type { Okun } from '../research/okun.ts'
import type { Matrix } from '../comparison/comparisonTypes.ts'
import type { FindingVersion, SavedFinding } from './findingEvidence.ts'
import { checkStudy, studyCheck } from './studyReview.ts'
import { crossChanges } from './crossEvidence.ts'
import { changedInputs, studyAnswer } from './studyReading.ts'
import { localReview, reviewFinding, reviewQuery, reviewState } from './findingReview.ts'
import { researchNumber } from '../research/researchFormat.ts'
import { appendFinding } from './findingJournal.ts'
import { SavedFacts } from './SaveFinding.tsx'

type Result=ReturnType<typeof reviewFinding>
const signed=(v:number)=>(v>0?'+':'')+v
function Changes({r,v}:{r:Result,v:FindingVersion}){
  const {zh}=useLanguage()
  const d=r.delta,fills=r.fills??r.backgroundFills
  const revised=r.revised?.filter(y=>!r.filled?.includes(y))
  const notes={
    unchanged:r.background||fills?.length?zh?'保留的读数未变。':'Retained readings are unchanged.':zh?'原窗内没有观测值变化。':'No readings changed in the original window.',
    incompatible:zh?'规则、来源或口径不兼容，暂停条件判断。':'Incompatible method or series. Condition paused.',
    lost:zh?'原样本有读数缺失，暂停条件判断。':'Original observations unavailable. Condition paused.',
    waiting:zh?'仅一方更新，等待另一方同期读数。':'One series updated. Waiting for the other.',
    gap:zh?'紧邻的下一年缺少可比读数，暂停判断。':'The next calendar year is missing. No condition assessed.',
    revised:zh?'历史值修订，不据此判断新趋势。':'Historical revision. No new trend inferred.',
    new:zh?'紧邻的下一年两国均有读数。':'Both readings are available for the immediately following year.',
    both:zh?'原窗有修订，紧邻的下一年两国均有读数。':'This batch revises earlier values and adds both readings for the following year.',
  }
  const unit=zh?' 个百分点':' pp'
  const mean=(m:NonNullable<Result['fixed']>)=>researchNumber(m.gap,5)+unit+
    (!m.gap?(zh?' · 完全持平':' · Exact tie'):Math.abs(m.gap)<.005||researchNumber(m.a)===researchNumber(m.b)?zh?' · 近似持平':' · Nearly tied':'')
  const old=v.evidence,now=r.current
  if(old.kind==='cross'&&now?.kind==='cross')return r.kind==='unchanged'?
    <p>{zh?'固定年份的四格、名单与判据结果未变。':'Inputs, roster and matches unchanged for this year.'}</p>:<>
      {crossChanges(old.data,now.data,zh).map(line=><p key={line}>{line}</p>)}
      <p>{zh?'以上是证据变化。是否调整原判由你决定。':'Only the evidence has been compared. Your interpretation is up to you.'}</p>
      <details><summary>{zh?'查看这次复查的输入':'Inspect updated inputs'}</summary><SavedFacts e={now}/></details>
    </>
  return <>
    {r.background&&<p>{zh?'剔除年原值修订，仅作背景，不改变分母。':'Excluded year revised. Background only, denominator unchanged.'} {r.background}</p>}
    {old.kind==='study'&&now?.kind==='study'&&r.kind==='revised'&&<>
      {changedInputs(old.data,now.data,zh).map(line=><p key={line}>{line}</p>)}
      <p>{zh?'同题重算':'Recalculated'} · {studyAnswer(now.data,zh)}</p>
    </>}
    {old.kind==='gap'&&now?.kind==='gap'&&revised?.map(year=>{
      const a=old.data.rows.find(x=>x.year===year),b=(r.beforeRoll?.kind==='gap'?r.beforeRoll:now).data.rows.find(x=>x.year===year)
      return a&&b&&<p key={year}>{year} · {old.data.order.join(' / ')} · {a.a}% / {a.b}% → {b.a}% / {b.b}%</p>
    })}
    {r.fills&&!revised?.length?(r.kind!=='revised'&&<p>{notes[r.kind==='both'?'new':r.kind]}</p>):<p>{notes[r.kind]}</p>}
    {!!revised?.length&&<p>{zh?'历史值修订':'Revisions'} · {revised.join(', ')}</p>}
    {!!fills?.length&&<p>{zh?'补录另列，未计入固定样本':'Backfilled, outside fixed sample'} · {fills.map(x=>x.year+' ('+x.a+'% / '+x.b+'%)').join(', ')}</p>}
    {r.fixed&&v.evidence.kind==='gap'&&<>
      <p>{v.evidence.data.order.join(' − ')} · {zh?'原均值差':'Original mean gap'} {mean(v.evidence.data.total)}
        {' → '}{zh?'同一组年份修订后':'Same years revised'} {mean(r.fixed)}</p>
      {r.rolled&&<p>{zh?'滚动十年':'Rolling ten years'} · {r.rolled.first}–{r.rolled.last} · {mean(r.rolled)}
        {' · '}{zh?'移出':'Out'} {r.removed?.join(', ')||'—'} · {zh?'纳入':'In'} {r.added?.join(', ')||'—'}</p>}
      {r.switched&&<strong>{zh?'均值排序反转':'Mean rank reversed'}</strong>}
      {r.paused&&<strong>{zh?'样本不齐，暂停滚动判定。':'Incomplete window. Rolling assessment paused.'}</strong>}
    </>}
    {!r.fixed&&d&&d.baseline!==null&&v.evidence.kind==='gap'&&(!v.evidence.data.intent||v.evidence.data.intent==='distance')&&<>
      <p>{v.evidence.data.latest.year} · {zh?'原差距':'Original gap'} {d.old} → {zh?'同年现值':'Updated baseline'} {d.baseline}{unit} ({signed(d.revision!)})</p>
      {d.next!==null&&<p>{d.added[0]} · {d.next}{unit} · {zh?'较更新后基线 ':'vs updated baseline '}{signed(d.fromBaseline!)}{unit}
        {' · '}{zh?'较原快照 ':'vs original '}{signed(d.fromOriginal!)}{unit}</p>}
      {d.next!==null&&<strong>{v.below!==undefined?
        (d.triggered?(zh?'低于阈值':'Below threshold'):(zh?'未低于阈值':'Not below threshold'))+' '+v.below+unit:
        d.triggered?(zh?'相对更新后基线，差距扩大。':'The gap widened from the updated baseline.'):
        (zh?'相对更新后基线，差距没有扩大。':'No widening from the updated baseline.')}</strong>}
      {d.next!==null&&(d.fromOriginal!>0)!==(d.fromBaseline!>0)&&<p className="jWarning">{zh?
        '修订改变了对比方向，应先核对同年基线，不能直接判为趋势反转。':
        'Revisions change the comparison. Check the revised year before inferring a reversal.'}</p>}
    </>}
    {r.beforeRoll&&<details><summary>{zh?'换窗前修订原值':'Revised inputs before rolling'}</summary>
      <SavedFacts e={r.beforeRoll}/></details>}
    {r.current&&<details><summary>{zh?'查看这次复查的输入':'Inspect updated inputs'}</summary>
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
  const cross=v.evidence.kind==='cross'
  const study=v.evidence.kind==='study'||v.evidence.kind==='cross'?v.evidence.data:null
  const query=useQuery<Matrix|Okun>(reviewQuery(v),queryId(snapshot),attempt)
  const r=study?localReview(entry,snapshot)?.review:query.data?reviewFinding(v,query.data,snapshot):null
  const result=study&&studyCheck(study,snapshot)
  const loading=study?result?.pending||!result&&navigator.onLine&&!snapshot.warning:query.loading
  const {event,pending,reset,deferred}:Partial<ReturnType<typeof reviewState>>=r?reviewState(entry,r,snapshot.batch_id):{}
  const revision=v.id+'/'+snapshot.batch_id+'/'+event
  async function act(action:Exclude<FindingVersion['action'],'initial'>,text=v.view,condition=v.condition){
    if(!r||lock.current||!cross&&!text.trim()||(action==='revise'&&editing!==revision))return
    lock.current=true
    try{
      const ok=await appendFinding({view:cross?text:text.trim(),condition,track:v.track,question:v.question,
        below:v.below,rank:v.rank,rolling:v.rolling,beforeRoll:r.beforeRoll,
        reviewed:action!=='rebase'&&r.kind!=='unchanged'?r.current:undefined,
        evidence:action==='rebase'&&r.current?r.current:v.evidence},{entry,action,event:action==='rebase'?reset:event})
      fail(!ok)
      if(ok)change(null)
    }finally{lock.current=false}
  }
  return <div className="findingCheck">
    <div className="jRow">
      <strong>{zh?'复查批次':'Review batch'} · {snapshot.batch_id.slice(0,12)}</strong>
      <button type="button" disabled={loading} onClick={()=>study?checkStudy(study,snapshot,true):retry(x=>x+1)}>{zh?'刷新复查':'Check again'}</button>
    </div>
    {loading?<p role="status">{zh?'核对中…':'Checking…'}</p>:query.error||!r?
      <p role="alert">{zh?'暂时无法核对，原快照未改动。':'Cannot check now. Original snapshot retained.'}</p>:<>
      {pending&&<strong className="jWarning" role="status">{deferred?(zh?'已暂缓，仍可复查':'Deferred for later review'):zh?'待复查':'Review needed'}</strong>}
      <Changes r={r} v={v}/>
      <div className="jRow">
        <button onClick={()=>void act('maintain')}>{zh?'保留原判':'Maintain'}</button>
        <button onClick={()=>change(revision)}>{zh?'修订判断':'Revise'}</button>
        <button onClick={()=>void act('defer')}>{zh?'暂缓':'Defer'}</button>
        <button onClick={()=>void act('withdraw')}>{zh?'撤回判断':'Withdraw'}</button>
        {reset&&<button onClick={()=>void act('rebase')}>
          {zh?'用新证据建立基线':'Use new evidence as baseline'}</button>}
      </div>
    </>}
      {editing&&editing!==revision&&<p role="alert">{zh?'记录或批次已变化，请核对后重新修订。':'The entry or batch changed. Review it before editing again.'}</p>}
      {editing&&<form key={editing} onSubmit={event=>{
        event.preventDefault()
        const fields=new FormData(event.currentTarget)
        void act('revise',String(fields.get('view')),String(fields.get('condition')))
      }}>
        <label>{zh?'我认为':'My interpretation'}<textarea required={!cross} name="view" defaultValue={v.view} maxLength={4096}/></label>
        <label>{zh?'什么会让我改变想法':'What would change my mind'}<textarea name="condition" defaultValue={v.condition} maxLength={4096}/></label>
        <div className="jRow"><button type="submit" disabled={editing!==revision}>{zh?'保存新版本':'Save new version'}</button>
          <button type="button" onClick={()=>change(null)}>{zh?'取消':'Cancel'}</button></div>
      </form>}
      {failed&&<p role="alert">{zh?'写入失败或记录已变，请重新核对。':'Storage failed or the entry changed. Recheck first.'}</p>}
  </div>
}
