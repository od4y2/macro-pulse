import { useState } from 'react'
import { blindSample, dailyHref, type Issue } from './dailyModel.ts'
import { useLanguage } from './Language.tsx'

type Rating={category:string,reason:string}
const categories=['新增认识','值得跟踪','已知或重复','证据不足']
const english=['New insight','Worth tracking','Already known or repeated','Insufficient evidence']

export function DailyTrial({issue:d}:{issue:Issue}){
  const {zh,tr}=useLanguage()
  const [ratings,set]=useState<Record<string,Rating>>({})
  const [revealed,reveal]=useState(false)
  const {rule,recent,sample,unknown,reasons,eligible,selected,total}=blindSample(d)
  const labels=zh?categories:english
  const pending=sample.filter(e=>!ratings[e.id]?.category||!ratings[e.id]?.reason.trim()).length
  const missed=recent.filter(e=>!rule.includes(e)&&categories.slice(0,2).includes(ratings[e.id]?.category))
  const anonymous=sample.map((e,i)=>({number:i+1,title:e.title,fact:e.fact,day:e.day,source:e.org,published:e.published}))
  const report={
    edition:d.edition,cutoff:d.cutoff,rule_version:d.rule_version,total,selected,reasons,eligible,
    unknown:unknown.map(e=>e.id),sample:sample.map((e,i)=>({...anonymous[i],id:e.id,...ratings[e.id],rule:rule.includes(e),recent:recent.includes(e)})),
    missed:missed.map(e=>e.id),
  }
  function download(){
    const url=URL.createObjectURL(new Blob([JSON.stringify(revealed?report:anonymous,null,2)],{type:'application/json'}))
    const a=document.createElement('a')
    a.href=url
    a.download='Daily-'+(revealed?'review-':'blind-')+d.edition+'.json'
    a.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  return <details className="dailyReview dailyTrial">
    <summary>{zh?'选题盲评':'Blind selection review'}</summary>
    <p>{zh?'证据截止':'Cutoff'} {d.cutoff??'—'} · v{d.rule_version??'—'}</p>
    <p>{zh?'资料候选':'Archived candidates'} {total} · {zh?'入选':'Selected'} {selected} · {zh?'可排序':'Eligible'} {eligible} · {zh?'发布时间未确认或仅有日期':'Publication time unknown or date only'} {unknown.length}</p>
    <p>{zh?'未选资料按可核实情况分组。滞后':'Unselected by known condition. Stale'} {reasons.stale} · {zh?'警告':'Warnings'} {reasons.warning} · {zh?'留档':'Retained'} {reasons.retained} · {zh?'具体原因未存档':'Reason unrecorded'} {reasons.unconfirmed}</p>
    {!d.revised_count && <p>{zh?'本期没有修订样本，修订日待评。':'No revision sample. Revision days still need review.'}</p>}
    {!sample.length?<p>{zh?'缺少可对照的同截止资料，暂缓盲评。':'No eligible pair at this cutoff. Review deferred.'}</p>:<>
      <p>{zh?'仅纳入有明确发布时间的有效资料，规则与时间倒序各取':'Only valid records with confirmed timestamps. Each arm contains'} {rule.length}
        {zh?' 条，重合项评一次。可下载匿名材料供未读原刊者评阅。离开本页前请下载结果。':' picks. Rate overlaps once. Download anonymous material for readers unfamiliar with this issue. Download results before leaving.'}</p>
      <button type="button" className="secondary" onClick={download}>{revealed?(zh?'下载评阅结果':'Download results'):(zh?'下载匿名材料':'Download blind set')}</button>
      {sample.map((e,i)=>{
        const rating=ratings[e.id]??{category:'',reason:''}
        return <fieldset key={e.id} disabled={revealed}>
          <legend>{i+1} · {tr(e.title)}</legend>
          <small>{tr(e.org)} · {e.day} · {e.published}</small>
          <p>{tr(e.fact)}</p>
          <select aria-label={(zh?'分类 ':'Category ')+(i+1)} value={rating.category} onChange={ev=>set({...ratings,[e.id]:{...rating,category:ev.target.value}})}>
            <option value="">{zh?'待评':'Pending'}</option>
            {categories.map((c,index)=><option key={c} value={c}>{labels[index]}</option>)}
          </select>
          <textarea aria-label={(zh?'理由 ':'Reason ')+(i+1)} value={rating.reason} placeholder={zh?'写下判断理由':'Explain your choice'} onChange={ev=>set({...ratings,[e.id]:{...rating,reason:ev.target.value}})}/>
        </fieldset>
      })}
      {!revealed?<button className="secondary" disabled={!!pending} onClick={()=>reveal(true)}>
        {pending?(zh?'待评或缺理由 ':'Ratings or reasons missing ')+pending:(zh?'揭晓并汇总':'Reveal and summarize')}</button>:<>
        {[rule,recent].map((rows,index)=><p key={index}><b>{(zh?['规则','时间倒序']:['Rule','Newest first'])[index]} · {rows.length}</b><br/>
          {categories.map((c,j)=>labels[j]+' '+rows.filter(e=>ratings[e.id].category===c).length).join(' · ')}</p>)}
        <p>{zh?'规则可能遗漏':'Potential omissions'} · {missed.length}</p>
        {missed.map(e=><p key={e.id}><a href={dailyHref(d.edition,'entry',e.id)}>{tr(e.title)}</a> · {ratings[e.id].reason}</p>)}
        <p>{zh?'保留原规则。记录遗漏，待多期复现后再考虑调整。':'Keep the current rule. Revisit omissions if they recur across issues.'}</p>
      </>}
    </>}
    <details><summary>{zh?'发布时间待核对':'Unconfirmed publication times'}</summary>
      <p>{unknown.map(e=>e.id).join(' · ')}</p></details>
  </details>
}
