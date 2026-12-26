import { bilingual } from '../shared/bilingual.ts'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { recordExport } from '../research/exportReceipt.ts'
import { NotebookPen } from 'lucide-react'
import { LanguageSwitch, useLanguage } from '../shared/Language.tsx'
import { JournalLink } from './JournalLink.tsx'
import { Dialog } from '../app/Panels.tsx'
import { label, type Advice, type Exposure, type Labor, type Note, type Packet, type Slot, type Words } from './judgment.ts'
import { fromLabor } from './judgmentEvidence.ts'
import { ruleAdvice } from './judgmentAdvisor.ts'
import { exportJournal, recordExposure, saveVersion, snapshot, useJournal, type Version } from './journal.ts'
import type { Snapshot } from '../shared/model.ts'
import { markRead, readTime } from '../home/storyRoute.ts'

export const laborExercise='?page=research&guide=1&topic=labor&country=CHN&draftYear=2023'
export function Backup(){
  const {zh}=useLanguage()
  const [include,select]=useState(false)
  const [reasons,allow]=useState(false)
  function download(){
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([exportJournal(include,reasons)],{type:'application/json'}))
    a.download='macropulse-judgments-'+new Date().toISOString().slice(0,10)+'.json'
    a.click()
    recordExport(reasons?'journalReasons':'journal')
    setTimeout(()=>URL.revokeObjectURL(a.href),2000)
  }
  return <section className="jBackup">
    <small>{zh?'此工具仅备份旧版判断。4.1 记录仅在此浏览器和站点地址下可见。':
      'Legacy judgments only. 4.1 records stay in this browser profile at this address.'}</small>
    <label className="jCheck"><input type="checkbox" checked={include} onChange={e=>{select(e.target.checked);allow(false)}}/>
      {zh?'包含所有旧版判断（含已移除、草稿、标题、原话、主题、条件、分析和历史）':'Include all legacy judgments, removed items, drafts, titles, words, topics, conditions, analysis and history'}</label>
    <label className="jCheck"><input type="checkbox" disabled={!include} checked={reasons} onChange={e=>allow(e.target.checked)}/>
      {zh?'也包含私密依据和复盘心得':'Also include private reasons and lessons'}</label>
    <button type="button" disabled={!include} onClick={download}>{zh?'导出判断 JSON':'Export judgments JSON'}</button>
  </section>
}
export function LocalNotice(){
  const {zh}=useLanguage()
  const {temporary,conflict}=useJournal()
  return temporary||conflict?<><p className="jWarning" role="status">{conflict?
    (zh?'记录有冲突。保留现有副本，请先分别导出。':'Conflicting records. Export each copy before continuing.'):
    (zh?'无法持久写入。请在离开页面前导出判断。':'Temporary storage only. Export before leaving this page.')}</p>{temporary&&<Backup/>}</>:null
}
export const exposures:Record<Exposure,Words>={
  first:['本机先写','Written first here'], interpreted:['已看解读','Interpretation seen'],
  assisted:['先看辅助分析','Analysis seen first'],unknown:['曝光不明','Prior exposure unknown'],
}

// Only store the earliest local display time, never an answer or user text.
// A different batch or language does not make the same exercise new again.
function displayTime(p:Packet,mark=false):string|null|undefined{
  if(p.kind==='labor'){
    const {country,period}=p.metadata
    const year=Number(period?.slice(-4))
    if(period!==`${year-1}–${year}`)return undefined
    if(mark)return markRead(country,year)
    const first=readTime(country,year)
    if(first!==null)return first
    // A restored journal may contain prior exposure even on a new origin.
    const saved=snapshot()
    if(saved.temporary)return undefined
    for(const entry of saved.entries){
      for(const v of entry.versions){
        if(v.packet.kind!=='labor'||v.packet.metadata.country!==country||v.packet.metadata.period!==period)continue
        const exposed=v.note.firstSeen??v.note.advice?.shownAt??entry.exposures.find(x=>x.versionId===v.id)?.advice.shownAt
        if(exposed)return exposed
        if(v.note.status==='confirmed')return undefined
      }
    }
    return null
  }
  const key='macropulse.seen.v1.'+p.packet_id
  try{
    const first=localStorage.getItem(key)
    if(first!==null)return Number.isFinite(Date.parse(first))?first:undefined
    if(!mark)return null
    const now=new Date().toISOString()
    localStorage.setItem(key,now)
    return now
  }catch{return undefined}
}

export function EvidenceDetails({packet:p}:{packet:Packet}){
  const {zh}=useLanguage()
  return <details className="jDetails"><summary>{zh?'原始依据与版本':'Evidence and versions'}</summary>
    <dl>{Object.entries(p.facts).map(([key,w])=><div key={key}><dt>{key}</dt><dd>{label(w,zh)}</dd></div>)}</dl>
    <div className="jMeta">{p.packet_id} · {p.as_of}
      {Object.entries(p.metadata).map(([k,v])=><div key={k}>{k} · {v||(zh?'未核实':'Unverified')}</div>)}
    </div>
  </details>
}

export function AdviceCard({packet:p,advice:a}:{packet:Packet,advice:Advice}){
  const {zh}=useLanguage()
  if(p.packet_id!==a.packetId)return null
  function choice(slot:Slot){
    const id=a.selection[slot]
    return id?p.options[slot][id]:null
  }
  const line=(s:Slot)=>{const c=choice(s);return c&&label(c.text,zh)}
  const citations=(s:Slot)=>choice(s)?.refs.map(key=><div key={key} className="jCite"><b>{key}</b> {label(p.facts[key],zh)}</div>)
  const source=a.source==='rule'?(zh?'本地规则':'Local rules'):a.source==='simulated'?(zh?'模拟演练':'Simulation'):'AI'
  return <section className="jAdvice">
    <div className="jRow"><span className="jTag">{source}</span><small>{label(p.use,zh)}</small></div>
    <p>{zh?'待检验的说法':'Claim under review'} · “{label(p.target,zh)}”</p>
    <h3>{line('judgment')}</h3>
    {citations('judgment')}
    {p.kind==='labor'&&p.facts.K2&&!choice('judgment')?.refs.includes('K2')&&<div className="jCite"><b>K2</b> {label(p.facts.K2,zh)}</div>}
    <p>{line('limit')}</p>
    <details><summary>{zh?'什么能反驳它？':'What could contradict it?'}</summary>
      <p>{line('basis')}</p>{citations('basis')}
      <strong>{line('challenge')||(zh?'本次可用材料中没有已核实的反例，仍需检查缺口。':'No verified counterexample in these materials. Check the remaining gaps.')}</strong>
      {citations('challenge')}{citations('limit')}
    </details>
    <details><summary>{zh?'还有哪些可能？怎样区分？':'Other explanations and how to test them'}</summary>
      {Object.entries(p.options.alternative).sort(([x],[y])=>Number(y===a.selection.alternative)-Number(x===a.selection.alternative)).map(([id,c])=>
        <div key={id}><p>{zh?'待核假设':'Hypothesis'} · {label(c.text,zh)}</p>
          {p.options.check['N'+id.slice(1)]&&<strong>{label(p.options.check['N'+id.slice(1)].text,zh)}</strong>}
        </div>)}
      {!line('alternative')&&<p>{line('check')}</p>}
      {Object.keys(p.options.alternative).length>1&&<p>{zh?'这些解释可以同时成立。':'These explanations may coexist.'}</p>}
      {citations('check')}
      <small>{a.policy} · {a.shownAt}</small>
    </details>
  </section>
}
function RawLabor({data:d}:{data:Labor}){
  const {zh}=useLanguage()
  return <section className="jRaw">
    <h3>{d.country} · {d.year-1}–{d.year}</h3>
    <p>{zh?'两组失业率各有什么变化？哪些还不能确定？':'How did each unemployment rate change? What remains uncertain?'}</p>
    <table><thead><tr><th>{zh?'劳动力范围':'Labor force'}</th><th>{d.year-1}</th><th>{d.year}</th></tr></thead>
      <tbody>{['unemployment_rate','youth_unemployment_rate'].map((metric,i)=><tr key={metric}>
        <th scope="row">{i?(zh?'青年 15–24 岁':'Youth 15–24'):(zh?'总体':'Total')}</th>
        {[d.year-1,d.year].map(y=><td key={y}>{d.inputs.find(x=>x.indicator_id===metric && x.period.startsWith(String(y)))!.value}%</td>)}
      </tr>)}</tbody>
    </table>
    <small>{zh?'世界银行 · ILO 模型估计，年度百分比。归档版本':'World Bank · ILO modeled estimates, annual percentages. Vintage'} {d.inputs[0].vintage}</small>
  </section>
}

type Mode='first'|'analysis'|'result'
// null means no recorded exposure. An unavailable timestamp is different
// from a first reading and must never upgrade a response to written-first.
function priorExposure(time:string|null|undefined,prior:Exposure='first'):Exposure{
  if(time===null)return prior
  return time?'interpreted':'unknown'
}

function OriginalResponse({note,temporary}:{note:Note,temporary:boolean}){
  const {zh}=useLanguage()
  const t=bilingual(zh)
  const heading=temporary?t('仅本页暂存','This page only'):note.exposure==='first'?
    t('已保存的初判','Saved first response'):t('已保存的回顾','Saved review')
  return <div className="jOriginal"><small>{heading} · {label(exposures[note.exposure],zh)}</small>
    <blockquote>{note.text}</blockquote>{note.reason}</div>
}

function Composer({packet:p,data,mode}:{packet:Packet,data?:Labor,mode:Mode}){
  const {zh}=useLanguage()
  const t=bilingual(zh)
  const first=mode==='first'
  const [seen,setSeen]=useState(()=>displayTime(p))
  const [revealed,reveal]=useState(!first)
  const [advice,setAdvice]=useState(()=>first?null:ruleAdvice(p))
  const [text,write]=useState('')
  const [reason,explain]=useState('')
  const [condition,check]=useState('')
  const [topic,tag]=useState('')
  const [deadline,schedule]=useState('')
  const [stance,choose]=useState<Note['stance']>('custom')
  const [bind,agree]=useState(false)
  const [original,saveOriginal]=useState<{id:string,version:Version}>()
  const [busy,lock]=useState(false)
  const [error,report]=useState(false)
  const [done,finish]=useState(false)
  const {temporary}=useJournal()
  const panel=useRef<HTMLDivElement>(null)
  const rule=p.rule
  const attached=!!(bind && rule)
  const suggested=advice?.selection.check&&p.options.check[advice.selection.check]
  const hint=suggested?label(suggested.text,zh):''
  const prior=priorExposure(seen)
  const judgment=attached?label(p.target,zh):text
  const cannotSave=busy||(!attached&&!text.trim())
  useEffect(()=>{if(revealed)setSeen(displayTime(p,true))},[p.packet_id,revealed])
  function show(){
    const a=ruleAdvice(p)
    setAdvice(a)
    reveal(true)
    requestAnimationFrame(()=>{panel.current?.focus();panel.current?.scrollIntoView({block:'start'})})
    return a
  }
  async function save(draft=false){
    if(busy || done)return
    lock(true)
    report(false)
    const time=displayTime(p)
    const note:Note={
      text:judgment,reason,topic,deadline,
      condition:attached?label(rule.support,zh)+' '+label(rule.weaken,zh):condition,
      stance:attached?'agree':stance,binding:attached&&!draft?'original':'manual',
      status:draft?'draft':'confirmed',
      exposure:revealed?(mode==='result'?'interpreted':'assisted'):priorExposure(time,prior),
      firstSeen:time??seen??null,...(advice?{advice}:{}),
    }
    try{
      const saved=await saveVersion({id:original?.id,parent:original?.version,note,packet:p})
      if(!saved){report(true);return}
      if(!revealed&&!draft){
        saveOriginal(saved)
        const a=show()
        if(a&&!await recordExposure(saved.id,saved.version.id,a))report(true)
      }else finish(true)
    }catch{report(true)}finally{lock(false)}
  }
  const submitTitle=original?t('另存新版','Save new version'):revealed?t('确认保存','Confirm and save'):
    prior==='first'?t('保存初判并看分析','Save first and reveal'):t('保存回顾并看分析','Save review and reveal')
  const choices:[Note['stance'],string][]=[
    ['agree',t('采纳','Adopt')],['custom',t('改写','Rewrite')],['doubt',t('质疑','Question')],['unsure',t('继续观察','Keep watching')],
  ]
  return <div className="jUi jCompose">
    <div className="jRow"><LanguageSwitch/>{!done&&<JournalLink/>}</div>
    <div ref={panel} tabIndex={-1} className="jFocus">
      {original&&<OriginalResponse note={original.version.note} temporary={temporary}/>}
      {!revealed&&data?<><RawLabor data={data}/>
        <p>{label(exposures[prior],zh)} · {label(p.use,zh)}</p></>:
        <>{mode==='result'&&<small>{t('已看解读 · 本次仅作回顾','Interpretation seen · Retrospective note')}</small>}
          {advice?<AdviceCard packet={p} advice={advice}/>:<><h3>{label(p.question,zh)}</h3>
            <p>{label(p.blocked??p.use,zh)}</p>{Object.entries(p.facts).map(([k,w])=><p key={k}>{label(w,zh)}</p>)}</>}
          <EvidenceDetails packet={p}/></>}
    </div>
    {error&&<p role="alert" className="jWarning">{t('未能写入全部内容，已保留输入。请核对本机记录与其他标签页。','Could not save everything. Your input is here. Check local entries and other tabs.')}</p>}
    {done?<><LocalNotice/>{!temporary&&<div className="jOriginal" role="status">{t('已保存到我的判断。','Saved in My judgments.')} <JournalLink/></div>}</>:
    <form onSubmit={e=>{e.preventDefault();void save()}}>
      {advice&&<div className="jRow">{choices.map(([value,name])=><button type="button" key={value} aria-pressed={!attached&&stance===value}
        onClick={()=>{agree(false);choose(value)
          if(value==='agree'&&!text.trim())write(label(p.options.judgment[advice.selection.judgment!].text,zh))
        }}>{name}</button>)}</div>}
      {rule&&p.state==='waiting'&&<div className="jOriginal">
        <label className="jCheck"><input type="checkbox" checked={bind} onChange={e=>agree(e.target.checked)}/>
          {t('我同意原命题，按原判据跟踪','I endorse this exact claim and its test')}</label>
        <p>{label(p.target,zh)}</p><small>{label(rule.support,zh)} {label(rule.weaken,zh)}</small>
      </div>}
      <label>{original?t('看过分析后，我现在的判断','My view after reading'):t('我的一句话','My judgment')}
        <textarea name="judgment" maxLength={1000} required readOnly={attached} value={judgment}
          onChange={e=>write(e.target.value)} placeholder={stance==='unsure'?t('还缺什么，为什么先观察？','What is still missing?'):t('用自己的话写，也可以保留疑问。','Write in your own words. Questions are welcome.')}/></label>
      {!attached&&<label>{t('看到什么，我会改变看法？','What would change my mind?')}
        <textarea name="condition" maxLength={1200} value={condition} onChange={e=>check(e.target.value)} placeholder={t('哪项数据、什么期间、怎样变化？','Which measure, period and change?')}/></label>}
      {!attached&&hint&&!condition&&<div className="jNext"><p>{t('可以接着查','Possible next check')} · {hint}</p>
        <button type="button" onClick={()=>check(hint)}>{t('填入后再编辑','Use and edit')}</button></div>}
      <details className="jOptional">
        <summary>{t('补充依据、主题和回看日期（可选）','Add evidence, a topic and review date (optional)')}</summary>
        <label>{t('依据或疑点','Evidence or doubt')}<textarea name="reason" maxLength={1200} value={reason} onChange={e=>explain(e.target.value)}/></label>
        <div className="jRow"><label>{t('主题','Topic')}<input name="topic" value={topic} maxLength={60} onChange={e=>tag(e.target.value)}/></label>
          <label>{t('回看日期（可选）','Review date (optional)')}<input type="date" max="9999-12-31" value={deadline} onChange={e=>schedule(e.target.value)}/></label></div>
      </details>
      <small>{t('仅存此浏览器，模型关闭。','This browser only. Model off. ')}{attached?
        t('只核对原刊证据，不计个人对错。','Checks published evidence only. No personal score.'):
        t('手动回看。','Manual review.')}</small>
      <LocalNotice/>
      <div className="jRow">
        <button className="jPrimary" disabled={cannotSave}>{submitTitle}</button>
        {!original&&<button type="button" disabled={cannotSave} onClick={()=>void save(true)}>{t('只存草稿','Save draft only')}</button>}
        {!revealed&&<button type="button" disabled={busy} onClick={show}>{t('保留输入，先看分析','Keep my text and reveal')}</button>}
      </div>
    </form>}
  </div>
}

function Sheet({mode,close,packet,data}:{mode:Mode,close:()=>void,packet:Packet,data?:Labor}){
  const {zh}=useLanguage()
  const first=mode==='first' && displayTime(packet)===null
  const title=first?(zh?'我先判断':'Write first'):mode==='first'?(zh?'回顾判断':'Review a judgment'):(zh?'形成判断':'Build a judgment')
  return createPortal(<Dialog kind="judgment" title={title} close={close}>
    {packet.blocked&&mode!=='result'?<p role="alert" className="jWarning">{label(packet.blocked,zh)}</p>:
      <Composer mode={mode} packet={packet} data={data}/>}
  </Dialog>,document.body)
}
export function Exercise({data,snapshot,mode,close}:{data:Labor,snapshot:Snapshot,mode:'first'|'analysis',close:()=>void}){
  const packet=fromLabor(data,snapshot)
  return <Sheet key={packet.packet_id} mode={mode} close={close} packet={packet} data={data}/>
}
export function JudgmentButton({packet,disabled}:{packet:Packet,disabled?:boolean}){
  const {zh}=useLanguage()
  const [open,toggle]=useState(false)
  useEffect(()=>{displayTime(packet,true)},[packet.packet_id])
  return <>
    <button className="secondary" disabled={disabled} onClick={()=>toggle(true)}><NotebookPen size={16}/>{zh?'写下判断':'Write a judgment'}</button>
    {open&&!disabled&&<Sheet key={packet.packet_id} mode="result" close={()=>toggle(false)} packet={packet}/>}
  </>
}
