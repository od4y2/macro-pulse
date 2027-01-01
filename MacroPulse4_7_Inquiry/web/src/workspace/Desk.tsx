import {Resume} from '../app/Continue.tsx'
import {FactorReturn} from '../research/factors/FactorReturn.tsx'
import {LaborArchive} from './InsightReview.tsx'
import {PolicyShelf,savedPolicy} from '../research/policy/PolicyStudy.tsx'
import {useFactorHistory} from '../research/factors/factorState.ts'
import {FactorShelf,FactorBackup} from '../research/factors/FactorStudy.tsx'
import {backupBoundary, JournalLink} from './JournalLink.tsx'
import {ContinueFinding, ReviewList, useLocalRows} from './PendingFindings.tsx'
import {LocalTransfer} from './LocalTransfer.tsx'
import {useJournal} from './journal.ts'
import {exportWorkspace,useExportTime} from '../research/exportReceipt.ts'
import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import { ArrowUpRight, Bell, Bookmark, ChartNoAxesCombined, Database, Download, ChartSpline, RefreshCw, Upload } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { editDesk, restoreBackup, removeIndicator, saveIndicator, useCountries, useDesk, usePins } from './desk.ts'
import { findResearch, maxBackupBytes, maxBackupItems, maxBackupMiB, mergeBackup, metricHref, metricKey, metricRange, metricWatch, pinKey, pinTarget, pinWatch, readBackup, type Backup, type BackupPreview, type SavedFilter, type SavedResearch } from './deskModel.ts'
import { archiveOrder, collectAlerts, groupPins, mergeReminders, repeatedEditions } from './deskAlerts.ts'
import { dateLabel, metrics, type Filter, type Snapshot } from '../shared/model.ts'
import { archiveDate, fetchEditions, fetchIssue, uniqueRecord, type Issue } from '../daily/dailyModel.ts'
import './desk.css'

const panels=[
  {key:'pins',zh:'跟踪',en:'Tracking',icon:Bookmark},
  {key:'indicators',zh:'指标',en:'Indicators',icon:ChartNoAxesCombined},
  {key:'research',zh:'研究',en:'Research',icon:ChartSpline},
  {key:'alerts',zh:'复查',en:'Reviews',icon:Bell},
  {key:'backup',zh:'备份',en:'Backup',icon:Database},
] as const

const fieldNames:Record<string,[string,string]>={
  yCountry:['Y 经济体','Y economy'],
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

function ArchiveDetails({ref,archive}:{ref:NonNullable<ReturnType<typeof pinTarget>>,archive?:Issue}){
  const {zh,tr}=useLanguage()
  const l=(zhText:string,en:string)=>zh?zhText:en
  const [open,setOpen]=useState(false)
  const [retry,setRetry]=useState(0)
  const [result,setResult]=useState<{issue?:Issue,error?:boolean}>({})
  const {edition,id,kind}=ref
  useEffect(()=>{
    if(!open||archive)return
    const controller=new AbortController()
    fetchIssue(edition,controller.signal).then(issue=>setResult({issue})).catch(()=>{
      if(!controller.signal.aborted)setResult({error:true})
    })
    return ()=>controller.abort()
  },[open,retry,edition,archive])
  const issue=archive??result.issue
  const original=issue && (kind==='entry'?issue.entries.some(row=>row.id===id):
    issue.links.some(row=>row.id===id))
  const ideas=issue?.links.filter(row=>kind==='idea'?row.id===id:row.evidence.includes(id))??[]
  function reset(){setResult({});setRetry(n=>n+1)}
  return <details className="deskSub" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>{l('原期资料与判据','Archive details and criteria')}</summary>
    {open && <div aria-live="polite">
      {(!archive&&result.error) || original===false?<><p>{l('原资料暂不可用。','Original material is unavailable.')}</p>
        <button className="deskButton" type="button" onClick={reset}>{l('重试','Retry')}</button></>:
        original===undefined?<p>{l('正在读取原期…','Loading original edition…')}</p>:
        ideas.length?ideas.map(idea=><div className="deskCriteria" key={idea.id}>
          <strong>{tr(idea.title)}</strong><p>{l('支持','Support')} · {tr(idea.support)}</p><p>{l('削弱','Weaken')} · {tr(idea.weaken)}</p>
        </div>):<p>{l('该资料没有明确关联的猜想。','This record has no explicitly linked hypothesis.')}</p>}
    </div>}
  </details>
}

function ResearchRow({study,remove,snapshot}:{study:SavedResearch,snapshot?:Snapshot,remove:(study:SavedResearch)=>void}){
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
  const cross=study.options.mode==='cross_section'
  const fields=Object.entries(study.options).filter(([key])=>key!=='country'||(!cross&&!study.options.case))
  const hasResult=Boolean(study.version?.sample_id || study.version?.research_run_id || study.version?.report_id || (study.kind==='employment' && study.version?.batch_id))
  const options=study.options
  const object=cross?options.peers:options.yCountry?[options.country,options.yCountry].join(' / '):options.case||options.country||options.record||options.idea
  const period=study.analysis?[study.analysis.snapshot.start,study.analysis.snapshot.end].join('–'):
    options.period||options.year||options.edition||[options.start||options.start_year,options.end||options.end_year].filter(Boolean).join('–')
  const version=study.version?.research_run_id||study.version?.report_id||study.version?.sample_id||study.version?.batch_id
  const zip=useExportTime(`zip.${study.version?.research_run_id??''}`)
  return <details className="deskRow">
    <summary><span className="deskTitle">{study.name}</span>
      <span className="deskMeta studyScope">{cross?l('横截面 · ','Cross-section · '):''}{object||'—'} · {period||l('未指定期间','Period not specified')}</span>
      {hasResult&&version&&<span className="deskMeta" title={version}>
        {l('上次运行','Last run')} · {version.slice(0,12)}
        {study.reviewRoute&&<> · {zip?l('已发起 ZIP 下载','ZIP download requested')+' '+formatDate(zip):l('未记录原 ZIP 下载','No ZIP download on record')}</>}
      </span>}
      <span className="deskMeta">{formatDate(study.savedAt)} · {hasResult?l('历史版本引用','Historical reference'):l('方案草稿','Draft configuration')}</span>
    </summary>
    <div className="deskDetail">
      <p>{tr(study.question)}</p>
      <dl className="deskPairs">
        {fields.map(([key,value])=><div key={key}><dt>{cross&&key==='peers'?l('样本经济体','Sample economies'):
          fieldNames[key]?.[zh?0:1]??tr(key.replaceAll('_',' '))}</dt><dd>{display(value)}</dd></div>)}
      </dl>
      {versionEntries.length>0 && <details className="deskSub"><summary>{l('版本与来源','Versions and sources')}</summary>
        <dl className="deskPairs">
          {versionEntries.map(([key,value])=><div key={key}><dt>{fieldNames[key]?.[zh?0:1]??key}</dt><dd>{key==='retrieved'?formatDate(value):value==='unknown'?l('上游未锁定','Upstream unpinned'):value}</dd></div>)}
        </dl>
      </details>}
      {study.source && pinTarget(study.source) && <a className="deskLink" href={pinTarget(study.source)?.href}>{l('打开研究原文','Open source record')} <ArrowUpRight size={14}/></a>}
      {study.analysis?<LaborArchive archive={study.analysis} snapshot={snapshot}/>:study.kind==='employment'&&
        <p>{l('此版本未保存分析快照，可按原参数重新计算。','No analysis snapshot saved. Recalculate using the original parameters.')}</p>}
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

type Props={snapshot?:Snapshot,filter?:SavedFilter,initialPanel?:typeof panels[number]['key'],close:()=>void,
  refresh?:()=>void,refreshing?:boolean,refreshFailed?:boolean}

function BackupInventory({data,studies}:{data:ReturnType<typeof useDesk>['data'],studies?:number}){
  const {zh}=useLanguage()
  const {entries,temporary}=useJournal()
  const date=useDate()
  const workspace=useExportTime('workspace')
  const journal=useExportTime('journal')
  const reasons=useExportTime('journalReasons')
  const factors=useExportTime('factors')
  const total=data.countries.length+data.indicators.length+data.pins.length+data.research.length
  const label=(time:string)=>time?(zh?'最近请求导出 ':'Last requested ')+date(time):(zh?'暂无导出记录':'No export recorded')
  return <section className="deskInventory" aria-label={zh?'备份清单':'Backup inventory'}>
    <div>
      <h4>{zh?'工作台 JSON':'Workspace JSON'} · {total}</h4>
      <p>{zh?'经济体':'Economies'} {data.countries.length} · {zh?'指标':'Indicators'} {data.indicators.length} · {zh?'跟踪':'Tracked'} {data.pins.length} · {zh?'研究方案':'Studies'} {data.research.length}</p>
      <small>{label(workspace)}</small>
    </div>
    <div>
      <h4>{zh?'旧版判断 JSON · 私有':'Legacy judgments JSON · Private'} · {entries.length}{temporary&&(zh?'（仅可读部分）':' (accessible entries only)')}</h4>
      <p>{zh?'明文文件，包含草稿、已移除项和历史。私密依据与心得需要另勾选。':'Plain text includes drafts, removed items and history. Select reasons and lessons separately.'}</p>
      <small>{label(journal>reasons?journal:reasons)}{journal||reasons?(journal>reasons?(zh?' · 未含私密依据':' · Reasons excluded'):(zh?' · 包含私密依据':' · Reasons included')):''}</small>
      <JournalLink/>
    </div>
    <div>
      <h4>{zh?'多因素历史 JSON · 私有':'Factor history JSON · Private'} · {studies??(zh?'无法读取':'Unavailable')}</h4>
      <p>{zh?'含各次研究版本与个人判断原话。':'Includes study versions and personal notes.'}</p>
      <small>{label(factors)}</small>
    </div>
    <p className="deskMeta"><strong>{backupBoundary(zh)}</strong> {zh?'只导出工作台会遗漏个人判断和多因素记录。以上文件均不含原 ZIP、周稿或复查状态。时间只表示发起下载，请核对实际文件。':'A workspace export omits judgments and factor histories. These files exclude original ZIPs, weekly drafts and reminder states. Times show download requests. Check the files on disk.'}</p>
  </section>
}

export function Desk({snapshot,filter,refresh,refreshing,refreshFailed,initialPanel='pins'}:Props){
  const {zh,tr}=useLanguage()
  const l=(zhText:string,en:string)=>zh?zhText:en
  const backupLimit=l(`每份备份最多 ${maxBackupMiB} MiB 和 ${maxBackupItems.toLocaleString('zh-CN')} 项。`,
    `Each backup allows up to ${maxBackupMiB} MiB and ${maxBackupItems.toLocaleString('en')} items.`)
  const {data,temporary}=useDesk()
  const {toggle:togglePin}=usePins()
  const {toggle:toggleCountry}=useCountries()
  const formatDate=useDate()
  const [back]=useState(()=>window.history.state?.deskReview)
  const [panel,select]=useState(panels.find(p=>p.key===back?.panel)?.key??initialPanel)
  const [lastRemoval,setLastRemoval]=useState<{item:SavedFilter,watched:boolean}|null>(null)
  async function removeMetric(item:SavedFilter){
    const watched=data.alerts.enabled.includes(metricWatch(item))
    await removeIndicator(item)
    setLastRemoval({item,watched})
  }
  const [removed,setRemoved]=useState<SavedResearch|null>(null)
  const [restoration,setRestoration]=useState<{backup:Backup,preview:BackupPreview}|null>(null)
  const [confirming,setConfirming]=useState(false)
  const [message,setMessage]=useState('')
  const file=useRef<HTMLInputElement>(null)
  const seq=useRef(0)
  const [cycle,recheck]=useState(0)
  const [checking,setChecking]=useState(false)
  const [attempt,setAttempt]=useState('')
  const [offline,setOffline]=useState(false)
  const [pending,setPending]=useState<string[]>([])
  const [issues,setIssues]=useState(new Map<string,Issue>())
  const unknown=pending.length
  const [showRead,setShowRead]=useState(!!back?.showRead)
  function leave(marker:string){
    const scroll=document.querySelector('.desk .dialogContent')?.scrollTop
    const h=window.history
    h.replaceState({...h.state,deskReview:{marker,panel,showRead,scroll}},'')
  }
  useEffect(()=>{
    if(!back)return
    const id=requestAnimationFrame(()=>{
      const root=document.querySelector<HTMLElement>('.desk .dialogContent')
      if(!root)return
      const link=Array.from(root.querySelectorAll<HTMLElement>('.findingReviewLink,.resumeFinding'))
        .find(a=>(a.dataset.finding??'')===back.marker)
      root.scrollTop=back.scroll
      ;(link??root.querySelector<HTMLElement>('.deskNav [aria-current]'))?.focus({preventScroll:true})
      const h=window.history
      h.replaceState({...h.state,deskReview:undefined},'')
    })
    return ()=>cancelAnimationFrame(id)
  },[back])
  const [clock,setClock]=useState(Date.now)
  const enabledKey=JSON.stringify(data.alerts.enabled)
  const pinList=JSON.stringify(data.pins)
  const metricsList=JSON.stringify(data.indicators)
  const enabled=data.alerts.enabled
  const needsSnapshot=data.indicators.some(item=>enabled.includes(metricWatch(item)))
  const waiting=needsSnapshot&&!!refreshing
  const unavailable=needsSnapshot&&(refreshFailed||!snapshot||snapshot.cached||!!snapshot.warning)
  const archived=(value:string)=>{
    const translated=tr(value)
    return !zh && translated===value && /[\u4e00-\u9fff]/.test(value)?<><span lang="zh-CN">{value}</span> <small className="deskMeta">Original Chinese</small></>:translated
  }
  const watched=data.alerts.rows.filter(row=>(row.watches??[row.watch]).some(watch=>enabled.includes(watch)))
  const alerts=watched.filter(row=>data.alerts.states[row.id]?.mode!=='closed' &&
    (data.alerts.states[row.id]?.mode!=='later' || (data.alerts.states[row.id]?.until??0)<=clock) &&
    (showRead || data.alerts.states[row.id]?.mode!=='read'))
  const currentIndicator=filter && data.indicators.some(saved=>metricKey(saved)===metricKey(filter))
  const {backup,preview}=restoration??{}

  useEffect(()=>{
    if(waiting)return
    const controller=new AbortController()
    async function check(){
      const duplicates=repeatedEditions(data.pins)
      const watching=enabled.length>0
      setChecking(watching)
      if(!watching){
        setPending([])
        setOffline(false)
        if(!duplicates.length){setIssues(new Map());return}
      }
      setClock(Date.now())
      const targets=data.pins.filter(pin=>enabled.includes(pinWatch(pin))).map(pinTarget)
      const archiveIds=targets.flatMap(ref=>ref?.kind==='entry'?[ref.edition]:[])
      const ideaIds=targets.flatMap(ref=>ref?.kind==='idea'?[ref.edition]:[])
      const needsDaily=data.pins.some(pin=>enabled.includes(pinWatch(pin)))
      let latest:Issue|undefined
      let failed=false
      if(needsDaily)try{latest=await fetchIssue('',controller.signal)}catch{failed=true}
      if(controller.signal.aborted)return
      const history=latest?archiveOrder(latest,archiveIds).filter(edition=>edition!==latest?.edition):archiveIds
      const ids=[...history,...ideaIds,...duplicates].filter(id=>id!==latest?.edition)
      const archives=await fetchEditions(ids,controller.signal)
      if(controller.signal.aborted)return
      if(latest&&!latest.failed)archives.set(latest.edition,latest)
      setIssues(archives)
      if(!watching)return
      if(latest?.failed||[...history,...ideaIds].some(id=>!archives.has(id)))failed=true
      const time=new Date().toISOString()
      setAttempt(time)
      setOffline(failed)
      const currentSnapshot=unavailable?undefined:snapshot
      const collected=collectAlerts(data,latest,archives,currentSnapshot)
      setPending(collected.pending)
      await editDesk(current=>{
        if(controller.signal.aborted||JSON.stringify(current.alerts.enabled)!==enabledKey)return current
        const {rows,baseline,observedAt,pending}=collectAlerts(current,latest,archives,currentSnapshot)
        setPending(pending)
        return {...current,alerts:{...current.alerts,baseline,observedAt,rows:mergeReminders(current.alerts.rows,rows),
          lastChecked:failed||pending.length||current.alerts.lastChecked>=time?current.alerts.lastChecked:time}}
      })
      if(!controller.signal.aborted)setChecking(false)
    }
    void check()
    return ()=>controller.abort()
  },[enabledKey,pinList,metricsList,cycle,snapshot,waiting,unavailable])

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
    try{exportWorkspace(data)}catch{
      select('backup')
      setMessage(l('备份超过上限，无法导出。','The backup exceeds the export limit.')+' '+backupLimit)
    }
  }
  async function upload(event:ChangeEvent<HTMLInputElement>){
    const selected=event.target.files?.[0]
    event.target.value=''
    if(!selected)return
    const ticket=++seq.current
    setMessage('')
    setRestoration(null)
    if(selected.size>maxBackupBytes){
      setMessage(backupLimit)
      return
    }
    if(!/\.json$/i.test(selected.name) || (selected.type && !['application/json','text/json','text/plain'].includes(selected.type))){
      setMessage(l('请选择 MacroPulse 工作台 JSON 备份。','Choose a MacroPulse workspace JSON backup.'))
      return
    }
    try{
      const parsed=readBackup(await selected.text())
      if(ticket===seq.current)setRestoration({backup:parsed,preview:mergeBackup(data,parsed)})
    }catch(error){
      if(ticket===seq.current)setMessage(error instanceof Error && ['count','size'].includes(error.message)?backupLimit:
        l('无法读取备份。请检查 JSON 内容或备份版本。','The backup could not be read. Check the JSON or the backup version.'))
    }
  }
  const history=useFactorHistory()
  const group=useLocalRows(snapshot)
  const alertCount=alerts.length+group.due.length
  const factors=history??[]
  const hasResearch=Boolean(data.research.length||factors.length||savedPolicy())
  return <div className="deskBody">
    <nav className="deskNav" aria-label={l('工作台栏目','Workspace sections')}>
      {panels.map(({key,zh:cn,en,icon:Icon})=><button type="button" data-tab={key} key={key} aria-current={panel===key?'page':undefined}
        onClick={()=>{select(key);setMessage('')}}><Icon size={17}/><span>{zh?cn:en}</span>{key==='alerts' && alertCount>0 && <b>{alertCount}</b>}</button>)}
    </nav>
    {panel!=='alerts'&&<ContinueFinding group={group} onLeave={leave}/>}
    {snapshot&&<Resume snapshot={snapshot}/>}
    <div className="jDesk"><JournalLink/></div>
    {!hasResearch&&!data.pins.length&&!data.indicators.length&&panel!=='backup'&&
      <p className="deskMeta">{l('更换浏览器、站点或端口前，请使用本机迁移。','Use local transfer before changing browser, site or port.')}
        {' '}<button className="deskLink" onClick={()=>select('backup')}>{l('打开备份','Open backup')}</button>
      </p>}
    {temporary && <div className="deskNotice deskWriteWarning" role="status">
      {l('本机存储不可写。新变更未写入，离开前请导出。','Storage unavailable. Changes last on this page only. Export before leaving.')}
      <button type="button" className="deskButton" onClick={download}>{l('导出当前工作台','Export current workspace')}</button>
    </div>}
    {panel==='pins' && <section className="deskSection" aria-label={l('我的跟踪','My tracking')}>
      <header><h3>{l('我的跟踪','My tracking')}</h3></header>
      {!data.pins.length && <div className="deskEmpty"><Bookmark size={20}/><strong>{l('暂无跟踪项','No tracked records yet')}</strong>
        <a className="deskLink" href="?daily=1">{l('去日报挑选资料','Browse the daily brief')}<ArrowUpRight size={15}/></a></div>}
      {groupPins(data.pins,issues).map(group=>{
        const rows=group.map(pin=>{
        const ref=pinTarget(pin)
        return <article className="deskRow" key={pinKey(pin)}>
          <h4>{archived(pin.title||pin.key||l('未命名跟踪项','Untitled tracking item'))}</h4>
          <p className="deskMeta">{ref?(ref.kind==='entry'?l('资料','Record'):l('猜想','Hypothesis')):l('待核对','Needs verification')}
            {pin.edition && <> · <time title={pin.edition}>{/^\d{4}-\d\d-\d\d/.test(pin.edition)?pin.edition.slice(0,10):pin.edition}</time></>}</p>
          {!ref && <p className="deskNotice">{l('原资料暂不可用。此跟踪项缺少可定位的原期或条目。','Original material is unavailable. This saved item is missing its edition or record reference.')}</p>}
          {ref && <ArchiveDetails ref={ref} archive={issues.get(pin.edition)}/>}
          <div className="deskActions">
            {ref && <a className="deskPrimary" href={ref.href}>{l('回到原文','Open original')}<ArrowUpRight size={14}/></a>}
            {ref && reviewButton(pinWatch(pin))}
            <button type="button" className="deskButton deskQuiet" onClick={()=>togglePin(pin)}>{l('取消跟踪','Untrack')}</button>
          </div>
        </article>
        })
        if(rows.length===1)return rows[0]
        return <details className="deskSameVersion" key={pinKey(group[0])}>
          <summary><strong>{archived(group[0].title||group[0].key)}</strong>
            <span className="deskMeta">{l('同一版本','Same version')} · {group.length} {l('期引用，分别管理','editions with separate controls')}
              {' · '}{l('开启复查的期数','Editions watched')} {group.filter(pin=>enabled.includes(pinWatch(pin))).length}/{group.length}
            </span>
          </summary>
          {rows}
        </details>
      })}
    </section>}
    {panel==='indicators' && <section className="deskSection" data-panel="indicators" aria-label={l('常看指标','Saved indicators')}>
      <header><h3>{l('常看指标','Saved indicators')}</h3><p>{l('本机收藏保留经济体和图表区间。','Local saves keep the economy and chart range.')}</p></header>
      {filter && <button type="button" className="deskPrimary deskFit" aria-pressed={Boolean(currentIndicator)}
        onClick={()=>currentIndicator?removeMetric(filter):saveIndicator(filter)}><Bookmark size={15}/>{currentIndicator?l('移除当前指标','Remove current indicator'):l('收藏当前指标','Save current indicator')}</button>}
      {filter&&currentIndicator&&<p role="status" className="deskMeta">
        {temporary?l('仅本页','This page only'):l('已收藏','Saved')} · {filter.country} · {tr(metrics[filter.metric].label)} · {metricRange(filter,tr)}
      </p>}
      {lastRemoval&&!data.indicators.some(item=>metricKey(item)===metricKey(lastRemoval.item))&&
        <div className="deskNotice deskUndo" role="status"><span>
          {l('已移除 ','Removed ')}{lastRemoval.item.country} · {tr(metrics[lastRemoval.item.metric].label)} · {metricRange(lastRemoval.item,tr)}
        </span><button type="button" className="deskButton" onClick={async()=>{
          await saveIndicator(lastRemoval.item,lastRemoval.watched)
          setLastRemoval(null)
        }}>{l('撤销','Undo')}</button></div>}
      {!data.indicators.length && <p className="deskEmpty">{filter?l('暂无指标收藏。点「收藏当前指标」保存这张图的设置。','No saved indicators yet. Choose Save current indicator to keep this chart setup.'):l('暂无指标收藏。先打开单国趋势图，再点「收藏当前指标」。','No saved indicators yet. Open a single-economy chart and choose Save current indicator.')}</p>}
      {data.indicators.map(item=>{
        const economy=snapshot?.economies.find(e=>e.iso===item.country)
        const card=economy?.cards.find(c=>c.indicator_id===item.metric)
        const latest=card?.latest
        return <article className="deskRow" key={metricKey(item)}>
          <h4>{economy?tr(economy.name):item.country} · {tr(metrics[item.metric].label)}</h4>
          <p className="deskMeta">{metricRange(item,tr)} · {latest?l('最新观测期','Latest observation')+' '+dateLabel(latest.period,latest.frequency):
            tr(card?.unavailable_reason || (snapshot?l('当前批次没有该指标的观测值','No observation for this indicator in the current batch'):l('宏观数据暂不可用','Macro data are temporarily unavailable')))}</p>
          <div className="deskActions">
            <a className="deskPrimary" href={metricHref(item)}>{l('查看指标','Open indicator')}<ArrowUpRight size={14}/></a>
            {reviewButton(metricWatch(item))}
            <button type="button" className="deskButton deskQuiet" onClick={()=>removeMetric(item)}>{l('移除','Remove')}</button>
          </div>
        </article>
      })}
      <header className="deskSectionAfter"><h3>{l('常看经济体','Watched economies')}</h3><p>{l('默认关注五个经济体。星标不会自动收藏指标。','Five economies are watched by default. Stars don’t save indicators.')}</p></header>
      {data.countries.length>0?<div className="deskCountries">{data.countries.map(country=>{
        const name=tr(snapshot?.economies.find(e=>e.iso===country)?.name??country)
        return <div key={country}><a className="deskLink" href={'?'+new URLSearchParams({country})}>{name}</a>
          <button className="deskButton deskQuiet" type="button" onClick={()=>toggleCountry(country)}
            aria-label={l('取消关注 '+name,'Unstar '+name)}>{l('取消关注','Unstar')}</button></div>
      })}</div>:<p className="deskEmpty">{l('可从宏观页面点星标添加。','Star an economy from a macro page to add it here.')}</p>}
    </section>}
    {panel==='research' && <section className="deskSection" aria-label={l('我的研究','My research')}>
      <header><h3>{l('我的研究','My research')}</h3></header>
      <FactorShelf records={factors}/><PolicyShelf/>
      {removed && <div className="deskNotice deskUndo" role="status">
        <span>{l('已移除本机研究记录。','Removed the local study record.')}</span>
        <button type="button" className="deskButton" onClick={()=>{
          editDesk(current=>current.research.some(row=>row.id===removed.id)||findResearch(current.research,removed)?current:{...current,research:[removed,...current.research]})
          setRemoved(null)
        }}>{l('撤销','Undo')}</button>
      </div>}
      {!hasResearch && <div className="deskEmpty"><ChartSpline size={20}/><strong>{l('暂无已保存研究','No saved studies yet')}</strong>
        <a className="deskLink" href="?page=research&guide=1">{l('提出新问题','Ask a question')}<ArrowUpRight size={15}/></a></div>}
      {data.research.map(study=><ResearchRow key={study.id} study={study} snapshot={snapshot} remove={removedStudy=>{
        editDesk(current=>({...current,research:current.research.filter(row=>row.id!==removedStudy.id)}))
        setRemoved(removedStudy)
      }}/>)}
    </section>}
    {panel==='alerts' && <section className="deskSection" aria-label={l('复查提醒','Review reminders')}>
      <header><h3>{l('复查提醒','Review reminders')}</h3></header>
      <ReviewList group={group} onLeave={leave}>
        <ContinueFinding group={group} onLeave={leave}/>
        {!enabled.length && !factors.length && !group.last && <p className="deskEmpty">{l('从跟踪项或收藏指标开启复查。','Enable reviews on a tracked record or saved indicator.')}</p>}
        {!!enabled.length && !watched.length && !factors.length && !checking && !offline && !unknown && <p className="deskEmpty">{l('暂无新的复查提醒。','No new review reminders.')}</p>}
      </ReviewList>
      <div className="deskActions">
        <button type="button" className="deskButton deskFit" disabled={waiting || checking || !enabled.length}
          onClick={()=>{if(needsSnapshot)refresh?.();recheck(n=>n+1)}}><RefreshCw size={15}/>{waiting||checking?l('检查中…','Checking…'):l('检查更新','Check for updates')}</button>
        <label className="deskCheck"><input type="checkbox" checked={showRead} onChange={e=>setShowRead(e.target.checked)}/>
          {l('显示已读','Show read')}</label>
      </div>
      <div aria-live="polite">
        {!!enabled.length&&<>
          <p className="deskMeta">{l('上次成功检查','Last successful check')} · {data.alerts.lastChecked?formatDate(data.alerts.lastChecked):l('尚无完整记录','No complete check yet')}</p>
          {attempt&&(offline||unknown>0)&&<p className="deskMeta">{l('本次尝试','Last attempt')} · {formatDate(attempt)}</p>}
          <p className="deskMeta">{l('下次打开工作台或点击「检查更新」时复查。不会在后台推送。','Checks run when you open the workspace or choose “Check for updates”. No background push.')}</p>
        </>}
        {offline && <p className="deskNotice">{l('部分原档无法读取。请稍后重试。','Some archived material could not be read. Try again later.')}</p>}
        {unavailable&&!waiting&&<p className="deskNotice">{l('未能读取最新指标，保留上次成功检查时间。','Latest observations unavailable. The last successful check is unchanged.')}</p>}
        {!!unknown && <div className="deskNotice">
          {l('待核对','Needs verification')} · {unknown} · {l('更新依据或资料覆盖不足。','Evidence or source coverage is incomplete.')}
          <ul>{data.pins.filter(item=>pending.includes(pinWatch(item))).map(item=><li key={pinWatch(item)}>{archived(item.title||item.key)} · {item.edition.slice(0,10)}</li>)}
            {data.indicators.filter(item=>pending.includes(metricWatch(item))).map(item=><li key={metricWatch(item)}>{item.country} · {tr(metrics[item.metric].label)} · {metricRange(item,tr)}</li>)}</ul>
        </div>}
      </div>
      {snapshot&&<FactorReturn snapshot={snapshot} showRead={showRead}/>}
      {!!enabled.length&&<div className="watchSummary">
        <h4>{l('已开启复查','Watching')} · {enabled.length}</h4>
        {data.pins.filter(pin=>enabled.includes(pinWatch(pin))).map(pin=>{
          const target=pinTarget(pin)
          const issue=issues.get(pin.edition)
          const entry=target?.kind==='entry'?uniqueRecord(issue,target.id):undefined
          const at=entry&&archiveDate(entry)
          const idea=target?.kind==='idea'?issue?.links.find(row=>row.id===target.id):undefined
          return <div key={pinKey(pin)}>
            <strong>{archived(pin.title||pin.key)}</strong>
            <span className="deskMeta">{l('刊期','Edition')} {pin.edition.slice(0,10)}
              {at&&<> · {at.kind==='observation'?l('观察期','Period'):at.kind==='publication'?l('发布','Published'):l('记录','Recorded')} {at.date}</>}
              {pending.includes(pinWatch(pin))&&<> · {l('待核对','Needs verification')}</>}
            </span>
            {target?.kind==='entry'?l('核对同一条资料的修订。新交易日单独列出。','Checks for revisions to this record. New trading days are separate.'):
              target?.kind==='idea'?(idea?.next?archived(idea.next):l('等待按原判据发布的后续评估。','Waiting for a published review under the original criteria.')):
                l('原引用无法定位。','The original reference is unavailable.')}
            {target?.kind==='idea'&&(idea?<details className="deskSub">
              <summary>{l('原判据','Original criteria')}</summary>
              <p>{l('支持','Support')} · {archived(idea.support)}</p>
              <p>{l('削弱','Weaken')} · {archived(idea.weaken)}</p>
            </details>:!checking&&<span className="deskMeta">{l('原判据待核对。','Original criteria need verification.')}</span>)}
          </div>
        })}
        {data.indicators.filter(item=>enabled.includes(metricWatch(item))).map(item=>{
          const saved=data.alerts.baseline[metricWatch(item)]
          const batch=saved?JSON.parse(saved) as string[]:undefined
          return <div key={metricKey(item)}>
            <strong>{item.country} · {tr(metrics[item.metric].label)} · {metricRange(item,tr)}</strong>
            <span className="deskMeta">{batch?<>{l('上次核对','Last verified')} · {batch.join(' · ')}</>:
              l('暂无已核对批次','No verified vintage yet')}
              {pending.includes(metricWatch(item))&&<> · {l('待核对','Needs verification')}</>}
            </span>
            {l('核对来源、最新观测期和版本是否变化。','Checks for a change in source, latest observation period or vintage.')}
          </div>
        })}
        {watched.length>alerts.length&&<p className="deskMeta">{l('已读、已推迟或已关闭的隐藏提醒','Hidden read, snoozed or dismissed reminders')} · {watched.length-alerts.length}</p>}
      </div>}
      {alerts.map(row=><article className="deskRow" key={row.id}>
        <h4>{archived(row.title)}</h4>
        <p className="deskMeta">{row.kind==='entry'?l('原读数修订','Original observation revised'):row.kind==='idea'?l('后续评估','Follow-up review'):
          row.before.split(' · ')[0]===row.after.split(' · ')[0]?l('同一观测期，来源或版本更新','Source or vintage changed for the same period'):l('观测期变化','Observation period changed')} · {formatDate(row.when)}</p>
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
      <LocalTransfer/>
      <header><h3>{l('本机备份','Local backup')}</h3><p>{l('备份包含个人偏好、跟踪引用与研究方案。请妥善保存。','The backup contains personal preferences, tracked references, and study configurations. Store it privately.')} {backupLimit}</p></header>
      <BackupInventory data={data} studies={history?.length}/>
      <FactorBackup/>
      <div className="deskActions">
        <button className="deskPrimary" type="button" onClick={download}><Download size={15}/>{l('导出 JSON','Export JSON')}</button>
        <button className="deskButton" type="button" disabled={confirming} onClick={()=>file.current?.click()}><Upload size={15}/>{l('选择备份','Choose backup')}</button>
        <input ref={file} type="file" accept=".json,application/json" hidden onChange={upload}/>
      </div>
      <p className="deskMeta">{l('不同浏览器或端口的记录相互独立。导入前可预览新增与冲突。工作台 JSON 不含复查开关和提醒状态。旧版判断和多因素研究需单独备份。','Records are separate across browsers and ports. Preview additions and conflicts before restoring. The workspace JSON excludes watch settings and reminder states. Back up legacy judgments and factor histories separately.')}</p>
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
          <button type="button" className="deskPrimary" disabled={!preview.added||confirming} onClick={async()=>{
            setConfirming(true)
            try{
              const result=await restoreBackup(backup,preview)
              if(result.done){
                setRestoration(null)
                setMessage(l('备份已恢复。','Backup restored.'))
              }else if(result.changed){
                setRestoration({backup,preview:result.preview})
                setMessage(l('本机记录刚刚发生变化。请核对新的预检结果。','Local records just changed. Review the updated preview.'))
              }else setMessage(l('无法写入本机存储。现有记录仍可使用。','Local storage could not be written. Existing records are still available.'))
            }catch{
              setMessage(l('无法写入本机存储。现有记录仍可使用。','Local storage could not be written. Existing records are still available.'))
            }finally{setConfirming(false)}
          }}>{l('确认恢复','Restore new items')}</button>
          <button type="button" className="deskButton" disabled={confirming} onClick={()=>{setRestoration(null);setMessage('')}}>{l('取消','Cancel')}</button>
        </div>
      </div>}
    </section>}
  </div>
}
export default Desk
