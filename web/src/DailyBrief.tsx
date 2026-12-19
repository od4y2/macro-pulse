import { useLanguage } from './Language.tsx'
import { useEffect, useState } from 'react'
import { ArrowRight, ArrowUpRight, Download, FileCheck2, ShieldCheck } from 'lucide-react'
import { useQuery } from './api.ts'
import { metrics, type Filter, type Metric, type Snapshot } from './model.ts'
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
type Result = {available:false} | {
  available:true, country:string, batch:string, evidence:string
  themes:{theme:string,label:string,entries:Entry[],empty_reason:string|null}[], signals:Signal[]
}
type Audit = {
  country:string, cutoff:string, sample_id:string, report_id:string, source:string, status:string
  claims:{indicator:Metric,period:string,claim:string,observation_ids:string[],
    formula:string,difference?:string,delta_display?:string}[]
  observations:{observation_id:string, country_iso3:string, indicator_id:Metric, value:number, unit:string,
    period:string, vintage:string, evidence_label:string, quality_grade:string, source_system:string, source_code:string}[]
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
  const {tr}=useLanguage()
  const key=entry.indicator_id
  const statements=audit.claims.filter(c=>c.indicator===key)
  const ids=new Set(statements.flatMap(c=>c.observation_ids))
  const rows=audit.observations.filter(o=>ids.has(o.observation_id))
  return <details className="brFinding">
    <summary>
      <span><strong>{tr(entry.title)}</strong><small>{entry.period} · {tr(entry.source_label)}</small></span>
      <span className="brValue">{entry.value_display} {tr(entry.unit_display)}
        <small>{tr(entry.calculation?.delta_display ?? entry.change_reason)}</small>
      </span>
    </summary>
    <div className="brProof">
      {statements.map(c=><div key={c.observation_ids.join('/')}>
        <p>{tr(c.claim)}</p>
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

function Findings({result,audit,select}:{result:Verified,audit:Audit,select:Props['select']}) {
  const {tr}=useLanguage()
  const covered=result.themes.filter(t=>t.entries.length)
  const missing=result.themes.filter(t=>!t.entries.length)
  const reviewed=covered.flatMap(t=>t.entries)
  const divergent=result.signals.filter(s=>s.status==='divergent')
  const remaining=result.signals.filter(s=>s.status!=='divergent')
  return <div className="brResults">
    <div className="brPanel brReport">
      <div>
        <p className="brTag" role="status"><ShieldCheck size={16}/> {tr("Verified local template")}</p>
        <h2>{audit.country} · {reviewed.length} {tr(reviewed.length===1?'indicator':'indicators')} {tr("covered")}</h2>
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

function Request({filter,snapshot,select}:Props) {
  const {tr}=useLanguage()
  const {data,loading,error}=useQuery<Result>('/api/briefing?country='+encodeURIComponent(filter.country),snapshot.batch_id)
  if(error) return <p role="alert" className="notice">{tr(error)}</p>
  if(loading || !data) return <p role="status">{tr("Checking observations and citations…")}</p>
  if(!data.available) return <p role="status" className="notice">{tr("No eligible real observations for this economy.")}</p>
  const audit=readAudit(data)
  if(!audit || data.country!==filter.country || data.batch!==snapshot.batch_id){
    return <p role="alert" className="notice">{tr("This briefing could not be verified against the current selection.")}</p>
  }
  return <Findings result={data} audit={audit} select={select}/>
}

// Mount the POST hook only on an explicit click. Remounting the parent on a
// new batch, country or stale state clears both the intent and the old report.
function Preview(props:Props) {
  const {tr}=useLanguage()
  const {snapshot,filter}=props
  const [attempt,setAttempt]=useState(0)
  const [expired,setExpired]=useState(false)
  const expiry=Date.parse(snapshot.retrieved)+900_000
  const disabled=!snapshot.batch_id || snapshot.cached || expired || !(Date.now()<expiry)
  useEffect(()=>{
    if(disabled) return
    const timer=setTimeout(()=>setExpired(true),Math.max(0,expiry-Date.now()))
    return ()=>clearTimeout(timer)
  },[disabled,expiry])
  return <section className="brPage">
    <div className="brIntro">
      <div className="brTag"><FileCheck2 size={16}/> {tr("AI briefing · Free preview")}</div>
      <h2>{tr(snapshot.economies.find(e=>e.iso===filter.country)?.name ?? filter.country)} {tr("in focus")}</h2>
      <p>{tr("Check all available indicators for this economy against the latest local snapshot. The template uses verified observations only. Paid AI generation is off.")}</p>
      <button disabled={disabled} className="brAction" onClick={()=>setAttempt(n=>n+1)}>
        {tr(attempt?'Recheck template':'Preview verified template')} <ArrowRight size={16}/>
      </button>
      <small>{tr(snapshot.revision?'Pinned revision':'Unpinned revision')} {tr("· Release dates may reflect ingestion. This preview cannot reconstruct what was publicly known in the past.")}</small>
    </div>
    {disabled ? <p role="status" className="notice">{tr("Snapshot unavailable or stale. Refresh the data to preview a new briefing.")}</p>
      : attempt>0 && <Request key={attempt} {...props}/>}
  </section>
}

export function Briefing(props:Props){
  const {snapshot,filter}=props
  return <Preview key={[filter.country,snapshot.batch_id,snapshot.cached,snapshot.retrieved].join('/')} {...props}/>
}
