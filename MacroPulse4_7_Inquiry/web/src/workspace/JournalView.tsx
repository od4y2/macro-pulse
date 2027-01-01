import { bilingual } from '../shared/bilingual.ts'
import type { Snapshot } from '../shared/model.ts'
import { FindingEntry } from './SavedFindings.tsx'
import { useFindings } from './findingJournal.ts'
import { useLayoutEffect, useRef, useState } from 'react'
import { pendingHere } from './findingReview.ts'
import { BookOpen, CalendarDays, Search } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { AdviceCard, Backup, EvidenceDetails, exposures, laborExercise, LocalNotice } from './JudgmentCard.tsx'
import { backupBoundary } from './JournalLink.tsx'
import { LocalTransfer } from './LocalTransfer.tsx'
import { label, type Followup, type Note, type Words } from './judgment.ts'
import { CurveReplay } from './CurveReplay.tsx'
import { isCurve, reviewCurve, reviewVerdict, verdicts } from './curveReplay.ts'
import { reviewDaily } from './judgmentEvidence.ts'
import {
    archiveEntry, deleteEntry, maxJournalBytes, previewJournal, recordEvent, renameEntry, restoreJournal, saveVersion, useJournal,
    type Entry, type Preview, type Version
} from './journal.ts'
import { reviewRoute } from '../research/Review.tsx'
import type { Issue } from '../daily/dailyModel.ts'

const actions:Record<Version['action'],Words>={
  initial:['原判','Original'], maintain:['维持','Maintain'], revise:['修正','Revise'],
  withdraw:['撤回','Withdraw'], defer:['暂缓','Defer'],
}
const status:Record<Followup['status'],Words>={
  ready:['可复核','Ready for review'], waiting:['等待证据','Awaiting evidence'], revision:['修订待核','Revision to verify'],
  expired:['已过期','Expired'],missing:['证据缺失','Missing evidence'],manual:['手动核对','Manual check'],
}
const stances:Record<Note['stance'],Words>={
  agree:['采纳','Adopt'],doubt:['质疑','Question'],custom:['自主撰写','My own wording'],unsure:['继续观察','Keep watching'],
}
const aspects:Words[]=[['事实','Facts'],['解释','Interpretation'],['预期','Expectation'],['口径','Definition']]
function dateLabel(iso:string,zh:boolean){
  return new Date(iso).toLocaleString(zh?'zh-CN':'en-US',{dateStyle:'medium',timeStyle:'short'})
}
const current=(e:Entry)=>e.versions.at(-1)!
const lastEvent=(e:Entry,v:Version)=>e.events.findLast(x=>x.versionId===v.id)
function due(v:Version){
  const now=new Date()
  const today=new Date(now.getTime()-now.getTimezoneOffset()*60000).toISOString().slice(0,10)
  return v.action!=='withdraw' && v.note.deadline && v.note.deadline<=today
}
function priority(e:Entry){
  const v=current(e),event=lastEvent(e,v)
  return event&&event.status!=='waiting'?0:due(v)?1:v.note.binding==='original'?2:3
}
function Transfer(){
  const {zh}=useLanguage()
  const [preview,set]=useState<Preview>()
  const [outcome,report]=useState<'invalid'|'ok'|'failed'>()
  const job=useRef(0)
  async function inspect(file?:File){
    const id=++job.current
    report(undefined);set(undefined)
    if(!file)return
    try{
      if(file.size>maxJournalBytes)throw Error()
      const raw=await file.text()
      if(job.current===id)set(previewJournal(raw))
    }catch{if(job.current===id)report('invalid')}
  }
  return <details className="jPanel jTransfer">
    <summary>{zh?'备份与恢复':'Back up and restore'}</summary>
    <p>{zh?'旧版判断单独备份，文件为明文。旧工作台的收藏和研究仍使用原备份入口。':'Legacy judgments use a separate plain-text backup. Keep using Workspace for saved research and favorites.'}</p>
    <Backup/>
    <label>{zh?'选择判断备份，先检查再恢复':'Choose a judgments backup to preview'}
      <input type="file" accept=".json,application/json" onChange={e=>{void inspect(e.target.files?.[0]);e.target.value=''}}/></label>
    {preview&&<div className="jRow">
      <p>{zh?'新增':'New'} {preview.added} · {zh?'重复':'Duplicates'} {preview.repeated} · {zh?'冲突':'Conflicts'} {preview.conflicts} · {zh?'不识别':'Unknown'} {preview.unrecognized}</p>
      <button disabled={!preview.added} onClick={async()=>{set(undefined);report(await restoreJournal(preview)?'ok':'failed')}}>{zh?'确认仅恢复新增项':'Restore new entries only'}</button>
    </div>}
    {outcome&&<p role="status">{outcome==='ok'?(zh?'已恢复。':'Restored.'):outcome==='invalid'?
      (zh?'文件过大或格式不符，原记录未改动。':'Oversized or invalid file. Original entries unchanged.'):
      (zh?'存储不可用或记录已变化，未覆盖。请重新预检。':'Storage unavailable or records changed. Preview again. Nothing overwritten.')}</p>}
  </details>
}

type Receipt=Entry['events'][number]
function ReceiptView({event:x,version:v}:{event:Receipt,version:Version}){
  const {zh}=useLanguage()
  const historical=x.status==='ready' && (Date.parse(v.createdAt)>=Date.parse(x.when)||isCurve(v.packet))
  return <div className="jReceipt">
    <div className="jRow"><b>{label(status[x.status],zh)} · {label(verdicts[reviewVerdict(x)],zh)}</b><small>{zh?'核对时间':'Checked'} · {dateLabel(x.checkedAt,zh)}</small></div>
    {historical&&<p className="jWarning">{zh?'仅作历史回看，不计预测表现。':'Retrospective only. No forecast score.'}</p>}
    <p>{label(x.detail,zh)}</p>
    {x.evidence.map((line,i)=><div className="jCite" key={i}>{line}</div>)}
    <small>{zh?'资料截止':'Evidence cutoff'} · {x.when}</small>
    {x.route&&<a href={x.route}>{zh?'查看复核原期':'Read review edition'}</a>}
  </div>
}
function VersionView({entry:e,version:v,index}:{entry:Entry,version:Version,index:number}){
  const {zh}=useLanguage()
  const {note:n,packet:p}=v
  const advice=n.advice??e.exposures.find(x=>x.versionId===v.id)?.advice
  const receipts=e.events.filter(x=>x.versionId===v.id)
  return <section className="jVersion">
    <div className="jRow"><span className="jTag">v{index+1} · {label(actions[v.action],zh)}</span>
      <small><time dateTime={v.createdAt} title={v.createdAt}>{dateLabel(v.createdAt,zh)}</time> · {label(exposures[n.exposure],zh)} · {label(stances[n.stance],zh)}{n.status==='draft'&&(zh?' · 草稿':' · Draft')}</small></div>
    <blockquote>{n.text}</blockquote>
    {n.reason&&<p><b>{zh?'我的依据':'My reasons'} · </b>{n.reason}</p>}
    {n.condition&&<p><b>{zh?'改判条件':'Change my mind if'} · </b>{n.condition}</p>}
    {n.deadline&&<p>{zh?'回看日期':'Review date'} · {n.deadline}</p>}
    {v.lesson&&<p className="jOriginal"><b>{zh?'这次学到的':'Lesson'} · </b>{v.lesson}</p>}
    <small>{n.binding==='original'?(zh?'按原刊判据核对':'Original test'):(zh?'手动复盘':'Manual review')}
      {n.firstSeen&&' · '+(zh?'首次解读 ':'First seen ')+dateLabel(n.firstSeen,zh)}</small>
    {advice&&<details><summary>{zh?'当时的辅助分析':'Analysis at the time'}</summary><AdviceCard packet={p} advice={advice}/></details>}
    <EvidenceDetails packet={p}/>
    {receipts.map(x=><ReceiptView key={x.id} event={x} version={v}/>)}
  </section>
}

type EditState={version:Version,event?:Receipt}
function Reflection({id,base,close}:{id:string,base:EditState,close:()=>void}){
  const {zh}=useLanguage()
  const v=base.version,n=v.note
  const [action,pick]=useState<Exclude<Version['action'],'initial'>>(n.status==='draft'?'revise':'maintain')
  const [aspect,select]=useState(0)
  const [lesson,explain]=useState('')
  const [text,write]=useState(n.text)
  const [condition,change]=useState(n.condition)
  const [deadline,schedule]=useState('')
  const [topic,tag]=useState(n.topic)
  const [reason,justify]=useState(n.reason)
  const [busy,lock]=useState(false)
  const [failed,fail]=useState(false)
  const revise=action==='revise'
  async function commit(){
    if(!lesson.trim()||busy)return
    lock(true)
    const note:Note={
      text:revise?text:n.text,reason:revise?reason:n.reason,condition:revise?condition:n.condition,
      topic,deadline:action==='withdraw'?'':deadline,status:'confirmed',
      exposure:'interpreted',firstSeen:n.firstSeen??base.event?.checkedAt??null,
      stance:revise?'custom':action==='defer'?'unsure':n.stance,
      binding:action==='maintain'?n.binding:'manual',
    }
    const event=base.event
    const result=await saveVersion({id,parent:v,packet:v.packet,action,note,event,lesson:label(aspects[aspect],zh)+' · '+lesson})
    if(result)close()
    else {lock(false);fail(true)}
  }
  return <form className="jReflection" onSubmit={e=>{e.preventDefault();void commit()}}>
    <strong>{zh?'这次的材料影响了哪一句？':'Which part does this evidence affect?'}</strong>
    <blockquote>{n.text}</blockquote>
    {base.event&&<ReceiptView event={base.event} version={v}/>}
    <div className="jRow">{(['maintain','revise','withdraw','defer'] as const).map(a=>
      <button type="button" key={a} aria-pressed={action===a} onClick={()=>pick(a)}>{label(actions[a],zh)}</button>)}</div>
    {revise&&<>
      <label>{zh?'新的判断':'New judgment'}<textarea name="revised" maxLength={1000} required value={text} onChange={e=>write(e.target.value)}/></label>
      <label>{zh?'新的依据':'New reasons'}<textarea maxLength={1200} value={reason} onChange={e=>justify(e.target.value)}/></label>
      <label>{zh?'下次检查什么？':'What should I check next?'}<textarea maxLength={1200} value={condition} onChange={e=>change(e.target.value)}/></label>
    </>}
    <div className="jRow"><label>{zh?'涉及哪方面':'What changed'}<select value={aspect} onChange={e=>select(+e.target.value)}>
      {aspects.map((w,i)=><option key={i} value={i}>{label(w,zh)}</option>)}</select></label>
      <label>{zh?'主题':'Topic'}<input maxLength={60} value={topic} onChange={e=>tag(e.target.value)}/></label>
      {action!=='withdraw'&&<label>{zh?'下次回看':'Next review'}<input type="date" max="9999-12-31" value={deadline} onChange={e=>schedule(e.target.value)}/></label>}</div>
    <label>{zh?'依据、经验与下次检查项':'Evidence, lesson and next check'}<textarea name="lesson" required maxLength={960} value={lesson} onChange={e=>explain(e.target.value)}/></label>
    <small>{zh?'旧版会保留。只有维持原命题才延续原判据。':'Previous versions remain. Only maintaining the exact claim retains its test.'}</small>
    {failed&&<p role="alert">{zh?'记录变化或写入失败。保留了输入，请核对最新版。':'Entry changed or save failed. Your text is preserved. Check the latest version.'}</p>}
    <div className="jRow"><button className="jPrimary" disabled={busy||!lesson.trim()||(revise&&!text.trim())}>{zh?'保存复盘':'Save reflection'}</button>
      <button type="button" onClick={close}>{zh?'取消':'Cancel'}</button></div>
  </form>
}

function EntryComparison({entry:e}:{entry:Entry}){
  const {zh}=useLanguage()
  const t=bilingual(zh)
  const original=e.versions[0].note
  const v=current(e),n=v.note
  const updated=e.versions.length>1
  const heading=v.action==='withdraw'?t('已撤回的看法','Withdrawn view'):updated?
    t('我现在的看法','My view now'):t('我会在什么情况下改判','What would change my mind')
  return <div className="jCompare">
    <div><small>{t('我的原话','My original words')}</small><blockquote>{original.text}</blockquote>
      {original.reason&&<p>{original.reason}</p>}</div>
    <div><small>{heading}</small>
      {updated?<><blockquote>{n.text}</blockquote><p>{v.lesson}</p></>:<p>{n.condition||t('尚未写下条件','No condition yet')}</p>}</div>
  </div>
}

function JournalEntry({entry:e}:{entry:Entry}){
  const {zh}=useLanguage()
  const t=bilingual(zh)
  const v=current(e),n=v.note,p=v.packet,event=lastEvent(e,v)
  const [edit,start]=useState<EditState>()
  const [title,rename]=useState<string>()
  const [remove,confirm]=useState(false)
  const [busy,lock]=useState(false)
  const [error,warn]=useState(false)
  const [unchanged,repeat]=useState(false)
  const [checkVersion,pick]=useState<Version>()
  async function check(selected:Version){
    lock(true);warn(false);repeat(false)
    try{
      const response=await fetch('/api/daily',{cache:'no-store',signal:AbortSignal.timeout(15000)})
      if(!response.ok)throw Error()
      const latest=await response.json() as Issue
      const result=(isCurve(selected.packet)?reviewCurve:reviewDaily)(selected.packet,latest)
      const existing=e.events.some(x=>x.versionId===selected.id&&x.id===result.id)
      if(!await recordEvent(e.id,selected.id,result))throw Error()
      pick(selected);repeat(existing)
    }catch{warn(true)}finally{lock(false)}
  }
  async function apply(task:Promise<boolean>){
    const ok=await task
    warn(!ok)
    if(ok){rename(undefined);confirm(false)}
  }
  const previous=checkVersion&&lastEvent(e,checkVersion)
  const curve=isCurve(p)&&n.status==='confirmed'&&e.versions.every(item=>item.action==='initial'||item.action==='maintain')
  const reviewable=n.binding==='original'&&n.status==='confirmed'
  const linked=curve||reviewable
  return <article className="jPanel jEntry">
    <div className="jRow"><span className="jTag">{n.topic||label(p.question,zh)}</span>
      <small>{n.status==='draft'?t('草稿','Draft'):label(actions[v.action],zh)} · v{e.versions.length} · {dateLabel(v.createdAt,zh)}</small>
      {due(v)&&<b className="jDue"><CalendarDays size={15}/> {t('到期回看','Due')} · {n.deadline}</b>}</div>
    <h3>{e.title}</h3>
    <small>{p.kind==='labor'&&p.metadata.country+' · '+p.metadata.period+' · '}{label(p.use,zh)}</small>
    {title!==undefined&&<form onSubmit={ev=>{ev.preventDefault();void apply(renameEntry(e.id,title))}}>
      <label>{t('标题','Title')}<input maxLength={120} value={title} onChange={ev=>rename(ev.target.value)}/></label>
      <div className="jRow"><button disabled={!title.trim()}>{t('保存标题','Save title')}</button><button type="button" onClick={()=>rename(undefined)}>{t('取消','Cancel')}</button></div>
    </form>}
    <EntryComparison entry={e}/>
    {curve&&<p>{label(p.facts.R1??p.target,zh)} · {t('仅核对所选利差方向，不解读你的文字。','Only the selected spread direction is tested. Your words stay separate.')}</p>}
    {!e.archived&&linked&&<small>{t('下次点击核对时读取最新原刊。缺少可比数据时保留待核状态。','The next manual check reads the latest issue. Missing comparable evidence leaves this pending.')}</small>}
    {event?<ReceiptView event={event} version={v}/>:linked&&p.facts.K1?<p>{label(p.facts.K1,zh)}</p>:
      <small>{t('手动回看，未绑定自动判据。','Manual review. No automatic test attached.')}</small>}
    {previous&&checkVersion.id!==v.id&&<div><b>{t('旧版资料','Earlier version')} · v{e.versions.findIndex(x=>x.id===checkVersion.id)+1}</b>
      <ReceiptView event={previous} version={checkVersion}/></div>}
    {unchanged&&<small role="status">{t('同一份证据已记录。','Evidence already recorded.')}</small>}
    {error&&<p role="alert" className="jWarning">{t('无法读取或写入，保留原记录。请核对数据服务和其他标签页。','Could not read or save. Original retained. Check the local service and other tabs.')}</p>}
    <div className="jRow">
      {!e.archived&&!edit&&<>
        <button className="jPrimary" onClick={()=>start({version:v,event})}>{n.status==='draft'?t('继续草稿','Resume draft'):t('写复盘','Reflect')}</button>
        {curve&&<button disabled={busy} onClick={()=>void check(v)}>{t('核对止日后首个观测','Check first observation after end')}</button>}
        {reviewable&&<button disabled={busy} onClick={()=>void check(v)}>{t('核对最新原刊','Check latest edition')}</button>}
      </>}
      <a href={p.route}>{p.kind==='daily'?t('回到原期','Source edition'):t('按原配置重算','Rerun with current data')}</a>
      {p.kind==='study'&&<a href={reviewRoute}>{t('核验原 ZIP','Verify original ZIP')}</a>}
    </div>
    {edit&&<Reflection base={edit} id={e.id} close={()=>start(undefined)}/>}
    <details><summary>{t('原话、建议与复盘记录','Words, advice and review history')} · {e.versions.length}</summary>
      {e.versions.map((item,i)=><div key={item.id}><VersionView entry={e} version={item} index={i}/>
        {!e.archived&&item.id!==v.id&&(item.note.binding==='original'||(isCurve(item.packet)&&item.action==='initial'&&item.note.status==='confirmed'))&&
          <button disabled={busy} onClick={()=>void check(item)}>{t('仅核对旧版','Check prior claim')} · v{i+1}</button>}
      </div>)}
    </details>
    {!edit&&<div className="jRow jManage">
      {e.archived?<><button onClick={()=>void apply(archiveEntry(e.id,false))}>{t('撤销移除','Restore entry')}</button>
        <button onClick={()=>confirm(true)}>{t('彻底删除','Delete permanently')}</button>
        {remove&&<div className="jWarning"><p>{t('将删除本条所有版本、理由、分析和复盘。不会删除备份文件和原刊。','Deletes all versions, reasons, analysis and reflections for this entry. Backups and publications remain.')}</p>
          <button onClick={()=>void apply(deleteEntry(e.id))}>{t('确认彻底删除','Confirm deletion')}</button>
          <button onClick={()=>confirm(false)}>{t('取消','Cancel')}</button></div>}</>:
        <><button onClick={()=>rename(e.title)}>{t('改名','Rename')}</button>
          <button onClick={()=>void apply(archiveEntry(e.id,true))}>{t('移除','Remove')}</button></>}
    </div>}
  </article>
}

export function Journal({snapshot}:{snapshot?:Snapshot}){
  const {zh}=useLanguage()
  const {entries}=useJournal()
  const [search,query]=useState('')
  const [archived,show]=useState(false)
  const findings=useFindings(snapshot)
  const target=history.state?.finding
  useLayoutEffect(()=>{
    if(!target)return
    const id=requestAnimationFrame(()=>{
      const selected=document.getElementById('finding-'+target)
      selected?.focus({preventScroll:true})
      selected?.scrollIntoView({block:'center'})
    })
    return ()=>cancelAnimationFrame(id)
  },[target])
  const pending=new Set(findings?.filter(e=>pendingHere(e,snapshot)))
  const matches=archived?[]:findings?.filter(item=>item.versions.some(v=>
    [v.question,v.view,v.condition,v.evidence.kind==='gap'?v.evidence.data.order.join(' '):v.evidence.data.country]
      .join(' ').toLocaleLowerCase().includes(search.trim().toLocaleLowerCase())))
      .sort((a,b)=>Number(pending.has(b))-Number(pending.has(a)))??[]
  const visible=entries.filter(e=>e.archived===archived&&[e.title,...e.versions.flatMap(v=>[
    v.note.topic,v.note.text,v.note.reason,v.note.condition,v.lesson,...v.packet.question,
  ])].join(' ').toLocaleLowerCase().includes(search.trim().toLocaleLowerCase())).sort((a,b)=>priority(a)-priority(b))
  return <div className="jUi jJournal">
    <div className="jHeading"><h2><BookOpen size={22}/>{zh?'我的判断':'My judgments'}</h2>
      <div className="jRow"><a href={laborExercise}>{zh?'就业对照':'Employment exercise'}</a><a href="?daily=1">{zh?'从日报开始':'Start with Daily'}</a></div>
    </div>
    <LocalNotice/>
    <LocalTransfer/>
    <div className="jRow jTools"><label className="jSearch"><Search size={16}/><input type="search" aria-label={zh?'搜索原话、主题或经验':'Search words, topics or lessons'}
      placeholder={zh?'搜索原话、主题或经验':'Search words, topics or lessons'} value={search} onChange={e=>query(e.target.value)}/></label>
      {[false,true].map(a=><button key={String(a)} aria-pressed={a===archived} onClick={()=>show(a)}>
        {a?(zh?'已移除':'Removed'):(zh?'全部判断':'Judgments')} · {entries.filter(e=>e.archived===a).length+(a?0:findings?.length??0)}</button>)}</div>
    {(!findings||findings.partial)&&<p role="alert">{zh?'无法读取本机证据，未覆盖原记录。':'Saved evidence unavailable. Original records preserved.'}</p>}
    {matches.map(item=><FindingEntry key={item.id} entry={item} snapshot={snapshot}/>)}
    <small>{backupBoundary(zh)} {visible.length>0&&(zh?'旧记录未保存 4.1 的原值快照。':'Older entries lack 4.1 input snapshots.')}</small>
    {findings&&!matches.length&&!visible.length&&<div className="jPanel jEmpty"><h3>{entries.length||findings.length||search.trim()||archived?(zh?'没有匹配的记录':'No matching entries'):(zh?'暂无已保存的判断':'No saved judgments yet')}</h3>
    </div>}
    {visible.map(e=><JournalEntry key={e.id} entry={e}/>)}
    <small>{zh?'仅此浏览器与端口可见。按证据进展、到期时间优先展示。判断口径各异，不统计个人命中率。':'Local to this browser and port. Evidence updates and due entries come first. Different claims are not scored together.'}</small>
    <CurveReplay/>
    <Transfer/>
  </div>
}
