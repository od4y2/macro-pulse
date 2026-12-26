import { useEffect, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import {
    commitWeekly, evidenceDiff, factorRun, latestApproved, proposedWeekly, readWeekly, reasons, sameScope,
    tasks, weekEffort, weeklyHref, weeklyKey, weeklyMinutes, type FactorRun, type Measure, type Minutes, type Reason, type WeeklyDraft, type WeeklyRead,
} from './weekly.ts'

const updateEvent='macropulse-weekly'
const measures:Record<Measure,[string,string]>={
  delta:['失业率年变化','Annual unemployment rate change'],
  growth:['实际 GDP 年增长','Annual real GDP growth'],
  inflation:['CPI 通胀','CPI inflation'],
  lag_growth:['上年实际 GDP 年增长','Previous-year real GDP growth'],
}
const labels:Record<Reason,[string,string]>={
  source_revision:['来源修订','Source revision'],
  coverage_change:['有效观测范围变化','Change in observation coverage'],
  rechecked_values:['重新核对原值','Source values rechecked'],
}
const timeLabels:Record<keyof Minutes,[string,string]>={
  verification:['查证','Verification'],writing:['写作','Writing'],correction:['纠错','Correction'],maintenance:['维护','Maintenance'],
}
const fields=['delta','growth','inflation'] as const
function load():WeeklyRead{
  try{return readWeekly(localStorage.getItem(weeklyKey))}catch{return {status:'unavailable',ledger:[]}}
}
function useWeekly(){
  const [ledger,setLedger]=useState(load)
  useEffect(()=>{
    const sync=()=>setLedger(load())
    const storage=(event:StorageEvent)=>{if(event.key===weeklyKey || event.key===null)sync()}
    window.addEventListener(updateEvent,sync)
    window.addEventListener('storage',storage)
    return ()=>{window.removeEventListener(updateEvent,sync);window.removeEventListener('storage',storage)}
  },[])
  return ledger
}
const storageErrors={
  corrupt:['本机周稿账本损坏，原始记录已保留。修复账本后才能保存或核准。','The local weekly ledger is damaged. Its original data was preserved. Repair it before saving or approving.'],
  unavailable:['无法读取或保存本机周稿账本。','The local weekly ledger could not be accessed or saved.'],
  lock_unavailable:['当前浏览器无法安全锁定本机账本，只能查看周稿。','This browser could not lock the local ledger safely. Weekly drafts are read-only.'],
  stale:['草稿或核准记录已更新，或填写时间无效。请核对后重新打开。','The draft or approval changed, or the entered time is invalid. Check and reopen the draft.'],
}
function valueText(value:number,zh:boolean){
  return new Intl.NumberFormat(zh?'zh-CN':'en',{maximumSignificantDigits:12}).format(value)
}
function unit(field:Measure,zh:boolean){
  return field==='delta'?(zh?' 个百分点':' pp'):'%'
}

function WeeklyFigure({run}:{run:FactorRun}){
  const {zh}=useLanguage()
  const latest=run.rows.at(-1)!
  const prior=run.rows.find(row=>row.year===latest.year-1)
  const extent=Math.max(.1,...fields.flatMap(field=>[Math.abs(latest[field]),Math.abs(prior?.[field]??0)]))
  const width=(value:number)=>Math.abs(value)/extent*50
  return <figure className="weeklyFigure">
    <figcaption>{run.country} · {prior?`${prior.year}–${latest.year}`:latest.year}
      {' · '}{zh?'最近可比年值':'Latest comparable annual observations'}</figcaption>
    {fields.map(field=><div className="weeklyFigureRow" key={field}>
      <strong>{measures[field][zh?0:1]}</strong>
      <div className="weeklyBars" aria-hidden="true">
        {(prior?[prior,latest]:[latest]).map(row=><div key={row.year}
          className="weeklyBarTrack" data-latest={row===latest}>
          <span className="weeklyBar" data-negative={row[field]<0}
            style={{width:width(row[field])+'%',left:(row[field]<0?50-width(row[field]):50)+'%'}}/>
        </div>)}
      </div>
      <div className="weeklyFigureValues">
        {prior&&<span>{prior.year} {valueText(prior[field],zh)}{unit(field,zh)}</span>}
        <span>{latest.year} {valueText(latest[field],zh)}{unit(field,zh)}</span>
      </div>
    </div>)}
  </figure>
}

function WeeklyReading({run}:{run:FactorRun}){
  const {zh}=useLanguage()
  const latest=run.rows.at(-1)!
  const prior=run.rows.find(row=>row.year===latest.year-1)
  const direction=(difference:number,up:string,down:string,flat:string)=>difference>0?up:difference<0?down:flat
  const job=zh
    ?direction(latest.delta,'失业率上升','失业率下降','失业率持平')
    :direction(latest.delta,'the unemployment rate rose','the unemployment rate fell','the unemployment rate held steady')
  if(!prior)return <p>{zh?`${latest.year} 年${job}。`:`In ${latest.year}, ${job}.`}</p>
  const gdp=zh
    ?direction(latest.growth-prior.growth,'实际 GDP 增速加快','实际 GDP 增速放缓','实际 GDP 增速持平')
    :direction(latest.growth-prior.growth,'real GDP growth picked up','real GDP growth slowed','real GDP growth was unchanged')
  const cpi=zh
    ?direction(latest.inflation-prior.inflation,'CPI 通胀上升','CPI 通胀回落','CPI 通胀持平')
    :direction(latest.inflation-prior.inflation,'CPI inflation rose','CPI inflation fell','CPI inflation was unchanged')
  return <p className="weeklyReading">{zh?`${latest.year} 年${job}。${gdp}，${cpi}。`:`In ${latest.year}, ${job}. Compared with ${prior.year}, ${gdp} and ${cpi}.`}</p>
}

function revealDraft(key:string){
  const detail=document.getElementById(key)
  if(detail instanceof HTMLDetailsElement)detail.open=true
}

function WeeklyEvidence({draft}:{draft:WeeklyDraft}){
  const {zh}=useLanguage()
  const diff=evidenceDiff(draft.run,draft.basis)
  const changes=new Set([...diff.added,...diff.removed,...diff.changed.map(edit=>edit.year)])
  return <>
    {draft.basis&&<strong>{zh?'对照上版，变动年份':'Years changed since the comparison run'} · {changes.size}
      {zh?'　数值修订':' · Revised values'} · {diff.changed.length}</strong>}
    <ul className="weeklyChanges">
      {diff.added.length>0&&<li>{zh?'新增有效年份':'Added years'} {diff.added.join(', ')}</li>}
      {diff.removed.length>0&&<li>{zh?'移除年份':'Removed years'} {diff.removed.join(', ')}</li>}
      {diff.changed.map(edit=><li key={edit.year+edit.measure}>
        {edit.year} {measures[edit.measure][zh?0:1]} · {valueText(edit.before,zh)}{unit(edit.measure,zh)}
        {' → '}{valueText(edit.after,zh)}{unit(edit.measure,zh)}
      </li>)}
    </ul>
    <div className="weeklyReferences deskMeta">
      {draft.basis&&<p>{zh?'对照批次':'Comparison batch'} · {draft.basis.batch_id} · {zh?'计算':'Run'} {draft.basis.id}</p>}
      <p>{zh?'本批次':'Current batch'} · {draft.run.batch_id} · {zh?'计算':'Run'} {draft.run.id}</p>
    </div>
  </>
}

function WeeklyEditor({draft,ledger}:{draft:WeeklyDraft,ledger:WeeklyDraft[]}){
  const {zh}=useLanguage()
  const [minutes,setMinutes]=useState(draft.minutes)
  const [reason,setReason]=useState<Reason|null>(draft.reason)
  const [checked,setChecked]=useState(false)
  const [feedback,setFeedback]=useState('')
  const totals=weekEffort(ledger,draft,minutes)
  const [pending,setPending]=useState(false)
  const [expected,setExpected]=useState(draft)
  async function save(approve:boolean){
    setPending(true)
    const result=await commitWeekly(()=>localStorage,navigator.locks,expected,minutes,reason,approve?new Date().toISOString():null)
    setPending(false)
    if(result.status==='saved'){
      setExpected(result.draft)
      setFeedback(approve?(zh?'核准稿已保存在本机。':'Approved draft saved on this device.'):(zh?'草稿已保存在本机。':'Draft saved on this device.'))
    }else{
      setFeedback(storageErrors[result.status][zh?0:1])
    }
    window.dispatchEvent(new Event(updateEvent))
  }
  return <div className="weeklyEditor">
    {draft.basis&&<label className="weeklyReason">{zh?'更正原因':'Reason for correction'}
      <select value={reason??''} onChange={event=>setReason(reasons.find(item=>item===event.target.value)??null)}>
        <option value="">{zh?'请选择':'Choose a reason'}</option>
        {reasons.map(item=><option key={item} value={item}>{labels[item][zh?0:1]}</option>)}
      </select>
    </label>}
    <div className="weeklyTimes">
      {tasks.map(task=><label key={task}>{timeLabels[task][zh?0:1]} {zh?'（分钟）':'(minutes)'}
        <input type="number" min="0" max="10080" step="1" value={Number.isNaN(minutes[task])?'':minutes[task]}
          onChange={event=>setMinutes({...minutes,[task]:event.target.valueAsNumber})}/>
      </label>)}
    </div>
    <p>{zh?`内容 ${totals.study} 分钟 · 维护 ${totals.maintenance} 分钟`:`Editorial work ${totals.study} min · Maintenance ${totals.maintenance} min`}</p>
    {totals.overLimit&&<p className="weeklyTimeWarning" role="status">{zh?'本周查证、写作与纠错已超过两小时。':'Verification, writing, and corrections exceeded two hours this week.'}</p>}
    <label className="weeklyCheck"><input type="checkbox" checked={checked} onChange={event=>setChecked(event.target.checked)}/>
      {zh?'我已人工核对图表、来源版本和更正内容':'I checked the chart, source versions, and any corrections'}
    </label>
    <div className="weeklyActions">
      <button type="button" disabled={pending} onClick={()=>void save(false)}>{zh?'保存本机草稿':'Save local draft'}</button>
      <button type="button" disabled={pending || !checked || (draft.basis!==null && !reason)} onClick={()=>void save(true)}>
        {zh?'核准本机稿':'Approve local draft'}
      </button>
    </div>
    {!!feedback&&<p role="status">{feedback}</p>}
  </div>
}

export function WeeklyReview({run,previous=null}:{run:unknown,previous?:unknown}){
  const {zh}=useLanguage()
  const {ledger,status}=useWeekly()
  const current=factorRun(run)
  if(!current)return null
  if(status==='corrupt' || status==='unavailable')return <p className="weeklyUnchanged" role="alert">{storageErrors[status][zh?0:1]}</p>
  const latest=latestApproved(ledger,current)
  const draft=proposedWeekly(current,factorRun(previous),ledger,new Date().toISOString())
  const history=ledger.filter(item=>item.approvedAt && sameScope(item.run,current))
  if(!draft && !history.length)return <p className="weeklyUnchanged">{zh?'证据未变化，当前没有新周稿。':'The evidence is unchanged. There is no new weekly draft.'}</p>
  return <section className="weeklyReview" aria-label={zh?'每周一图短读':'Weekly chart brief'}>
    <h3>{zh?'每周一图短读':'Weekly chart brief'}</h3>
    {draft&&<div className="weeklyDraft">
      <h4>{draft.basis?(zh?'证据差异草稿':'Evidence changes draft'):(zh?'首次周稿':'First weekly draft')}</h4>
      <WeeklyFigure run={draft.run}/>
      <WeeklyReading run={draft.run}/>
      {draft.priorKey&&<a href={'#'+draft.priorKey} onClick={()=>revealDraft(draft.priorKey!)}>{zh?'查看原核准稿':'Read the previous approved draft'}</a>}
      <WeeklyEvidence draft={draft}/>
      <WeeklyEditor key={JSON.stringify([draft.key,draft.run.id,draft.priorKey])} draft={draft} ledger={ledger}/>
    </div>}
    {history.length>0&&<div className="weeklyHistory">
      <h4>{zh?'本机核准稿与更正':'Local approved drafts and corrections'}</h4>
      {!draft&&<p role="status">{zh?'证据未变化。':'The evidence is unchanged.'}</p>}
      {history.toReversed().map(item=>{
        const newer=history.filter(other=>other.priorKey===item.key)
        const times=weeklyMinutes(item.minutes)
        return <details className="weeklyArchive" key={item.key} id={item.key} open={item.key===latest?.key&&!draft}>
          <summary>{item.approvedAt?.slice(0,10)} · {item.reason?labels[item.reason][zh?0:1]:(zh?'首次核准':'First approval')}</summary>
          {item.priorKey&&<a href={'#'+item.priorKey} onClick={()=>revealDraft(item.priorKey!)}>{zh?'原稿':'Original draft'}</a>}
          {newer.map(next=><a href={'#'+next.key} key={next.key} onClick={()=>revealDraft(next.key)}>{zh?'查看更正':'Read correction'}</a>)}
          <WeeklyFigure run={item.run}/>
          <WeeklyReading run={item.run}/>
          <WeeklyEvidence draft={item}/>
          <p>{zh?`内容 ${times.study} 分钟 · 维护 ${times.maintenance} 分钟`:`Editorial work ${times.study} min · Maintenance ${times.maintenance} min`}</p>
        </details>
      })}
    </div>}
  </section>
}

export function WeeklyLink(){
  const {zh}=useLanguage()
  const latest=latestApproved(useWeekly().ledger)
  if(!latest)return null
  return <a className="weeklyLink" href={weeklyHref(latest.run)}>{zh?'打开每周一图短读':'Open the weekly chart brief'}</a>
}
