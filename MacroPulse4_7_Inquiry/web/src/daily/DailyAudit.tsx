import { Download } from 'lucide-react'
import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import type { Issue, RecordItem } from './dailyModel.ts'

const statusLabels={
  independent:['独立证据日','Independent evidence date'],
  same_day:['同日另一期','Another issue on the same date'],
  repeated_evidence:['沿用相同资料及版本','Same records and versions'],
  unverified:['版本记录不全','Incomplete version records'],
}
const armLabels={
  recent:['按发布时间','By publication time'],
  published_rule:['正式入选','Published selection'],
  quantitative:['量化筛选','Quantitative screen'],
} as const
const reasons:Record<string,[string,string]>={
  ambiguous_record:['资料编号冲突','Ambiguous record ID'],
  duplicate_event:['同事件的其他记录','Another record of the same event'],
  identity_unverified:['缺少版本或原文','Missing version or source text'],
  secondary_source:['转载或评论','Reprint or commentary'],
  source_limited:['来源状态受限或为初值','Source limitation or provisional reading'],
  invalid_availability:['可得时间无效','Invalid availability timestamp'],
  availability_unknown:['首次可得时间未知','First availability unknown'],
  publication_unknown:['精确发布时间未确认','Exact publication time unconfirmed'],
  after_cutoff:['超过截止点','After the cutoff'],
  not_fresh_at_cutoff:['沿用或较早发布','Carried forward or published earlier'],
  source_not_current:['来源滞后','Source is stale'],
  unidentified:['资料待核实','Unidentified material'],
  clue_only:['线索资料','Contextual lead'],
  previously_observed:['版本此前已收录','Version previously observed'],
  did_not_meet_selection:['未达到当期入选要求','Did not meet the original selection rule'],
  anomaly:['异常值','Anomaly'],
  turning_point:['转折','Turning point'],
  structural:['结构变化','Structural change'],
  component_divergence:['分项背离','Component divergence'],
  diffusion:['变化扩散','Diffusion'],
  correct:['复核修订','Review a correction'],
  review:['核对信号','Check a signal'],
  research:['继续研究','Further research'],
  archive:['留档','Archive'],
}

export function EditorialAudit({issue,inspect}:{issue:Issue,inspect:(entry:RecordItem)=>void}){
  const {tr,zh}=useLanguage()
  const [recordsOpen,showRecords]=useState(false)
  const audit=issue.audit
  if(!audit)return null
  const {comparison,history}=audit
  const label=(reason:string)=>reasons[reason]?.[zh?0:1]??reason
  const records=new Map(issue.entries.map(entry=>[entry.id,entry]))
  function open(id:string){
    const entry=records.get(id)
    return entry&&<button type="button" className="secondary" onClick={()=>inspect(entry)}>{tr(entry.title)}</button>
  }
  function download(){
    const url=URL.createObjectURL(new Blob([JSON.stringify(audit,null,2)],{type:'application/json'}))
    const link=document.createElement('a')
    link.href=url
    link.download='Daily-editorial-'+issue.edition+'.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  return <details className="dailyReview editorialAudit">
    <summary>{zh?'编辑复核 · 选题与留档':'Editorial review · Selection and archive'}</summary>
    <p>{zh?'证据截止':'Evidence cutoff'} <time>{audit.cutoff}</time> · {zh?'原刊规则':'Published rule'} v{audit.original_rule}</p>
    <p>{zh?`三种排序共用 ${comparison.eligible} 条符合条件的资料，每种最多 ${comparison.limit} 条。按事件去重，只纳入截止前有明确发布时间的资料。`:
      `All three methods use the same ${comparison.eligible} eligible records, up to ${comparison.limit} per method. Included events have confirmed timestamps at the cutoff and count once.`}</p>
    {!comparison.comparable_count&&<p role="status">{zh?'至少一种方法没有入选项，本期无等量比较。':'At least one method has no picks. This edition has no equal-size comparison.'}</p>}
    <ul className="editorialArms">
      {(Object.keys(armLabels) as (keyof typeof armLabels)[]).map(arm=><li key={arm}>
        <strong>{armLabels[arm][zh?0:1]}</strong> · {comparison.available_counts[arm]} {zh?'条候选':'candidates'}
        {comparison.arms[arm].length>0&&<ul>{comparison.arms[arm].map(id=><li key={id}>{open(id)}</li>)}</ul>}
      </li>)}
    </ul>
    {comparison.review_omission&&<p>{zh?'待核对的原刊落选项':'Unselected item for review'} {open(comparison.review_omission)}</p>}
    <p>{zh?'本地历史回放使用固定筛选条件。需由读者评阅遗漏、误读和后续支持。':'The local replay uses fixed screening criteria. Omissions, misleading coverage and later support require reader review.'}</p>
    <details>
      <summary>{zh?'期号与独立日期':'Edition and independent dates'} · {audit.independent_days}</summary>
      <ul>{history.map(item=><li key={item.edition}>{item.edition} · {statusLabels[item.status][zh?0:1]}</li>)}</ul>
      <p>{audit.holdout_edition?
        (zh?'待独立评阅的最近一期':'Latest eligible edition reserved for independent review')+' · '+audit.holdout_edition:
        (zh?'独立日期不足，暂无法留出验证日期。':'There are too few independent dates to reserve a review date.')}</p>
    </details>
    <details className="editorialRecords" onToggle={event=>showRecords(event.currentTarget.open)}>
      <summary>{zh?'逐条去留与筛选依据':'Record decisions and screening evidence'}</summary>
      {!audit.source_exclusions&&<p>{zh?'原刊未保存完整的筛除日志。以下量化筛选理由来自回放。':'The edition lacks a complete exclusion log. Screening reasons below come from the replay.'}</p>}
      {audit.source_exclusions?.map(({source,reason,count})=><p key={source+reason}>{tr(source)} · {label(reason)} · {count}</p>)}
      {recordsOpen&&audit.rows.map(row=><details key={row.id}>
        <summary>{tr(records.get(row.id)?.title??row.id)} · {row.id}</summary>
        <p>{row.selection==='major'?(zh?'原刊重点':'Major published pick'):row.selection==='signal'?(zh?'原刊小信号':'Published signal'):
          (zh?'原刊未入选':'Unselected in the original')}{row.archived_reason?' · '+label(row.archived_reason):''}</p>
        <p>{zh?'首次收录':'First intake'} {row.first_seen??'—'} · {zh?'版次首次收录':'First intake of this version'} {row.version_first_seen??'—'} · {zh?'发布时间':'Publication'} {row.published??'—'}</p>
        <code>{row.event} · {row.version??'—'}</code>
        <dl>
          <div><dt>{zh?'新颖性':'Novelty'}</dt><dd>{tr(row.axes.novelty??'—')}</dd></div>
          <div><dt>{zh?'幅度信号':'Magnitude signals'}</dt><dd>{row.axes.magnitude.map(label).join(' · ')||'—'}</dd></div>
          <div><dt>{zh?'相关性 · 原刊问题数':'Relevance · archived questions'}</dt><dd>{row.axes.relevance}</dd></div>
          <div><dt>{zh?'可核对性':'Verifiability'}</dt><dd>{row.axes.reliability==='timestamp'?(zh?'可核对截止时间':'Cutoff can be checked'):label(row.axes.reliability)}</dd></div>
          <div><dt>{zh?'背离':'Divergence'}</dt><dd>{row.axes.divergence.map(label).join(' · ')||'—'}</dd></div>
          <div><dt>{zh?'后续价值':'Follow-up value'}</dt><dd>{row.axes.research?label(row.axes.research):'—'}</dd></div>
        </dl>
        {!!row.exclusions.length&&<p>{row.exclusions.map(label).join(' · ')}</p>}
        {open(row.id)}
      </details>)}
    </details>
    <button className="secondary" type="button" onClick={download}><Download size={15}/>{zh?'下载编辑复核记录':'Download editorial review log'}</button>
  </details>
}
