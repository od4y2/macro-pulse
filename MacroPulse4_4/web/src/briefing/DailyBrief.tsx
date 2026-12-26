import { bilingual } from '../shared/bilingual.ts'
import { hosted, published, readExpiry } from '../shared/runtime.ts'
import { EconomyOption, Flag } from '../shared/Flag.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { useEffect, useRef, useState } from 'react'
import { ArrowRight, ArrowUpRight, Download, FileCheck2, ShieldCheck, Sparkles } from 'lucide-react'
import { useQuery } from '../shared/api.ts'
import { briefingPace, paceSummary } from '../workspace/insights.ts'
import { dateLabel, metrics, type Filter, type Metric, type Snapshot } from '../shared/model.ts'
import { dailyHref, type DailyAnnualContext } from '../daily/dailyModel.ts'
import { BriefingArticle } from './BriefingArticle.tsx'
import { auditReadings, monthlyUpdate, snapshotReadings, type Audit } from './briefingEvidence.ts'
import { briefingStory } from './briefingStory.ts'
import { BriefTopics, useBrief } from './BriefTopics.tsx'
import './dailybrief.css'

type Props = {
  snapshot: Snapshot
  filter: Filter
  select: (patch:Partial<Filter>, page?:'overview'|'provenance'|'daily'|'briefing')=>void
}
type Entry = {
  indicator_id: Metric, title: string, period: string, vintage: string
  value_display: string, unit_display: string, source_label: string, source_url: string|null
  calculation: {delta_display:string}|null, change_reason: string|null
}
type Signal = {status:'divergent'|'aligned'|'no_compatible_window'|'insufficient', note:string}
type Ai = {state:'completed',focus:string[]} | {
  state:'unconfigured'|'invalid'|'ready'|'busy'|'failed'|'limit'
  reason?:'auth'|'timeout'|'provider'|'validation'
}
type Result = {available:false} | {
  available:true, country:string, batch:string, evidence:string, daily_context?:DailyAnnualContext
  themes:{theme:string,label:string,entries:Entry[],empty_reason:string|null}[], signals:Signal[], ai?:Ai
}
type Verified = Extract<Result,{available:true}>

function download(file:string, id:string) {
  const url=URL.createObjectURL(new Blob([file],{type:'application/json;charset=utf-8'}))
  const link=document.createElement('a')
  link.href=url
  link.download='macropulse-briefing-'+id.slice(0,12)+'.json'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}

// Keep the exact canonical Python export intact when downloading it.
function readAudit(result:Verified): Audit|null {
  try {
    const audit:Audit=JSON.parse(result.evidence)
    if(audit.country!==result.country || audit.source!=='deterministic-template' ||
      audit.status!=='preview' || !audit.claims.length) return null
    const source=new Map(audit.observations.map(row=>[row.observation_id,row]))
    for(const claim of audit.claims){
      if(!claim.observation_ids.length || !Object.hasOwn(metrics,claim.indicator)) return null
      for(const id of claim.observation_ids){
        const o=source.get(id)
        if(!o || o.evidence_label!=='real' || o.country_iso3!==audit.country ||
           o.indicator_id!==claim.indicator || !Number.isFinite(o.value)) return null
      }
    }
    return audit
  } catch { return null }
}

function Trace({audit, entry, select}:{audit:Audit,entry:Entry,select:Props['select']}) {
  const {tr,zh}=useLanguage()
  const key=entry.indicator_id
  const statements=audit.claims.filter(c=>c.indicator===key)
  const ids=new Set(statements.flatMap(c=>c.observation_ids))
  const rows=audit.observations.filter(o=>ids.has(o.observation_id))
  return <details className="brFinding">
    <summary>
      <span><strong>{tr(metrics[key].label)}</strong><small>{tr(dateLabel(entry.period,rows.at(-1)?.frequency??'annual'))} · {tr(entry.source_label)}</small></span>
      <span className="brValue">{entry.value_display} {tr(entry.unit_display)}
        <small>{tr(entry.calculation?.delta_display ?? (zh?'缺少可比的相邻观测':entry.change_reason))}</small>
      </span>
    </summary>
    <div className="brProof">
      {statements.map(c=><div key={c.observation_ids.join('/')} id={'br-claim-'+c.claim_id} tabIndex={-1}>
        <p>{zh?tr(metrics[key].label)+' · '+c.period+' · '+(c.difference===undefined?entry.value_display+' '+tr(entry.unit_display):tr(c.delta_display)):c.claim}</p>
        {c.difference!==undefined && <p className="brFormula">{tr(c.formula)} = {tr(c.difference)} · {tr(c.delta_display)}</p>}
      </div>)}
      <h4>{tr("Source observations")}</h4>
      {rows.map(o=><p key={o.observation_id}>
        <strong>{o.period}</strong> · {o.value} {tr(entry.unit_display)} · {tr(o.source_system)} {tr(o.source_code)}
        <small>{tr("Vintage")} {o.vintage} · {tr(o.evidence_label)} · {tr(o.quality_grade)} {tr("· ID")} {o.observation_id.slice(0,16)}</small>
      </p>)}
      <div className="brLinks">
        <button onClick={()=>select({metric:key},'overview')}>{tr("View trend")} <ArrowRight size={14}/></button>
        <button onClick={()=>select({metric:key},'provenance')}>{tr("Provenance")} <ArrowRight size={14}/></button>
        {entry.source_url?.startsWith('https://') && <a href={entry.source_url} target="_blank" rel="noreferrer">
          {tr("Provider")} <ArrowUpRight size={14}/></a>}
      </div>
    </div>
  </details>
}

function showClaim(id:string){
  const claim=document.getElementById('br-claim-'+id)
  const trace=claim?.closest('details')
  if(!claim || !trace)return
  trace.open=true
  claim.focus({preventScroll:true})
  claim.scrollIntoView({block:'center'})
}

// The model can select IDs only. Resolve the entire selection against this local report.
function focusRows(ids:string[],audit:Audit,entries:Entry[]){
  if(!Array.isArray(ids) || !ids.length || ids.length>3 || new Set(ids).size!==ids.length)return null
  const rows=[]
  for(const id of ids){
    const matches=audit.claims.filter(c=>c.claim_id===id)
    if(typeof id!=='string' || !id || matches.length!==1)return null
    const claim=matches[0]
    const entry=entries.find(e=>e.indicator_id===claim.indicator && e.period===claim.period)
    const current=audit.observations.find(o=>o.observation_id===claim.observation_ids.at(-1))
    const prior=claim.difference===undefined?null:audit.observations.find(o=>o.observation_id===claim.observation_ids[0])
    if(!entry || !current || current.period!==claim.period || current.vintage!==entry.vintage ||
      claim.observation_ids.length!==(claim.difference===undefined?1:2) ||
      (claim.difference!==undefined && (!prior || prior.period>=current.period || !claim.delta_display ||
        claim.delta_display!==entry.calculation?.delta_display)))return null
    rows.push({id,entry,current,prior,delta:claim.delta_display})
  }
  return rows
}

function aiNote(ai:Exclude<Ai,{state:'completed'}>|{state:'pending'},zh:boolean){
  const t=bilingual(zh)
  switch(ai.state){
    case 'ready':
      if(!hosted)return t('确认后仅发送本期已核对的公开指标，不发送私人记录。调用可能产生费用。','Only verified public indicators will be sent. Private records stay local. Charges may apply.')
      return t('免费，无需注册。每个经济体每天可新生成一次要点或解读。点击仅将本期已核对的公开指标发给阿里云百炼，费用由本站承担。同一份简报共享结果。',
        'Free, no account needed. One new selection or analysis per economy per day. Only verified public statements go to Alibaba Cloud Model Studio. MacroPulse pays and shares each result.')
    case 'pending': return t('正在从已核对的陈述中选取要点…','Selecting highlights from verified statements…')
    case 'busy': return t('已有请求正在处理。稍后重新核对数据即可查看状态。','A request is in progress. Recheck the sources later for its status.')
    case 'limit': return t('本经济体今日的新生成额度已用完，明天北京时间零点恢复。已有解读和原文仍可查看。','New requests for this economy resume at midnight Beijing time. Saved analyses and reports remain available.')
    case 'invalid':
    case 'unconfigured':
      if(hosted)return t('在线服务未启用，仍可阅读简报。','Online analysis is disabled. The briefing is still available.')
      return (ai.state==='invalid'?t('配置无效。','Invalid configuration. '):t('尚未配置。','Not configured. '))+
        t('在项目根目录双击 Configure-Briefing.command，使用本人百炼北京区的按量计费密钥，然后重新核对数据。',
          'Run Configure-Briefing.command in the project folder with your own pay-as-you-go API key for Beijing, then recheck the sources.')
    case 'failed':
      if(ai.reason==='auth')return t('AI 服务暂时不可用，可继续阅读原文。','AI unavailable. You can still read the report.')
      if(ai.reason==='timeout')return t('请求超时。已保留数据简报，未自动重试。','Request timed out. The data briefing is available. No automatic retry.')
      if(ai.reason==='validation')return t('AI 结果未通过核对，仅显示数据简报。','The AI selection could not be verified. Showing the data briefing only.')
      return t('暂时无法获取 AI 要点。已保留数据简报，未自动重试。','AI highlights unavailable. The data briefing is available. No automatic retry.')
  }
}

function ReportStory({initial,audit,batch,entries,country}:{initial?:Ai,audit:Audit,batch:string,entries:Entry[],country:string}){
  const {zh,tr}=useLanguage()
  const [ai,setAi]=useState<Ai|{state:'pending'}>(initial??{state:'unconfigured'})
  const sent=useRef(false)
  const rows=ai.state==='completed'?focusRows(ai.focus,audit,entries):null
  const state=ai.state==='completed' && !rows?'failed':ai.state
  async function generate(){
    if(sent.current || ai.state!=='ready')return
    sent.current=true
    setAi({state:'pending'})
    const signal=AbortSignal.timeout(45000)
    try{
      const response=await fetch('/api/briefing/ai?country='+encodeURIComponent(audit.country),{
        method:'POST',cache:'no-store',redirect:'error',signal,
        headers:{'X-MacroPulse-Intent':'generate-once','X-MacroPulse-Batch':batch,'X-MacroPulse-Report':audit.report_id},
      })
      if(!response.ok)throw new Error()
      const data=await response.json()
      if(data.country!==audit.country || data.batch!==batch || data.report_id!==audit.report_id ||
        !['completed','failed','invalid','unconfigured','busy','limit'].includes(data.ai?.state)){
        setAi({state:'failed',reason:'validation'})
      }else setAi(data.ai)
    }catch{
      setAi({state:'failed',reason:signal.aborted?'timeout':'provider'})
    }
  }
  const story=briefingStory(auditReadings(audit),rows?.map(r=>r.entry.indicator_id)??['gdp_real_growth','cpi_inflation'],zh)
  const panel=initial && <section className="brAi" data-state={state} aria-live="polite">
    {rows?<div className="brAiFocus">
      <h3><Sparkles size={15}/>{zh?'千问精选指标':'Qwen focus'}</h3>
      {rows.map(({id,entry})=><button type="button" key={id} onClick={()=>showClaim(id)} aria-controls={'br-claim-'+id}>
        {tr(metrics[entry.indicator_id].label)} <ArrowRight size={13}/>
      </button>)}
      <small>{zh?'qwen4-max 仅筛选已核对指标，国别专题独立编写':'qwen4-max selects verified indicators only. The feature is separately authored.'}</small>
    </div>:<div className="brAiHeading">
      <div>
        <h3 className="brTag"><Sparkles size={16}/>{zh?'让千问筛选已核对指标':'Select verified indicators with Qwen'} · qwen4-max</h3>
        <p id="brAiNote">{aiNote(ai.state==='completed'?{state:'failed',reason:'validation'}:ai,zh)}</p>
      </div>
      {state==='ready' && <button className="brAiGenerate" type="button" aria-describedby="brAiNote" onClick={generate}>
        {hosted?(zh?'免费获取 AI 要点':'Get free AI highlights'):(zh?'确认调用一次':'Confirm one request')}<ArrowRight size={16}/>
      </button>}
    </div>}
  </section>
  return story?<BriefingArticle story={story} iso={audit.country} country={country} update={monthlyUpdate(story.year,audit)} inspect={row=>row.claim&&showClaim(row.claim)}>
    {panel}
  </BriefingArticle>:<>
    <p className="notice">{zh?'同期年度数据不足，暂不做跨指标判断。':'Too few aligned annual observations to interpret together.'}</p>
    {panel}
  </>
}

function Findings({result,audit,select,country}:{result:Verified,audit:Audit,country:string,select:Props['select']}) {
  const {tr,zh}=useLanguage()
  const {topic}=useBrief()
  const work=topic==='jobs'||topic==='feature'
  const covered=result.themes.filter(t=>t.entries.length)
  const missing=result.themes.filter(t=>!t.entries.length)
  const reviewed=covered.flatMap(t=>t.entries)
  const divergent=result.signals.filter(s=>s.status==='divergent')
  const remaining=result.signals.filter(s=>s.status!=='divergent')
  const context=result.daily_context
  const pace=work&&briefingPace(audit.country,audit.observations)
  return <div className="brResults">
    <ReportStory key={audit.report_id} initial={result.ai} audit={audit} batch={result.batch} entries={reviewed} country={country}/>
    <div className="brPanel brReport">
      <div>
        <p className="brTag" role="status"><ShieldCheck size={16}/> {zh?'主库指标已核对':'Core indicators checked'}</p>
        <h2>{country} · {reviewed.length} {zh?'项指标':reviewed.length===1?'indicator':'indicators'}</h2>
        <p>{audit.claims.length} {tr("verified statements · checked through")} {tr(audit.cutoff)} UTC</p>
        <small>{tr("Sample")} {audit.sample_id.slice(0,16)} {tr("· report")} {audit.report_id.slice(0,16)}</small>
      </div>
      <button className="secondary" onClick={()=>download(result.evidence,audit.report_id)}>
        <Download size={16}/> {tr("Download evidence (JSON)")}
      </button>
    </div>
    <div className="brMethod">
      <h3>{tr("Trace a finding")}</h3>
      <p>{tr("Expand a row to see its exact inputs. Changes compare consecutive observations. A difference between two percentages is measured in percentage points.")}</p>
    </div>
    <div className="brThemes">
      {covered.map(section=><section key={section.theme} className="brPanel">
        <h3>{tr(section.label)}</h3>
        {section.entries.map(entry=><Trace key={entry.indicator_id} entry={entry} audit={audit} select={select}/>)}
      </section>)}
    </div>
    {missing.length>0 && <small>{tr("Without verified observations ·")} {missing.map(t=>tr(t.label)).join(', ')}</small>}
    {pace&&<section className="brPanel brSignals brPace">
      <h3>{zh?'实际 GDP 增速不同，失业率怎样变化？':'How did unemployment change at different GDP growth rates?'}</h3>
      <p>{paceSummary(pace,zh)}</p>
      <details>
        <summary>{zh?'核对分组年份和计算方法':'Check years and method'}</summary>
        <p>{zh?'用上方证据文件中相邻两年的实际 GDP 增速分组，计算失业率较上年的变化（百分点）。这里只描述同期变化，不能推断因果。':
          'Group adjacent years by real GDP growth and subtract the previous unemployment rate from the current rate in percentage points. The evidence file supports a descriptive comparison only.'}</p>
        {([ [zh?'正增长，增速放缓':'Positive, slower',pace.slower.years],
          [zh?'正增长，增速持平或加快':'Positive, steady or faster',pace.steady.years],
          [zh?'零增长或负增长':'Zero or negative',pace.nonpositive],
          [zh?'缺少本年或上年数据，未分组':'Missing current or previous observations',pace.unmatched] ] as const)
          .map(([name,years])=><p key={name}>{name}（{years.length}） {years.join(zh?'、':', ')||'—'}</p>)}
      </details>
    </section>}
    {work&&context&&context.country===result.country&&<section className="brPanel brSignals">
      <h3>{zh?'日报中的美国就业':'US employment in the daily archive'}</h3>
      <p>{zh?`${context.period} 的月度用工记录另有原刊。简报中的指标核对采用当前批次。`:
        `The original edition covers monthly jobs in ${context.period}. The briefing checks indicators against the current batch.`}</p>
      <a className="secondary" href={dailyHref(context.edition,'entry',context.record)}>{zh?'查看原刊资料':'View archived record'} <ArrowRight size={14}/></a>
    </section>}
    <section className="brPanel brSignals">
      <h3>{tr("Conflicting signals")}</h3>
      <p>{tr("Only changes over matching periods and frequencies are compared. Different directions do not imply causation.")}</p>
      {divergent.length>0 && <details>
        <summary>{tr("Divergent pairs (")}{divergent.length})</summary>
        <ul>{divergent.map((s,i)=><li key={i}>{tr(s.note)}</li>)}</ul>
      </details>}
      {remaining.length>0 && <details>
        <summary>{tr("Aligned or unavailable comparisons (")}{remaining.length})</summary>
        <ul>{remaining.map((s,i)=><li key={i}>{tr(s.note)}</li>)}</ul>
      </details>}
    </section>
  </div>
}

function Request({filter,snapshot,select,fallback}:Props & {fallback:React.ReactNode}) {
  const {tr}=useLanguage()
  const {data,loading,error}=useQuery<Result>('/api/briefing?country='+encodeURIComponent(filter.country),snapshot.batch_id)
  if(error) return <><p role="alert" className="notice">{tr(error)}</p>{fallback}</>
  if(loading || !data) return <><p role="status">{tr("Checking observations and citations…")}</p>{fallback}</>
  if(!data.available) return <p role="status" className="notice">{tr("No eligible real observations for this economy.")}</p>
  const audit=readAudit(data)
  if(!audit || data.country!==filter.country || data.batch!==snapshot.batch_id){
    return <p role="alert" className="notice">{tr("This briefing could not be verified against the current selection.")}</p>
  }
  return <Findings result={data} audit={audit} select={select}
    country={tr(snapshot.economies.find(e=>e.iso===filter.country)?.name??filter.country)}/>
}

// Mount the POST hook only on an explicit click. Remounting the parent on a
// new batch, country or stale state clears both the intent and the old report.
function Preview(props:Props) {
  const {tr,zh}=useLanguage()
  const {snapshot,filter}=props
  const economy=snapshot.economies.find(e=>e.iso===filter.country)
  const story=briefingStory(snapshotReadings(economy?.cards??[]),['gdp_real_growth','cpi_inflation'],zh)
  const local=story?<BriefingArticle story={story} iso={filter.country} country={tr(economy?.name??filter.country)}
    update={monthlyUpdate(story.year,{cards:economy?.cards??[],retrieved:snapshot.retrieved})}
    inspect={r=>props.select({metric:r.key},'provenance')}/>:
    <p className="notice">{zh?'可比的年度数据不足，请核对单项指标及来源。':'Too few comparable annual observations. Check the individual indicators and sources.'}</p>
  const [attempt,setAttempt]=useState(0)
  const [expired,setExpired]=useState(false)
  const expiry=readExpiry(snapshot)
  const frozen=snapshot.frozen===true
  const disabled=!snapshot.batch_id || snapshot.cached || Date.now()<Date.parse(snapshot.retrieved) ||
    (!frozen&&(expired || !(Date.now()<expiry)))
  useEffect(()=>{
    if(disabled||frozen) return
    const timer=setTimeout(()=>setExpired(true),Math.max(0,expiry-Date.now()))
    return ()=>clearTimeout(timer)
  },[disabled,expiry,frozen])
  return <section className="brPage">
    <div className="brIntro">
      <div className="brCountry">
        <Flag iso={filter.country}/>
        <select className="briefEconomy" aria-label={tr("Select economy")} value={filter.country}
          onChange={e=>props.select({country:e.target.value},'briefing')}>
          {snapshot.economies.map(e=><EconomyOption key={e.iso} iso={e.iso} name={tr(e.name)}/>)}
        </select>
        <span className="brTag">{zh?'数据简报':'Data briefing'}{snapshot.cached?(zh?' · 缓存':' · Cached'):''}</span>
      </div>
      <div className="brActions">
        {!published(snapshot)&&<small>{frozen?(zh?'冻结快照 · 无在线调用':'Frozen snapshot · Offline')+' · '+snapshot.retrieved.slice(0,10):zh?'本地数据免费核对，调用 AI 需确认':'Free check · AI requires separate confirmation'}</small>}
        <button disabled={disabled} className="brAction" onClick={()=>setAttempt(n=>n+1)}>
          <FileCheck2 size={16}/>{zh?attempt?'重新核对':'核对数据与来源':attempt?'Recheck sources':'Check data and sources'}
        </button>
      </div>
    </div>
    {disabled && <p role="status" className="notice">{tr("Snapshot unavailable or stale. Refresh the data to preview a new briefing.")}</p>}
    <BriefTopics snapshot={snapshot} filter={filter}>
      {!disabled && attempt>0?<Request key={attempt} {...props} fallback={local}/>:local}
    </BriefTopics>
    <small>{tr(snapshot.revision?'Pinned revision':'Unpinned revision')} {tr("· Release dates may reflect ingestion. This preview cannot reconstruct what was publicly known in the past.")}</small>
  </section>
}

export function Briefing(props:Props){
  const {snapshot,filter}=props
  return <Preview key={[filter.country,snapshot.batch_id,snapshot.cached,snapshot.retrieved].join('/')} {...props}/>
}
