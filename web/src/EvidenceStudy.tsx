import {ArrowLeft, ArrowUpRight} from 'lucide-react'
import {useQuery} from './api.ts'
import {dailyHref, dailyTarget, type Issue, type RecordItem} from './dailyModel.ts'
import {useLanguage} from './Language.tsx'
import {JudgmentButton} from './JudgmentCard.tsx'
import {fromDaily} from './judgmentEvidence.ts'
import {SaveStudy} from './Review.tsx'
import {laborHref} from './studyPlan.ts'
import type {Snapshot} from './model.ts'
import './evidence.css'

type DailyRef={edition:string,kind:'entry'|'idea',id:string}
const keys=['edition','record','idea','linkedIdea']
export function sourceFields(params:URLSearchParams){
  return Object.fromEntries([...params].filter(([k])=>keys.includes(k)))
}
export function hasSource(params:URLSearchParams){return keys.some(k=>params.has(k))}
export function evidenceHref(ref:DailyRef,linkedIdea?:string){
  return '?'+new URLSearchParams({page:'research',edition:ref.edition,[ref.kind==='entry'?'record':'idea']:ref.id,...(linkedIdea?{linkedIdea}:{})})
}

export function BackgroundNote(){
  const {zh}=useLanguage()
  const source=sourceFields(new URLSearchParams(location.search))
  return <div className="sourceBanner">
    <span>{zh?'日报线索 · 仅作背景，不能替代原始证据':'Daily context only · Cannot replace the original evidence'}</span>
    <a href={'?'+new URLSearchParams({daily:'1',...source})}>{zh?'回到原资料':'Return to source'}</a>
    <a href={'?'+new URLSearchParams({page:'research',...source})}>{zh?'研究这个问题':'Research this question'}</a>
  </div>
}

function Fact({item:r,edition}:{item:RecordItem,edition:string}){
  const {tr,zh}=useLanguage()
  return <article className="sourceFact">
    <a href={dailyHref(edition,'entry',r.id)}>{tr(r.title)}</a>
    <p>{tr(r.fact)}</p>
    {r.stale&&<p role="status">{tr('本条沿用上次结果。')}</p>}
    {r.warning&&<p role="status">{tr(r.warning)}</p>}
    <small>{tr(r.org)} · {r.id} · {zh?'观测期':'Observation'} {r.period||r.day} · {tr('发布时间')} {r.published||(zh?'未确认':'Unconfirmed')}</small>
    <details><summary>{zh?'口径与来源':'Measures and sources'}</summary>
      <dl>{r.metrics.map(([label,value])=><div key={label}><dt>{tr(label)}</dt><dd>{tr(value)}</dd></div>)}</dl>
      <p>{tr(r.caveat)}</p>
      {r.urls.map((url,i)=><a href={url} key={url} target="_blank" rel="noreferrer">{zh?'原始来源 ':'Source '}{i+1} <ArrowUpRight size={14}/></a>)}
    </details>
  </article>
}

export function EvidenceStudy({snapshot}:{snapshot?:Snapshot}){
  const {zh,tr}=useLanguage()
  const params=new URLSearchParams(location.search)
  const edition=params.get('edition')||''
  const valid=/^\d{4}-\d\d-\d\d-\d{6}-[a-f0-9]{6}$/.test(edition)&&
    keys.every(k=>params.getAll(k).length<=1)&&params.has('record')!==params.has('idea')
  const {data:d,error,loading}=useQuery<Issue>(valid?'/api/daily?edition='+encodeURIComponent(edition):null,'')
  if(loading)return <p role="status">{tr('正在读取本地存档…')}</p>
  const target=d?dailyTarget(params,d):null
  const entry=target?.entry
  const linked=entry?d!.links.filter(i=>i.evidence.includes(entry.id)):[]
  const chosen=params.get('linkedIdea')
  const matches=chosen!==null?linked.filter(i=>i.id===chosen):linked
  const idea=target?.idea??(matches.length===1?matches[0]:undefined)
  if(!d||target?.error||(!entry&&!idea)||(chosen!==null&&matches.length!==1)){
    const missing=error==='Edition unavailable.'
    return <div className="mpLab"><section className="labBox">
      <h2>{zh?'无法核对原文':'Source unavailable'}</h2>
      <p role="alert">{!valid?(zh?'请提供一个有效期号和唯一的资料或猜想编号。':'Provide an edition and exactly one entry or question.'):
        missing?(zh?'本机存档中找不到该期。':'This edition is absent from the local archive.'):
        error?(zh?'暂时无法读取日报存档。':'The archive service is unavailable.'):
        (zh?'本期没有唯一匹配的原文或关联猜想。':'No unique matching source or linked question in this edition.')}</p>
      <code>{keys.map(k=>params.get(k)).filter(Boolean).join(' · ')}</code>
      <div className="labActions"><button className="secondary" onClick={()=>location.reload()}>{tr('Retry')}</button>
        {valid&&<a href={'?daily=1&edition='+edition}>{zh?'核对原期':'Check edition'}</a>}
        <a href="?page=research&guide=1">{zh?'另选研究问题':'Choose another question'}</a>
      </div>
    </section></div>
  }
  const original=entry??idea!
  const ref:DailyRef={edition,kind:entry?'entry':'idea',id:original.id}
  const route=evidenceHref(ref,entry?idea?.id:undefined)
  const fields=sourceFields(new URLSearchParams(route))
  const timeline=idea&&d.timelines?.find(t=>t.id===idea.id&&t.editions.includes(edition))
  const review=timeline?.reviews.at(-1)
  const funding=idea?.id==='us-funding'
  const progress=funding&&review&&!review.gap&&review.state==='待验证'?Math.max(0,3-review.days.length):null
  const required=[...new Set([...(entry?[entry.id]:[]),...idea?.evidence??[]])]
  const facts=required.flatMap(id=>{const rows=d.entries.filter(r=>r.id===id);return rows.length===1?rows:[]})
  const background=funding||entry?.metric==='sofr'
  const backgroundCard=snapshot?.economies.find(e=>e.iso==='USA')?.cards.find(c=>c.indicator_id==='policy_rate')
  const rate=backgroundCard?.latest
  const available=backgroundCard?.points.filter(p=>p.value!==null&&p.provider==='fred'&&p.code==='FEDFUNDS')
    .map(p=>p.period.slice(0,7)).sort()??[]
  const rateAvailable=rate?.source.system==='fred'&&rate.source.code==='FEDFUNDS'&&rate.frequency==='monthly'&&
    rate.unit==='percent_per_annum'&&available.length>0
  const jobs=entry?.annual_context
  const jobsHref=jobs&&laborHref(jobs.country,String(jobs.annual_end),true)+'&'+new URLSearchParams({edition,record:jobs.record,context:'daily'})
  return <div className="mpLab evidenceStudy">
    <section className="labBox">
      <div className="evidenceTop"><a href={dailyHref(edition,ref.kind,ref.id)}><ArrowLeft size={15}/>{entry?(zh?'回到原资料':'Return to source'):(zh?'回到原猜想':'Return to question')}</a>
        <small>{zh?'日报期号':'Edition'} · {edition}</small></div>
      <h2>{tr(idea?.title??original.title)}</h2>
      <small>{zh?'证据截止':'Evidence cutoff'} · {d.cutoff||'—'}　{zh?'规则版本':'Rule'} · {d.rule_version??'—'}</small>
      {!zh&&<p>Untranslated archive text is shown in the original Chinese.</p>}
      {idea?<div className="evidenceRule">
        <strong>{tr(idea.relation)} · {zh?'本期原判':'Archived assessment'} · {tr(idea.state)}</strong>
        <p>{tr(idea.hypothesis)}</p>
        {funding&&<p><b>{zh?'实际检验的推论':'Claim under test'}</b>　{zh?'若只是利率整体调整，高价端利差就不应持续扩大。支持这一推论意味着利差没有持续扩大。':'A general rate adjustment alone should leave the upper-tail spread without sustained widening. Support refers to this claim.'}</p>}
        <p>{tr(idea.update)}</p>
        {review?.gap&&<p role="status">{zh?'证据复核':'Evidence review'} · {tr(review.state)}</p>}
        <dl>{[[tr('另一种解释'),idea.alternative],[tr('什么会支持'),idea.support],[tr('什么会削弱'),idea.weaken]].map(([name,body])=>
          <div key={name}><dt>{name}</dt><dd>{tr(body)}</dd></div>)}</dl>
      </div>:linked.length>1?<div className="labActions">{zh?'请选择关联猜想':'Choose a linked question'}
        {linked.map(i=><a href={evidenceHref(ref,i.id)} key={i.id}>{tr(i.title)}</a>)}</div>:
        <p>{zh?'本期猜想未引用这条资料。保留原始事实，暂不作判断。':'No question in this edition cites this entry. Only the original evidence is shown.'}</p>}
      {progress!==null&&progress>0&&<h3>{zh?'还需要 '+progress+' 个有效日的回购数据':progress+' more effective trading day(s) needed'}</h3>}
      {funding&&review&&<p>{zh?'已核对后续有效日':'Subsequent days checked'} · {review.days.length} / 3　{review.days.map(day=>day.day).join(' · ')}</p>}
      {funding&&!review&&<p>{zh?'原始判据或复核记录不足，无法核实有效日进度。':'Insufficient records to establish review progress.'}</p>}
      {(!idea||idea.state==='待验证'&&!review?.gap)&&<p>{tr(idea?.next??entry!.next)}</p>}
      {!background&&<p>{zh?'这里保留原文与复查条件。目录中尚无经核对、可直接验证这条线索的研究方案。':'This view preserves the source and review conditions. No validated study in the catalog directly tests this question.'}</p>}
      {background&&<p>{zh?'研究目录缺少日频 SOFR 及第 99 百分位序列，无法在这里独立复算。美国月度联邦基金有效利率（FEDFUNDS）属于另一市场，仅供了解利率背景。':'Daily SOFR and its 99th percentile are unavailable for independent calculation here. Monthly US FEDFUNDS covers another market and provides context only.'}</p>}
      {background&&rateAvailable&&<p>{zh?'背景指标可用月份':'Available context months'} · {available[0]} – {available.at(-1)} · {rate.unit_display}　{zh?'本机读取':'Local read'} · {snapshot?.retrieved}</p>}
      {background&&!rateAvailable&&<p>{zh?'当前批次没有可核对的背景指标。':'The contextual series is unavailable in this batch.'}</p>}
      <div className="labActions">
        {background&&rateAvailable&&<a className="secondary" href={'?'+new URLSearchParams({country:'USA',metric:'policy_rate',...fields})}>{zh?'查看背景指标':'View context'} · FEDFUNDS</a>}
        {(!linked.length||idea)&&<JudgmentButton packet={fromDaily(d,entry,idea,route)}/>}
        {(!linked.length||idea)&&<SaveStudy key={route} draft={{kind:'daily',question:idea?.title??original.title,route,options:fields,
          source:{edition,key:ref.kind+'/'+ref.id,title:original.title},version:{configuration:'daily-1'}}}/>}
        <a href="?page=research&guide=1">{zh?'另选研究问题':'Choose another question'}</a>
      </div>
    </section>
    {jobs&&jobsHref&&<section className="labBox dailyResearchContext">
      <h3>{zh?'美国月度就业与年度背景':'US monthly jobs and annual context'}</h3>
      <p>{zh?`原刊记录 ${jobs.period} 的用工与岗位变化。年度研究另查 ${jobs.annual_end-1}–${jobs.annual_end} 年的失业率、就业人口占比和劳动参与率，使用当前可核对的归档版本。`:
        `The edition reports jobs and payroll changes for ${jobs.period}. The annual study uses currently verifiable data for unemployment, the employment share and participation in ${jobs.annual_end-1}–${jobs.annual_end}.`}</p>
      <p>{zh?'年度背景和月度原刊的频率、分母及版本不同。年度研究不能复算这条月度记录，也不能确认哪些数据当时已公开。':
        'Frequency, denominators and vintages differ. The annual study cannot reproduce the monthly observation or establish what was public at the original cutoff.'}</p>
      <a className="secondary" href={jobsHref}>{zh?'查看美国年度就业背景':'Study annual US employment context'}<ArrowUpRight size={15}/></a>
    </section>}
    <section className="labBox">
      <h3>{zh?'本期原始证据':'Evidence in this edition'}</h3>
      {required.length!==facts.length&&<p role="status">{zh?'部分引用在本期不可核实。':'Some citations cannot be verified in this edition.'}</p>}
      {facts.map(r=><Fact key={r.id} item={r} edition={edition}/>)}
    </section>
  </div>
}
