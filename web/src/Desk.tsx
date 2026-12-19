import {PolicyShelf,savedPolicy} from './PolicyStudy.tsx'
import {factorList,FactorShelf,FactorBackup} from './FactorStudy.tsx'
import {JournalLink} from './JudgmentCard.tsx'
import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { ArrowUpRight, Bell, Bookmark, ChartNoAxesCombined, Database, Download, FlaskConical, RefreshCw, Upload } from 'lucide-react'
import { useLanguage } from './Language.tsx'
import { editDesk, restoreBackup, toggleIndicator, useCountries, useDesk, usePins } from './desk.ts'
import { backupOf, maxBackupBytes, mergeBackup, metricHref, metricKey, metricWatch, pinKey, pinTarget, pinWatch, readBackup, type Backup, type SavedResearch } from './deskModel.ts'
import { archiveOrder, collectAlerts, mergeReminders } from './deskAlerts.ts'
import { dateLabel, metrics, type Filter, type Snapshot } from './model.ts'
import type { Issue } from './dailyModel.ts'
import './desk.css'

const panels=[
  {key:'pins',zh:'跟踪',en:'Tracking',icon:Bookmark},
  {key:'indicators',zh:'指标',en:'Indicators',icon:ChartNoAxesCombined},
  {key:'research',zh:'研究',en:'Research',icon:FlaskConical},
  {key:'alerts',zh:'复查',en:'Reviews',icon:Bell},
  {key:'backup',zh:'备份',en:'Backup',icon:Database},
] as const

const fieldNames:Record<string,[string,string]>={
  start_year:['起始年份','Start year'],end_year:['结束年份','End year'],frequency:['频率','Frequency'],
  vintage:['归档版本','Vintage'],unit:['单位','Unit'],x_unit:['X 单位','X unit'],y_unit:['Y 单位','Y unit'],
  source_codes:['来源代码','Source codes'],x_indicator:['总体指标','Headline series'],y_indicator:['青年指标','Youth series'],
  country:['经济体','Economy'],year:['结束年份','End year'],case:['案例','Case'],period:['期间','Period'],cutoff:['截止日期','Cutoff'],base:['基准','Baseline'], metric:['指标','Indicator'],mode:['方法','Method'],
  x:['解释变量','Explanatory variable'],y:['结果变量','Outcome variable'],tx:['解释变量变换','X transformation'],
  ty:['结果变量变换','Y transformation'],lag:['滞后','Lag'],peers:['其他经济体','Peer economies'],
  annual:['年度聚合','Annual aggregation'],start:['开始期间','Start'],end:['结束期间','End'],
  windows:['窗口','Windows'],bandwidth:['带宽','Bandwidth'],common:['共同样本','Common sample'],
  other:['其他选项','Other options'],edition:['日报期号','Edition'],record:['原资料','Source record'],
  idea:['原猜想','Original hypothesis'],linkedIdea:['所选猜想','Selected hypothesis'],configuration:['配置版本','Configuration version'],
  retrieved:['读取时间','Retrieved'], batch_id:['本机批次','Local batch'],upstream:['上游版本','Source vintage'],
  code:['代码版本','Code version'],sample_id:['样本标识','Sample ID'],research_run_id:['运行标识','Run ID'],
  report_id:['报告标识','Report ID'],report_type:['报告类型','Report type'],
}

function useDate(){
  const {zh}=useLanguage()
  return (value:string)=>Number.isFinite(Date.parse(value)) && value.includes('T')?
    new Intl.DateTimeFormat(zh?'zh-CN':'en',{dateStyle:'medium',timeStyle:'short'}).format(new Date(value)):value
}

async function fetchIssue(edition:string,signal:AbortSignal){
  const response=await fetch('/api/daily?'+new URLSearchParams({edition}),{signal,cache:'no-store'})
  if(!response.ok)throw new Error('daily')
  const issue:Issue=await response.json()
  if(!issue.edition || !Array.isArray(issue.entries) || !Array.isArray(issue.links) || (edition && issue.edition!==edition))throw new Error('daily')
  return issue
}

function ArchiveDetails({ref}:{ref:NonNullable<ReturnType<typeof pinTarget>>}){
  const {zh,tr}=useLanguage()
  const l=(zhText:string,en:string)=>zh?zhText:en
  const [open,setOpen]=useState(false)
  const [retry,setRetry]=useState(0)
  const [result,setResult]=useState<{issue?:Issue,error?:boolean}>({})
  const {edition,id,kind}=ref
  useEffect(()=>{
    if(!open)return
    const controller=new AbortController()
    fetchIssue(edition,controller.signal).then(issue=>setResult({issue})).catch(()=>{
      if(!controller.signal.aborted)setResult({error:true})
    })
    return ()=>controller.abort()
  },[open,retry,edition])
  const original=result.issue && (kind==='entry'?result.issue.entries.some(row=>row.id===id):
    result.issue.links.some(row=>row.id===id))
  const ideas=result.issue?.links.filter(row=>kind==='idea'?row.id===id:row.evidence.includes(id))??[]
  function reset(){setResult({});setRetry(n=>n+1)}
  return <details className="deskSub" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>{l('原期资料与判据','Archive details and criteria')}</summary>
    {open && <div aria-live="polite">
      {result.error || original===false?<><p>{l('原资料暂不可用。','Original material is unavailable.')}</p>
        <button className="deskButton" type="button" onClick={reset}>{l('重试','Retry')}</button></>:
        original===undefined?<p>{l('正在读取原期…','Loading original edition…')}</p>:
        ideas.length?ideas.map(idea=><div className="deskCriteria" key={idea.id}>
          <strong>{tr(idea.title)}</strong><p>{l('支持','Support')} · {tr(idea.support)}</p><p>{l('削弱','Weaken')} · {tr(idea.weaken)}</p>
        </div>):<p>{l('该资料没有明确关联的猜想。','This record has no explicitly linked hypothesis.')}</p>}
    </div>}
  </details>
}

function ResearchRow({study,remove}:{study:SavedResearch,remove:(study:SavedResearch)=>void}){
  const {zh,tr}=useLanguage()
  const l=(zhText:string,en:string)=>zh?zhText:en
  const formatDate=useDate()
  const [editing,edit]=useState(false)
  function display(value:string|number|boolean){
    if(value==='unknown')return l('上游未锁定','Upstream unpinned')
    if(typeof value==='string' && Object.hasOwn(metrics,value))return tr(metrics[value as Filter['metric']].label)
    return typeof value==='boolean'?value?l('是','Yes'):l('否','No'):tr(String(value))
  }
  const versionEntries=Object.entries(study.version ?? {})
  const hasResult=Boolean(study.version?.sample_id || study.version?.research_run_id || study.version?.report_id || (study.kind==='employment' && study.version?.batch_id))
  return <details className="deskRow">
    <summary><span className="deskTitle">{study.name}</span>
      <span className="deskMeta">{formatDate(study.savedAt)} · {hasResult?l('历史版本引用','Historical reference'):l('方案草稿','Draft configuration')}</span>
    </summary>
    <div className="deskDetail">
      <p>{tr(study.question)}</p>
      <dl className="deskPairs">
        {Object.entries(study.options).map(([key,value])=><div key={key}><dt>{fieldNames[key]?.[zh?0:1]??tr(key.replaceAll('_',' '))}</dt><dd>{display(value)}</dd></div>)}
      </dl>
      {versionEntries.length>0 && <details className="deskSub"><summary>{l('版本与来源','Versions and sources')}</summary>
        <dl className="deskPairs">
          {versionEntries.map(([key,value])=><div key={key}><dt>{fieldNames[key]?.[zh?0:1]??key}</dt><dd>{key==='retrieved'?formatDate(value):value==='unknown'?l('上游未锁定','Upstream unpinned'):value}</dd></div>)}
        </dl>
      </details>}
      {study.source && pinTarget(study.source) && <a className="deskLink" href={pinTarget(study.source)?.href}>{l('打开研究原文','Open source record')} <ArrowUpRight size={14}/></a>}
      <p className="deskMeta">{hasResult?
        (study.reviewRoute?l('历史结果请用所保存的复核包校验。','Use the original verification package to check the historical result.'):
          l('此处保存方案与版本引用。查看历史结果需要原报告或原复核文件。','The configuration and version references are saved here. Viewing the historical result requires the original report or verification file.')):
        l('打开方案后可确认参数，再使用当前可用数据计算。','Open the configuration to confirm the parameters before using current data.')}</p>
      <div className="deskActions">
        <a className="deskPrimary" href={study.route}>{hasResult?l('用当前数据重跑','Rerun with current data'):l('打开研究方案','Open configuration')}<ArrowUpRight size={14}/></a>
        {hasResult && study.reviewRoute && <a className="deskButton" href={study.reviewRoute}>{l('选择原复核包','Choose verification package')}</a>}
        <button className="deskButton" type="button" onClick={()=>edit(!editing)}>{l('重命名','Rename')}</button>
        <button className="deskButton deskQuiet" type="button" onClick={()=>remove(study)}>{l('移除','Remove')}</button>
      </div>
      {editing && <form className="deskEdit" onSubmit={e=>{
        e.preventDefault()
        const name=String(new FormData(e.currentTarget).get('name')??'').trim()
        if(!name)return
        editDesk(data=>({...data,research:data.research.map(row=>row.id===study.id?{...row,name}:row)}))
        edit(false)
      }}><label>{l('本机名称','Local name')}<input name="name" required maxLength={160} defaultValue={study.name}/></label>
        <button type="submit" className="deskPrimary">{l('保存名称','Save name')}</button></form>}
    </div>
  </details>
}

type Props={snapshot?:Snapshot,filter?:Filter,close:()=>void,refresh?:()=>void}

export function Desk({snapshot,filter,refresh}:Props){
  const {zh,tr}=useLanguage()
  const l=(zhText:string,en:string)=>zh?zhText:en
  const {data,temporary}=useDesk()
  const {toggle:togglePin}=usePins()
  const {toggle:toggleCountry}=useCountries()
  const formatDate=useDate()
  const [panel,select]=useState<typeof panels[number]['key']>('pins')
  const [removed,setRemoved]=useState<SavedResearch|null>(null)
  const [backup,setBackup]=useState<Backup|null>(null)
  const [message,setMessage]=useState('')
  const file=useRef<HTMLInputElement>(null)
  const seq=useRef(0)
  const [cycle,recheck]=useState(0)
  const [checking,setChecking]=useState(false)
  const [offline,setOffline]=useState(false)
  const [unknown,setUnknown]=useState(0)
  const [showRead,setShowRead]=useState(false)
  const [clock,setClock]=useState(Date.now)
  const enabledKey=JSON.stringify(data.alerts.enabled)
  const pinList=JSON.stringify(data.pins)
  const metricsList=JSON.stringify(data.indicators)
  const enabled=data.alerts.enabled
  const archived=(value:string)=>{
    const translated=tr(value)
    return !zh && translated===value && /[\u4e00-\u9fff]/.test(value)?<><span lang="zh-CN">{value}</span> <small className="deskMeta">Original Chinese</small></>:translated
  }
  const alerts=data.alerts.rows.filter(row=>(row.watches??[row.watch]).some(watch=>enabled.includes(watch)) &&
    data.alerts.states[row.id]?.mode!=='closed' &&
    (data.alerts.states[row.id]?.mode!=='later' || (data.alerts.states[row.id]?.until??0)<=clock) &&
    (showRead || data.alerts.states[row.id]?.mode!=='read'))
  const currentIndicator=filter && data.indicators.some(saved=>metricKey(saved)===metricKey(filter))
  const preview=backup && mergeBackup(data,backup)

  useEffect(()=>{
    const controller=new AbortController()
    async function check(){
      if(!data.alerts.enabled.length){setChecking(false);setOffline(false);setUnknown(0);return}
      setChecking(true)
      setClock(Date.now())
      const archiveIds=[...new Set(data.pins.flatMap(pin=>{
        const ref=pinTarget(pin)
        return enabled.includes(pinWatch(pin)) && ref?.kind==='entry'?[ref.edition]:[]
      }))]
      const needsDaily=data.pins.some(pin=>enabled.includes(pinWatch(pin)))
      let latest:Issue|undefined
      let failed=false
      if(needsDaily)try{latest=await fetchIssue('',controller.signal)}catch{failed=true}
      if(controller.signal.aborted)return
      const history=latest?archiveOrder(latest,archiveIds).filter(edition=>edition!==latest?.edition):archiveIds
      const archives=new Map<string,Issue>()
      for(let start=0;start<history.length;start+=5){
        const results=await Promise.allSettled(history.slice(start,start+5).map(edition=>fetchIssue(edition,controller.signal)))
        if(controller.signal.aborted)return
        for(const result of results){
          if(result.status==='rejected' || result.value.failed){failed=true;continue}
          archives.set(result.value.edition,result.value)
        }
      }
      if(latest?.failed)failed=true
      const time=new Date().toISOString()
      setOffline(failed)
      const collected=collectAlerts(data,latest,archives,snapshot)
      setUnknown(collected.pending.length)
      editDesk(current=>{
        const {rows,baseline,pending}=collectAlerts(current,latest,archives,snapshot)
        return {...current,alerts:{...current.alerts,baseline,rows:mergeReminders(current.alerts.rows,rows),
          lastChecked:failed || pending.length ? current.alerts.lastChecked:time}}
      })
      setChecking(false)
    }
    void check()
    return ()=>controller.abort()
  },[enabledKey,pinList,metricsList,cycle,snapshot])

  function toggleAlert(watch:string){
    editDesk(current=>({...current,alerts:{...current.alerts,enabled:current.alerts.enabled.includes(watch)?
      current.alerts.enabled.filter(key=>key!==watch):[...current.alerts.enabled,watch]}}))
  }
  function reviewButton(watch:string){
    const active=enabled.includes(watch)
    return <button className="deskButton" type="button" aria-pressed={active} onClick={()=>toggleAlert(watch)}>
      <Bell size={14}/>{active?l('复查已开启','Watching for changes'):l('开启复查','Watch for changes')}
    </button>
  }
  function reviewState(id:string,mode:'read'|'closed'|'later'){
    const until=mode==='later'?Date.now()+86400000:undefined
    editDesk(current=>({...current,alerts:{...current.alerts,states:{...current.alerts.states,[id]:{mode,until}}}}))
  }
  function download(){
    const url=URL.createObjectURL(new Blob([backupOf(data)],{type:'application/json'}))
    const link=document.createElement('a')
    link.href=url
    link.download='macropulse-workspace.json'
    link.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  async function upload(event:ChangeEvent<HTMLInputElement>){
    const selected=event.target.files?.[0]
    event.target.value=''
    if(!selected)return
    const ticket=++seq.current
    setMessage('')
    setBackup(null)
    if(selected.size>maxBackupBytes){
      setMessage(l('备份文件不能超过 1 MB。','Backup files must be 1 MB or smaller.'))
      return
    }
    if(!/\.json$/i.test(selected.name) || (selected.type && !['application/json','text/json','text/plain'].includes(selected.type))){
      setMessage(l('请选择 MacroPulse 工作台 JSON 备份。','Choose a MacroPulse workspace JSON backup.'))
      return
    }
    try{
      const parsed=readBackup(await selected.text())
      if(ticket===seq.current)setBackup(parsed)
    }catch{
      if(ticket===seq.current)setMessage(l('无法读取备份。请检查 JSON 内容或备份版本。','The backup could not be read. Check the JSON or the backup version.'))
    }
  }
  const factors=factorList()
  const hasResearch=Boolean(data.research.length||factors.length||savedPolicy())
  return <div className="deskBody">
    <nav className="deskNav" aria-label={l('工作台栏目','Workspace sections')}>
      {panels.map(({key,zh:cn,en,icon:Icon})=><button type="button" key={key} aria-current={panel===key?'page':undefined}
        onClick={()=>{select(key);setMessage('')}}><Icon size={17}/><span>{zh?cn:en}</span>{key==='alerts' && alerts.length>0 && <b>{alerts.length}</b>}</button>)}
    </nav>
    <div className="jDesk"><JournalLink/></div>
    {temporary && <p className="deskNotice" role="status">{l('本机存储不可写。新变更仅在当前页面保留，可导出备份。','Local storage is unavailable. Changes last on this page. You can export a backup.')}</p>}
    {panel==='pins' && <section className="deskSection" aria-label={l('我的跟踪','My tracking')}>
      <header><h3>{l('我的跟踪','My tracking')}</h3><p>{l('从收藏回到原期原条。','Return to the exact edition and record you saved.')}</p></header>
      {!data.pins.length && <div className="deskEmpty"><Bookmark size={20}/><strong>{l('暂无跟踪项','No tracked records yet')}</strong>
        <a className="deskLink" href="?daily=1">{l('去日报挑选资料','Browse the daily brief')}<ArrowUpRight size={15}/></a></div>}
      {data.pins.map(pin=>{
        const ref=pinTarget(pin)
        return <article className="deskRow" key={pinKey(pin)}>
          <h4>{archived(pin.title||pin.key||l('未命名跟踪项','Untitled tracking item'))}</h4>
          <p className="deskMeta">{ref?(ref.kind==='entry'?l('资料','Record'):l('猜想','Hypothesis')):l('待核对','Needs verification')}
            {pin.edition && <> · <time title={pin.edition}>{/^\d{4}-\d\d-\d\d/.test(pin.edition)?pin.edition.slice(0,10):pin.edition}</time></>}</p>
          {!ref && <p className="deskNotice">{l('原资料暂不可用。此跟踪项缺少可定位的原期或条目。','Original material is unavailable. This saved item is missing its edition or record reference.')}</p>}
          {ref && <ArchiveDetails ref={ref}/>}
          <div className="deskActions">
            {ref && <a className="deskPrimary" href={ref.href}>{l('回到原文','Open original')}<ArrowUpRight size={14}/></a>}
            {ref && reviewButton(pinWatch(pin))}
            <button type="button" className="deskButton deskQuiet" onClick={()=>togglePin(pin)}>{l('取消跟踪','Untrack')}</button>
          </div>
        </article>
      })}
    </section>}
    {panel==='indicators' && <section className="deskSection" aria-label={l('常看指标','Saved indicators')}>
      <header><h3>{l('常看指标','Saved indicators')}</h3><p>{l('保存经济体、指标和当前图表区间。','Save an economy, indicator, and chart range together.')}</p></header>
      {filter && <button type="button" className="deskPrimary deskFit" aria-pressed={Boolean(currentIndicator)}
        onClick={()=>toggleIndicator(filter)}><Bookmark size={15}/>{currentIndicator?l('移除当前指标','Remove current indicator'):l('收藏当前指标','Save current indicator')}</button>}
      {!data.indicators.length && <p className="deskEmpty">{filter?l('暂无指标收藏。','No saved indicators yet.'):l('从可用的宏观页面收藏指标。','Save an indicator from an available macro page.')}</p>}
      {data.indicators.map(item=>{
        const economy=snapshot?.economies.find(e=>e.iso===item.country)
        const card=economy?.cards.find(c=>c.indicator_id===item.metric)
        const latest=card?.latest
        return <article className="deskRow" key={metricKey(item)}>
          <h4>{economy?tr(economy.name):item.country} · {tr(metrics[item.metric].label)}</h4>
          <p className="deskMeta">{tr(item.range)} · {latest?l('最新观测期','Latest observation')+' '+dateLabel(latest.period,latest.frequency):
            tr(card?.unavailable_reason || (snapshot?l('当前批次没有该指标的观测值','No observation for this indicator in the current batch'):l('宏观数据暂不可用','Macro data are temporarily unavailable')))}</p>
          <div className="deskActions">
            <a className="deskPrimary" href={metricHref(item)}>{l('查看指标','Open indicator')}<ArrowUpRight size={14}/></a>
            {reviewButton(metricWatch(item))}
            <button type="button" className="deskButton deskQuiet" onClick={()=>toggleIndicator(item)}>{l('移除','Remove')}</button>
          </div>
        </article>
      })}
      <header className="deskSectionAfter"><h3>{l('常看经济体','Watched economies')}</h3></header>
      {data.countries.length>0?<div className="deskCountries">{data.countries.map(country=>{
        const name=tr(snapshot?.economies.find(e=>e.iso===country)?.name??country)
        return <div key={country}><a className="deskLink" href={'?'+new URLSearchParams({country})}>{name}</a>
          <button className="deskButton deskQuiet" type="button" onClick={()=>toggleCountry(country)}
            aria-label={l('取消关注 '+name,'Unstar '+name)}>{l('取消关注','Unstar')}</button></div>
      })}</div>:<p className="deskEmpty">{l('可从宏观页面点星标添加。','Star an economy from a macro page to add it here.')}</p>}
    </section>}
    {panel==='research' && <section className="deskSection" aria-label={l('我的研究','My research')}>
      <header><h3>{l('我的研究','My research')}</h3><p>{l('展开查看原问题、参数与已有版本。','Expand a study to see its original question, settings, and version references.')}</p></header>
      <FactorShelf records={factors}/><PolicyShelf/>
      {removed && <div className="deskNotice deskUndo" role="status">
        <span>{l('已移除本机研究记录。','Removed the local study record.')}</span>
        <button type="button" className="deskButton" onClick={()=>{
          editDesk(current=>current.research.some(row=>row.id===removed.id)?current:{...current,research:[removed,...current.research]})
          setRemoved(null)
        }}>{l('撤销','Undo')}</button>
      </div>}
      {!hasResearch && <div className="deskEmpty"><FlaskConical size={20}/><strong>{l('暂无已保存研究','No saved studies yet')}</strong>
        <a className="deskLink" href="?page=research&guide=1">{l('前往研究室','Open research lab')}<ArrowUpRight size={15}/></a></div>}
      {data.research.map(study=><ResearchRow key={study.id} study={study} remove={removedStudy=>{
        editDesk(current=>({...current,research:current.research.filter(row=>row.id!==removedStudy.id)}))
        setRemoved(removedStudy)
      }}/>)}
    </section>}
    {panel==='alerts' && <section className="deskSection" aria-label={l('复查提醒','Review reminders')}>
      <header><h3>{l('复查提醒','Review reminders')}</h3><p>{l('查看已发布的后续评估或所选指标的版本变化。','See published follow-ups and version changes for selected indicators.')}</p></header>
      <div className="deskActions">
        <button type="button" className="deskButton deskFit" disabled={checking || !enabled.length}
          onClick={()=>{refresh?.();recheck(n=>n+1)}}><RefreshCw size={15}/>{checking?l('检查中…','Checking…'):l('检查更新','Check for updates')}</button>
        <label className="deskCheck"><input type="checkbox" checked={showRead} onChange={e=>setShowRead(e.target.checked)}/>
          {l('显示已读','Show read')}</label>
      </div>
      <div aria-live="polite">
        {data.alerts.lastChecked && <p className="deskMeta">{l('上次成功检查','Last successful check')} · {formatDate(data.alerts.lastChecked)}</p>}
        {offline && <p className="deskNotice">{l('部分原档无法读取。请稍后重试。','Some archived material could not be read. Try again later.')}</p>}
        {!!unknown && <p className="deskNotice">{l('待核对','Needs verification')} · {unknown} · {l('更新依据或资料覆盖不足。','Evidence or source coverage is incomplete.')}</p>}
      </div>
      {!enabled.length && <p className="deskEmpty">{l('从跟踪项或收藏指标开启复查。','Enable reviews on a tracked record or saved indicator.')}</p>}
      {!!enabled.length && !alerts.length && !checking && !offline && !unknown && <p className="deskEmpty">{l('暂无新的复查提醒。','No new review reminders.')}</p>}
      {alerts.map(row=><article className="deskRow" key={row.id}>
        <h4>{archived(row.title)}</h4>
        <p className="deskMeta">{formatDate(row.when)}</p>
        <dl className="deskPairs">
          <div><dt>{l('原信息','Previous')}</dt><dd>{archived(row.before)}</dd></div>
          <div><dt>{l('变化理由','What changed')}</dt><dd>{archived(row.after)}</dd></div>
          <div><dt>{l('变化依据','Evidence')}</dt><dd>{row.evidence.map(tr).join(' · ')}</dd></div>
        </dl>
        {row.test && <details className="deskSub"><summary>{l('原判据','Original criteria')}</summary>
          <p>{l('支持','Support')} · {tr(row.test.support)}</p><p>{l('削弱','Weaken')} · {tr(row.test.weaken)}</p>
        </details>}
        <div className="deskActions">
          <a className="deskPrimary" href={row.href}>{l('查看依据','Open evidence')}<ArrowUpRight size={14}/></a>
          {data.alerts.states[row.id]?.mode!=='read' && <button className="deskButton" type="button" onClick={()=>reviewState(row.id,'read')}>{l('标为已读','Mark as read')}</button>}
          <button className="deskButton" type="button" onClick={()=>reviewState(row.id,'later')}>{l('明天再看','Snooze until tomorrow')}</button>
          <button className="deskButton deskQuiet" type="button" onClick={()=>reviewState(row.id,'closed')}>{l('关闭此提醒','Dismiss')}</button>
        </div>
      </article>)}
    </section>}
    {panel==='backup' && <section className="deskSection" aria-label={l('本机备份','Local backup')}>
      <header><h3>{l('本机备份','Local backup')}</h3><p>{l('备份包含个人偏好、跟踪引用与研究方案。请妥善保存。','The backup contains personal preferences, tracked references, and study configurations. Store it privately.')}</p></header>
      <FactorBackup/>
      <div className="deskActions">
        <button className="deskPrimary" type="button" onClick={download}><Download size={15}/>{l('导出 JSON','Export JSON')}</button>
        <button className="deskButton" type="button" onClick={()=>file.current?.click()}><Upload size={15}/>{l('选择备份','Choose backup')}</button>
        <input ref={file} type="file" accept=".json,application/json" hidden onChange={upload}/>
      </div>
      <p className="deskMeta">{l('偏好按浏览器与站点地址保存。5173 和 5174 的记录独立。','Preferences are saved by browser and site address. Records on ports 5173 and 5174 are separate.')}</p>
      {message && <p className="deskNotice" role="status">{message}</p>}
      {preview && backup && <div className="deskRow deskPreview">
        <h4>{l('恢复预检','Restore preview')}</h4>
        <dl className="deskCounters">
          <div><dt>{l('新增','New')}</dt><dd>{preview.added}</dd></div>
          <div><dt>{l('重复','Duplicates')}</dt><dd>{preview.repeated}</dd></div>
          <div><dt>{l('冲突','Conflicts')}</dt><dd>{preview.conflicts}</dd></div>
          <div><dt>{l('无法识别','Unrecognized')}</dt><dd>{preview.unrecognized}</dd></div>
        </dl>
        {(['added','repeated','conflicts'] as const).map(kind=>preview[kind]>0 && <details className="deskSub" key={kind}>
          <summary>{{added:l('新增项目','New items'),repeated:l('重复项目','Duplicate items'),conflicts:l('冲突项目','Conflicting items')}[kind]} · {preview[kind]}</summary>
          <ul className="deskPreviewList">{preview.changes.filter(row=>row.kind===kind).map((row,index)=><li key={index}>{tr(row.label)}</li>)}</ul>
        </details>)}
        <p>{l('保留现有记录，只恢复可识别的新增项。','Existing records take priority. Only recognized new items will be restored.')}</p>
        <div className="deskActions">
          <button type="button" className="deskPrimary" disabled={!preview.added} onClick={()=>{
            const result=restoreBackup(backup,preview)
            if(result.done){
              setBackup(null)
              setMessage(l('备份已恢复。','Backup restored.'))
            }else if(result.changed)setMessage(l('本机记录刚刚发生变化。请核对新的预检结果。','Local records just changed. Review the updated preview.'))
            else setMessage(l('无法写入本机存储。现有记录仍可使用。','Local storage could not be written. Existing records are still available.'))
          }}>{l('确认恢复','Restore new items')}</button>
          <button type="button" className="deskButton" onClick={()=>{setBackup(null);setMessage('')}}>{l('取消','Cancel')}</button>
        </div>
      </div>}
    </section>}
  </div>
}
export default Desk
