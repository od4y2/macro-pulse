import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { useQuery } from '../shared/api.ts'
import { queryId, type Snapshot } from '../shared/model.ts'
import { archiveInsights, compareInsights, type InsightArchive } from './insightHistory.ts'

export function InsightReading({archive}:{archive:InsightArchive}){
  const {zh}=useLanguage()
  const s=archive.snapshot
  return <>
    <p>{archive.summary[zh?0:1]}</p>
    <p className="deskMeta">{s.country} · {s.start}–{s.end} · {zh?'规则':'Rules'} {s.rules} · {s.definition}
      {s.source&&<> · WDI {s.source}</>}</p>
  </>
}

export function InsightChanges({before,after}:{before:InsightArchive,after:InsightArchive}){
  const {zh}=useLanguage()
  const diff=compareInsights(before,after)
  const labels=zh?{definition:'对象、窗口或口径不同，不能直接比较',missing:'原证据有缺口',revision:'历史值修订',
    new:'新增观测',rules:'分析规则更新',coverage:'可比性变化',wording:'仅文字变化',same:'原值未变'}:
    {definition:'Different scope or definition. No direct comparison.',missing:'Missing evidence',revision:'Historical revision',
    new:'Additional observations',rules:'Analysis rules changed',coverage:'Comparability changed',wording:'Wording only',same:'No change in values'}
  const titles:Record<string,string>=zh?{u:'失业率',p:'劳动参与率',e:'就业人口占比',y:'青年失业率',g:'GDP 增速',c:'CPI 通胀率'}:
    {u:'Unemployment',p:'Labor participation',e:'Employment share',y:'Youth unemployment',g:'GDP growth',c:'CPI inflation'}
  const groups=[
    [zh?'原值修订':'Revised values',diff.revised],
    [zh?'补充原值':'Additional values',diff.added],
    [zh?'缺少原值':'Missing values',diff.missing],
  ] as const
  const lang=zh?0:1
  return <div role="status" className="insightChanges">
    <strong>{labels[diff.kind]}{diff.ruleChange&&diff.kind!=='rules'?' · '+labels.rules:''}</strong>
    {groups.map(([title,keys])=>keys.length>0&&<div key={title}>
      <b>{title} · {keys.length}</b>
      {keys.map(key=><p key={key}>
        {titles[key[0]]??key[0]} (%) · {key.slice(2)} · {before.snapshot.facts[key]??'—'} → {after.snapshot.facts[key]??'—'}
      </p>)}
    </div>)}
    {diff.ruleChange&&<p>{zh?'计算规则':'Rules'} · {before.snapshot.rules} → {after.snapshot.rules}</p>}
    {diff.kind==='definition'?<InsightReading archive={after}/>:
      <details className="deskSub">
        <summary>{before.summary[lang]===after.summary[lang]?(zh?'表述未变，查看对照':'Wording unchanged. Compare readings'):
          (zh?'表述更新，查看原话与本次解读':'Wording changed. Compare saved and current readings')}</summary>
        <p>{zh?'原话':'Saved'} · {before.summary[lang]}</p>
        <InsightReading archive={after}/>
      </details>}
  </div>
}

export function LaborArchive({archive,snapshot}:{archive:InsightArchive,snapshot?:Snapshot}){
  const {zh}=useLanguage()
  const [check,set]=useState(false)
  const {country,end}=archive.snapshot
  const enabled=snapshot&&!snapshot.cached
  const {data,error,loading}=useQuery<unknown>(check&&enabled?'/api/labor?'+new URLSearchParams({country,year:String(end)}):null,snapshot?queryId(snapshot):'')
  const after=archiveInsights(data)
  const match=after&&after.snapshot.country===country&&after.snapshot.end===end&&after.snapshot.batch===snapshot?.batch_id
  return <section>
    <strong>{zh?'保存时的分析':'Analysis as saved'}</strong>
    <InsightReading archive={archive}/>
    {enabled&&<button type="button" className="deskButton" onClick={()=>set(!check)}>
      {check?(zh?'收起复算':'Close comparison'):(zh?'按原截止年复算':'Recheck original cutoff')}</button>}
    {!enabled&&<p>{zh?'当前批次未核实，保留历史记录。':'Current batch unverified. Showing saved analysis.'}</p>}
    {enabled&&check&&<><p>{zh?'按当前版本回算，不能还原当时可见信息。':'Recomputed using current versions. Historical availability is unverified.'}</p>
      {loading?<p role="status">{zh?'核对中…':'Checking…'}</p>:error||!match?
        <p role="alert">{zh?'无法核对同一期证据，保留原记录。':'Could not verify this period. Original retained.'}</p>:
        <InsightChanges before={archive} after={after}/>}
    </>}
  </section>
}
