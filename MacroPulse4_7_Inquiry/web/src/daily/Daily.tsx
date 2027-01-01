import {PendingFindings} from '../workspace/PendingFindings.tsx'
import {SinceReading,readingAnchor} from './SinceReading.tsx'
import { WeeklyLink } from '../workspace/WeeklyReview.tsx'
import { bilingual } from '../shared/messages.ts'
import { useLanguage } from '../shared/Language.tsx'
import { Loading } from '../shared/Loading.tsx'
import { Fragment, useEffect, useImperativeHandle, useMemo, useRef, useState, type Ref } from 'react'
import {
    ArrowRight, ArrowUp, ArrowUpRight, Bookmark, CalendarDays, Check, ChevronDown, ChevronRight,
    Download, FileText, Globe2, Landmark, RotateCcw, Search, UsersRound
} from 'lucide-react'
import type { Metric, Snapshot } from '../shared/model.ts'
import { features } from '../shared/features.ts'
import { Dialog } from '../app/Panels.tsx'
import { DailyChart } from './DailyChart.tsx'
import {
    fields, editionGroups, editionOutcomes, requestedSofr, type EditionOutcome, filterEntries, dailyTarget, dailyHref, archiveCandidates, archiveDate, recentArchiveReadings, policyTarget,
    sofrSeries, fetchEditions, uniqueRecord, type Field, type Issue, type RecordItem, type Pin
} from './dailyModel.ts'
import { dailySections as sections, readDailyView, rememberDailyView, type DailyFilters, type DailyRef, type DailySection } from './dailyContext.ts'
import { DailyTrial } from './DailyTrial.tsx'
import { PublicChanges } from './PublicChanges.tsx'
import { PolicyWatch, topicName } from './PolicyWatch.tsx'
import { EditorialAudit } from './DailyAudit.tsx'
import { DailyReviews, Review, reviewLabel } from './DailyReviews.tsx'
import { usePins } from '../workspace/desk.ts'
import { pinKey, pinTarget } from '../workspace/deskModel.ts'
import './daily.css'

export type ReaderActions={find:()=>void}
type Props={
  onSearchAll?:(query:string)=>void,
  onResearch?:(ref:DailyRef,linkedIdea?:string)=>void,
  actions:Ref<ReaderActions>,
  edition:string, choose:(key:string)=>void, openDesk:()=>void,
  snapshot?:Snapshot,
  economies:{iso:string,name:string}[], visit:(iso:string, metric?:Metric, page?:'overview'|'provenance')=>void,
}
type Save = (key:string,title:string)=>void
const isoByRegion:Record<string,string>={'中国':'CHN','美国':'USA','日本':'JPN','英国':'GBR','德国':'DEU','巴西':'BRA','印度':'IND','南非':'ZAF','韩国':'KOR','墨西哥':'MEX'}

// These are contextual comparisons only. A decision and the subsequent
// observed policy rate, for example, are different series and dates.
function related(item:RecordItem, iso:string):[Metric,string]|null {
  if(item.metric==='policy') return iso==='USA' ? ['policy_rate','联邦基金有效利率'] : ['policy_rate_international','政策利率（BIS）']
  if(item.metric==='jobs') return ['unemployment_rate','失业率']
  if(item.metric==='ppi'||item.metric==='breadth') return ['cpi_inflation','消费价格通胀率']
  if((item.metric==='sofr'||item.metric==='ust') && iso==='USA') return ['policy_rate','联邦基金有效利率']
  return null
}

export function Daily(props:Props) {
  const {tr,zh}=useLanguage()
  const [data,setData]=useState<Issue|null>(null)
  const [error,setError]=useState('')
  const [attempt,retry]=useState(0)
  const {edition,choose}=props
  const query=new URLSearchParams(location.search)
  const missingEdition=query.getAll('edition').length>1 ||
    ((query.has('record')||query.has('idea')) && query.getAll('edition').filter(Boolean).length!==1)
  useEffect(()=>{
    if(missingEdition)return
    const controller=new AbortController()
    async function read(){
      try {
        const response=await fetch('/api/daily?edition='+encodeURIComponent(edition),{signal:controller.signal,cache:'no-store'})
        if(controller.signal.aborted) return
        if(response.status===404) {
          setError(edition?'这期日报不在存档中。':'还没有已发布的本地日报。')
          return
        }
        if(!response.ok) throw Error()
        const issue:Issue=await response.json()
        if(!issue.edition || (edition && edition!==issue.edition) || !Array.isArray(issue.entries))throw Error()
        if(!controller.signal.aborted)setData(issue)
      }catch{
        if(!controller.signal.aborted)setError('暂时无法读取日报存档。请确认本机日报目录可用，再重新加载。')
      }
    }
    void read()
    return ()=>controller.abort()
  },[edition,attempt,missingEdition])
  if(!error&&!missingEdition&&(!data||(edition&&data.edition!==edition)))return <div className="daily" lang={zh?'zh-CN':'en'}>
    <h1>{tr('每日宏观观察')}</h1>
    <Loading kind="article" label={tr('正在读取本地存档…')}/>
    {edition&&<button className="secondary" onClick={()=>choose('')}>{tr('查看最新一期')}</button>}
  </div>
  if(!data||(edition&&data.edition!==edition)||missingEdition) return <div className="daily dailyEmpty" lang={zh?"zh-CN":"en"} role="status">
    <FileText size={32}/><h2>{tr("每日宏观观察")}</h2>{!missingEdition&&<p>{tr(error)}</p>}
    {error&&edition&&<code>{edition} · {query.get('record')??query.get('idea')}</code>}
    {missingEdition&&<p role="alert">{zh?'请指定唯一的原始期号。':'Specify one original edition.'}</p>}
    {error && <button className="secondary" onClick={()=>{setError('');retry(n=>n+1)}}>{tr("重新加载")}</button>}
    {(edition||missingEdition) && <button className="secondary" onClick={()=>choose('')}>{tr("查看最新一期")}</button>}
  </div>
  return <Reader key={data.edition} {...props} data={data}/>
}

function SaveButton({active,onClick,label,checking}:{active:boolean,onClick:()=>void,label?:string,checking?:boolean}){
  const {tr}=useLanguage()
  return <button className="save" aria-pressed={active} disabled={checking} onClick={onClick}>
    <Bookmark size={15} fill={active?'currentColor':'none'}/>{label??tr(active?'已跟踪':'加入跟踪')}
  </button>
}

function RecordTracking({entry,issue,pins,toggle}:{entry:RecordItem,issue:Issue,pins:Pin[],toggle:Save}){
  const {tr,zh}=useLanguage()
  const key='entry/'+entry.id
  const active=pins.some(p=>p.key===key&&p.edition===issue.edition)
  const version=uniqueRecord(issue,entry.id)?.version
  const candidates=useMemo(()=>!active&&version?pins.filter(p=>
    p.key===key&&p.edition!==issue.edition&&pinTarget(p)?.kind==='entry').map(p=>p.edition):[],
    [active,version,pins,key,issue.edition])
  const [resolved,setResolved]=useState<{ids:string[],matches:string[]}>()
  useEffect(()=>{
    if(!candidates.length)return
    const controller=new AbortController()
    fetchEditions(candidates,controller.signal).then(archives=>{
      if(controller.signal.aborted)return
      const matches=candidates.filter(id=>uniqueRecord(archives.get(id),entry.id)?.version===version)
      setResolved({ids:candidates,matches})
    })
    return ()=>controller.abort()
  },[candidates,entry.id,version])
  const checking=candidates.length>0&&resolved?.ids!==candidates
  const matches=resolved?.ids===candidates?resolved.matches:[]
  const match=matches[0]
  return <>
    <div className="between">
      <small>{tr(entry.region)} · {tr(entry.topic)} · {tr(entry.org)}</small>
      <SaveButton active={active} onClick={()=>toggle(key,entry.title)} checking={checking}
        label={checking?(zh?'核对原刊…':'Checking…'):match?(zh?'另存本期引用':'Save this edition too'):undefined}/>
    </div>
    {match&&<div className="sameVersion">
      <span>{zh?'已在 '+match.slice(0,10)+' 这一期跟踪同一版本。':'Already tracking this version in the '+match.slice(0,10)+' edition.'}
        {matches.length>1&&<> {zh?'已核实跟踪期数':'Verified editions tracked'} · {matches.length}</>}</span>
      <a href={dailyHref(match,'entry',entry.id)}>{zh?'查看原刊':'View saved edition'} <ArrowUpRight size={14}/></a>
    </div>}
  </>
}

function ReadingSource({entry}:{entry:RecordItem}){
  const {tr,zh}=useLanguage()
  const {date,kind}=archiveDate(entry)
  const label=kind==='publication'?(zh?'发布':'Published'):kind==='observation'?(zh?'观察期':'Period'):(zh?'记录':'Recorded')
  return <span className="dailyReadingSource">{tr(entry.org)} <b>·</b> <time dateTime={date}>{label} {date}</time>
    {entry.stale&&<><b>·</b>{zh?'沿用存档':'Retained'}</>}</span>
}

function QuietEdition({issue:d,complete,inspect,show}:{issue:Issue,complete:boolean,inspect:(entry:RecordItem)=>void,show:(section:DailySection)=>void}){
  const {zh,tr}=useLanguage()
  const normal=d.sources.filter(s=>s.status==='正常').length
  const checked=complete||d.baseline&&d.sources.length>0&&normal===d.sources.length
  const retained=d.entries.filter(e=>e.stale).length
  const hasUpdates=d.new_count>0||d.revised_count>0
  const state=d.failed?'failed':!d.entries.length?'empty':!checked?'unverified':d.baseline?'baseline':hasUpdates?'unselected':'quiet'
  const messages={
    failed:['最近一次更新未完成','The latest update did not complete','当前保留上次成功归档。','The last successful archive is still available.'],
    empty:['本期没有可展示的资料','No records available for this edition','可查看本期来源状态，或切换到有资料的历史期次。','Check source status or select an earlier edition with records.'],
    unverified:['部分来源仍待核对','Source checks are incomplete','“—”表示暂时无法确认新增或修订数。点击来源查看原因。','A dash means the count is unknown. Check source details below.'],
    unselected:['本期没有入选的重点变化','No developments selected for this edition','有资料更新或修订，可在全部资料中查看。','Updates or revisions are available in all records.'],
    baseline:['首期数据概览','Initial readings','首期资料留作后续比较的基准。','This edition sets the baseline for future comparisons.'],
    quiet:['本期没有新增或修订','No new releases or revisions',retained?`本次取回 ${d.entries.length-retained} 条资料，另有 ${retained} 条沿用存档。`:d.lead,
      retained?`Fetched ${d.entries.length-retained} records and retained ${retained} from the archive.`:'Earlier questions remain open.'],
  }
  const message=messages[state]
  const readings=recentArchiveReadings(d.entries)
  const documents=readings.length?[]:archiveCandidates(d.entries).slice(0,3)
  return <section className="dailyQuiet" data-state={state} aria-label={zh?'本期更新与近期留档':'Edition update and recent archive'}>
    <div className="dailyQuietLead">
      <div className="dailyQuietMessage">
        <p className="dailyQuietDate"><span/>{d.status.startsWith('来源补核')?(zh?'来源补核':'Recheck'):(zh?'本期':'Edition')} · {tr('上海时间')} <time>{d.stamp}</time></p>
        <h2>{message[zh?0:1]}</h2><p>{message[zh?2:3]}</p>
      </div>
      <button className="dailyQuietCoverage" onClick={()=>show('来源与覆盖')}>
        {d.failed?(zh?'查看归档来源':'Archived sources'):
          (zh?'来源正常':'Sources available')+' '+normal+'/'+d.sources.length}<ArrowRight size={15}/>
      </button>
    </div>
    {(readings.length>0||documents.length>0)&&<div className="dailyReadings">
      <div className="dailyReadingsHead">
        <h3>{readings.length?(zh?'近期数据 · 已归档':'Recent archived readings'):(zh?'近期资料 · 已归档':'Recent archived records')}</h3>
        <button onClick={()=>show('全部资料')}>{zh?`全部 ${d.entries.length} 条资料`:`All ${d.entries.length} records`}<ArrowRight size={15}/></button>
      </div>
      <div className="dailyReadingGrid">
        {readings.map(({entry,quantity,zh:name,en:english})=>{
          const release=entry.metric==='wages'
          const year=entry.values?.year_now
          const label=(zh?name:english)+(release&&Number.isInteger(year)?(zh?` · ${year} 年`:` · ${year}`):'')
          return <button className="dailyReading" key={entry.id} onClick={()=>inspect(entry)}>
            <span className="dailyReadingName">{label}</span><ArrowUpRight size={16} aria-hidden="true"/>
            <strong>{tr(quantity)}</strong>
            <ReadingSource entry={entry}/>
          </button>
        })}
        {documents.map(entry=><button className="dailyReading dailyReadingDocument" key={entry.id} onClick={()=>inspect(entry)}>
          <span className="dailyReadingName">{tr(entry.title)}</span><ArrowUpRight size={16} aria-hidden="true"/>
          <ReadingSource entry={entry}/>
        </button>)}
      </div>
    </div>}
  </section>
}

function Reader({data:d,choose,visit,economies,actions,onResearch,openDesk,onSearchAll,snapshot}:Props & {data:Issue}){
  const {tr,zh}=useLanguage()
  const [pendingReturn]=useState(()=>history.state?.dailyReview?.edition===d.edition?history.state.dailyReview:null)
  const [readFrom]=useState(()=>pendingReturn?pendingReturn.readFrom:readingAnchor())
  const [restored]=useState<ReturnType<typeof readDailyView>>(()=>pendingReturn?.view??readDailyView(new URLSearchParams(location.search),d))
  useEffect(()=>{
    if(!pendingReturn)return
    const id=requestAnimationFrame(()=>{
      const link=Array.from(document.querySelectorAll<HTMLElement>('.pendingFindings a[data-finding]'))
        .find(a=>a.dataset.finding===pendingReturn.finding)
      window.scrollTo({top:pendingReturn.scroll,behavior:'instant'})
      ;(link??document.querySelector<HTMLElement>('.dailyTabs button[aria-pressed=true]'))?.focus({preventScroll:true})
      history.replaceState({...history.state,dailyReview:undefined},'')
    })
    return ()=>cancelAnimationFrame(id)
  },[pendingReturn])
  const [fromSearch]=useState(()=>requestedSofr(new URLSearchParams(location.search)))
  const [fromPolicy]=useState(()=>{
    const p=new URLSearchParams(location.search)
    return d.policy&&location.hash.split('/')[0]==='#policy-watch'&&!p.has('record')&&!p.has('idea')&&!p.has('series')
  })
  const [policyTopic,setPolicyTopic]=useState(()=>{
    if(restored?.policyTopic)return restored.policyTopic
    const id=location.hash.split('/')[1]
    return fromPolicy&&(id==='all'||d.policy?.topics?.some(t=>t.id===id))?id:''
  })
  const [section,setSection]=useState<DailySection>(restored?.section??(fromPolicy?'政策观察':fromSearch?'全部资料':d.links.length?'关联与猜想':d.entries.length?'全部资料':'来源与覆盖'))
  const [outcome,setOutcome]=useState<EditionOutcome|undefined>(restored?.outcome)
  const [onlyMissing,limitSources]=useState(!!pendingReturn?.onlyMissing)
  const groups=useMemo(()=>editionGroups(d),[d])
  const [signal,setSignal]=useState(pendingReturn?.signal??!d.major.length)
  const [target,setTarget]=useState(()=>dailyTarget(new URLSearchParams(location.search),d))
  const selected=target.entry
  const [expanded,expand]=useState(target.idea?.id ?? restored?.expanded ?? (selected||target.error?'':d.links[0]?.id))
  const openedIdea=useRef<HTMLButtonElement>(null)
  const returnedRecord=useRef(restored&&selected?.id)
  const selectedRow=useRef<HTMLButtonElement>(null)
  const returnFocus=useRef(false)
  const content=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    if(fromPolicy)content.current?.scrollIntoView({block:'start'})
  },[fromPolicy])
  useEffect(()=>{
    const url=new URL(location.href)
    if(section==='政策观察'&&!selected)url.hash='policy-watch'+(policyTopic?'/'+policyTopic:'')
    else if(url.hash.split('/')[0]==='#policy-watch')url.hash=''
    if(url.href!==location.href)history.replaceState(history.state,'',url)
  },[section,selected,policyTopic])
  useEffect(()=>{
    if(restored&&selected&&returnedRecord.current===selected.id){
      const anchor=selectedRow.current??content.current
      anchor?.scrollIntoView({block:'center'})
    }
  },[restored,selected])
  useEffect(()=>{
    if(selected||!returnFocus.current)return
    returnFocus.current=false
    const row=selectedRow.current
    const anchor=row??content.current?.querySelector<HTMLButtonElement>('.dailyTabs [aria-pressed=true]')
    const top=restored?.rowTop
    // Reapply the original screen position only when the row still fits above the mobile navigation.
    const bottomInset=parseFloat(getComputedStyle(document.documentElement).scrollPaddingBottom)||0
    if(row && top!==undefined && top+row.offsetHeight<=innerHeight-bottomInset){
      window.scrollBy(0,row.getBoundingClientRect().top-top)
    }else anchor?.scrollIntoView({block:'center'})
    anchor?.focus({preventScroll:true})
    returnedRecord.current=undefined
  },[selected,restored])
  useEffect(()=>{
    if(target.idea){
      openedIdea.current?.focus({preventScroll:true})
      openedIdea.current?.scrollIntoView({block:'center'})
    }
  },[target])
  function locate(kind?:'idea'|'entry',id?:string){
    const url=new URL(location.href)
    const params=url.searchParams
    const switchTarget=!!id && (params.has('record')||params.has('idea'))
    params.delete('record')
    params.delete('idea')
    params.delete('linkedIdea')
    params.delete('series')
    params.set('edition',d.edition)
    if(kind&&id)params.set(kind==='idea'?'idea':'record',id)
    if(url.href!==location.href){
      if(switchTarget)history.pushState(history.state,'',url)
      else history.replaceState(history.state,'',url)
    }
    setTarget(dailyTarget(params,d))
  }
  function inspect(entry:RecordItem){locate('entry',entry.id)}
  function closeRecord(){
    returnFocus.current=!!returnedRecord.current
    locate()
  }
  function openIdea(id:string){
    setSection('关联与猜想')
    expand(id)
    locate('idea',id)
  }
  function explore(iso:string,metric?:Metric,page:'overview'|'provenance'='overview'){
    if(!selected)return
    rememberDailyView({edition:d.edition,kind:'entry',id:selected.id},currentView())
    visit(iso,metric,page)
  }
  const {pins,temporary,toggle:save}=usePins()
  const byId=new Map(d.entries.map(e=>[e.id,e]))
  function lookup(ids:string[]){return ids.flatMap(id=>byId.has(id)?[byId.get(id)!]:[])}
  const featured=lookup(signal?d.signals:d.major)
  const changes=[...groups.buckets.revised,...groups.buckets.new]
  const focus=lookup([...d.major,...d.signals]).find(r=>changes.includes(r))??changes[0]??
    (d.baseline?lookup([...d.major,...d.signals])[0]:undefined)
  const quiet=!focus&&!d.baseline
  const revision=(item:RecordItem)=>item.metrics.flatMap(([k,v])=>{
    const old=d.before?.[item.id]?.find(([label])=>label===k)?.[1]
    return old&&old!==v?[tr(k)+' '+old+' → '+v]:[]
  }).join(' · ')
  const delta=focus&&revision(focus)
  const graph=focus&&['wages','breadth','sofr'].includes(focus.metric)?focus:undefined
  const change=d.timelines?.find(t=>t.reviews.length>1&&t.reviews.at(-1)?.edition===d.edition)
  const {missing}=groups
  const issuePins=pins.filter(p=>p.edition===d.edition)
  const keys=new Set(issuePins.map(p=>p.key))
  const toggle:Save=(key,title)=>save({key,title,edition:d.edition})
  const activeTrack=d.timelines?.find(t=>t.id===expanded&&t.editions.includes(d.edition))
  const linked=selected?d.links.filter(i=>i.evidence.includes(selected.id)):[]
  const input=useRef<HTMLInputElement>(null)
  function show(section:DailySection,focus:'tab'|'search'|'series'='tab'){
    if(selected) returnedRecord.current=undefined
    if(selected || target.idea || target.error) locate()
    setSection(section)
    // Wait for the new list to mount before measuring the available scroll range.
    requestAnimationFrame(()=>{
      const button=content.current?.querySelector<HTMLButtonElement>('.dailyTabs [aria-pressed=true]')
      const target=focus==='series'?content.current?.querySelector<HTMLButtonElement>('.librarySeries'):
        focus==='search'?input.current:button
      target?.focus({preventScroll:true})
      content.current?.scrollIntoView({block:'start'})
      if(focus==='series')target?.scrollIntoView({block:'nearest'})
    })
  }
  useImperativeHandle(actions,()=>({find:()=>show('全部资料','search')}))
  const [text,search]=useState(restored?.text??(fromSearch?'SOFR':''))
  const [filters,filter]=useState<DailyFilters>(restored?.filters??{})
  const [series,setSeries]=useState(restored?.series??(fromSearch?'open':undefined))
  const [policyWindow,setPolicyWindow]=useState(restored?.policyWindow??'')
  const [policyBank,setPolicyBank]=useState(restored?.policyBank??'')
  function pickTopic(id:string){
    setPolicyTopic(id)
    setPolicyBank('')
  }
  function policyLink(record:string,ideas:string[]){
    const match=policyTarget(d.policy,record,ideas)
    if(!match)return null
    const destinations=match.topics??[undefined]
    return <div className="policyActions">{destinations.map(t=><button key={t?.id??'all'} className="policyJump" onClick={()=>{
      setPolicyTopic(t?.id??'all')
      setPolicyBank(match.decision??'')
      setPolicyWindow(match.window??'')
      show('政策观察')
    }}>{t?topicName(t,zh):zh?'查看相关政策':'View related policies'}<ArrowRight size={14}/></button>)}</div>
  }
  useEffect(()=>{
    if(!fromSearch||text==='SOFR'&&series&&section==='全部资料'&&!outcome&&!Object.values(filters).some(Boolean))return
    const url=new URL(location.href)
    if(!url.searchParams.has('series'))return
    url.searchParams.delete('series')
    history.replaceState(history.state,'',url)
  },[fromSearch,text,series,section,outcome,filters])
  function currentView(){
    return {section,text,filters,expanded,series,outcome,policyWindow,policyBank,policyTopic,rowTop:selectedRow.current?.getBoundingClientRect().top}
  }
  function research(kind:DailyRef['kind'],id:string,linkedIdea?:string){
    const ref={edition:d.edition,kind,id}
    rememberDailyView(ref,currentView())
    onResearch?.(ref,linkedIdea)
  }
  const filterOptions=useMemo(()=>(Object.keys(fields) as Field[]).map(key=>{
    const options=[...new Set(d.entries.map(e=>e[key]).filter(Boolean))].sort()
    if(key==='day')options.reverse()
    return {key,options}
  }),[d.entries])
  const hasFilters=!!outcome||Object.values(filters).some(Boolean)
  const filtered=!!text.trim()||hasFilters
  const scoped=outcome?groups.buckets[outcome]:d.entries
  const matches=useMemo(()=>filterEntries(scoped,text,filters,bilingual),[scoped,text,filters])
  const splitSearch=!matches.length&&!!text.trim()&&hasFilters
  const textOnly=splitSearch?filterEntries(d.entries,text,{},bilingual).length:0
  const filtersOnly=splitSearch?filterEntries(scoped,'',filters).length:0
  function reset(keep?:'text'|'filters'){
    if(keep!=='filters'){filter({});setOutcome(undefined)}
    if(keep!=='text')search('')
    if(!keep)setSeries(undefined)
    input.current?.focus()
  }
  // Offer the shortcut only when the ordinary query resolves exactly to the
  // complete set of verified readings in this edition. Never replace a search.
  const verifiedSeries=useMemo(()=>{
    const source=d.sources.find(s=>s.key==='nyfed')
    if(d.failed||source?.status!=='正常')return
    const rows=filterEntries(d.entries,'SOFR',{},bilingual)
    if(rows.length!==source.count||rows.some(r=>!r.urls?.length||r.stale))return
    const group=sofrSeries(rows)
    if(group?.entries.length===rows.length)return group
  },[d])
  const shortcutCount=verifiedSeries?.entries.length
  useEffect(()=>{
    if(!fromSearch)return
    const id=requestAnimationFrame(()=>{
      const target=content.current?.querySelector<HTMLButtonElement>('.librarySeries')??input.current
      target?.focus({preventScroll:true})
      content.current?.scrollIntoView({block:'start'})
    })
    return ()=>cancelAnimationFrame(id)
  },[fromSearch])
  const shortcut=!filtered&&verifiedSeries&&<button className="dailySeriesShortcut" onClick={()=>{
    search('SOFR')
    setSeries('open')
    show('全部资料','series')
  }}>
    <strong>{zh?'美国 SOFR':'US SOFR'}</strong>
    <span>{zh?'查看 '+shortcutCount+' 个交易日':'View '+shortcutCount+' trading days'}
      <small>{verifiedSeries.entries.at(-1)?.period} – {verifiedSeries.latest.period}</small></span>
    <ArrowRight size={15} aria-hidden="true"/>
  </button>
  const sofr=useMemo(()=>sofrSeries(matches),[matches])
  const grouped=series&&sofr
  const visible=grouped?[...(series==='open'?grouped.entries:[]),...matches.filter(e=>!grouped.amounts.has(e))]:matches
  const counts:Partial<Record<DailySection,number>>={
    '关联与猜想':d.links.length,'政策观察':d.policy?.topics?.length,'跟踪':issuePins.length,'来源与覆盖':d.sources.length,
  }
  const selectedCountry=selected && economies.find(e=>e.iso===isoByRegion[selected.region])
  const context=selected && selectedCountry && related(selected,selectedCountry.iso)
  const [date,time]=d.stamp.split(' ')
  return <div className="daily" lang={zh?"zh-CN":"en"}>
    <div className="countryBar between">
      <h1>{tr("每日宏观观察")}</h1>
      <div className="actions">
        <label className="issuePicker secondary">
          <CalendarDays size={16}/>
          <select aria-label={tr("选择日报期次（上海时间）")} value={d.edition} onChange={e=>choose(e.target.value)}>
            {d.history.map(item=><option key={item.file} value={item.file.slice(0,-5)}>{tr(item.label)}</option>)}
          </select><ChevronDown size={15}/>
        </label>
        <a className="secondary" aria-label={tr("下载本期离线版")} download href={'/api/daily/download?edition='+encodeURIComponent(d.edition)}>
          <Download size={16}/><span>{zh?"下载本期":"Download (ZH)"}</span>
        </a>
      </div>
    </div>
    {target.error && <p role="alert" className="notice">
      {target.error==='invalid'?(zh?'需指定一期和唯一一条资料或猜想。':'Specify one edition and one entry or question.'):(zh?'原条缺失或编号不唯一。':'The original is missing or its ID is ambiguous.')}
      <button onClick={()=>location.reload()}>{tr("重新加载")}</button>
    </p>}
    {!quiet && d.failed && <p className="notice">{tr("最近一次更新未完成，以下保留上次成功的存档。")}</p>}
    {d.edition!==d.latest && <p className="notice between">{tr("正在阅读历史存档")}<button onClick={()=>choose('')}>{tr("查看最新一期")}<ArrowRight size={14}/></button></p>}
    {missing.length>0 && <p className="notice">{tr("资料缺口")} · {missing.map(s=>tr(s.name)).join(zh?'、':', ')} <button onClick={()=>show('来源与覆盖')}>{tr("查看来源")}</button></p>}
    <div className="editionOutcomes" role="group" aria-label={zh?'按本期变化查看':'Browse this edition by status'}>
      {(Object.keys(editionOutcomes) as EditionOutcome[]).map(key=>{
        const n=groups.buckets[key].length
        if(!n&&key!=='new'&&key!=='revised'&&key!=='repeated')return null
        const unknown=!n&&!groups.complete&&(key==='new'||key==='revised')
        return <button key={key} type="button" disabled={!n} data-outcome={key}
          aria-pressed={section==='全部资料'&&outcome===key} onClick={()=>{
            filter({});search('');setSeries(undefined);setOutcome(outcome===key&&section==='全部资料'?undefined:key)
            show('全部资料')
          }}>{editionOutcomes[key][zh?0:1]} <b>{unknown?'—':n}</b></button>
      })}
      <button data-outcome="sources" type="button" disabled={!missing.length} aria-pressed={onlyMissing&&section==='来源与覆盖'}
        onClick={()=>{limitSources(true);show('来源与覆盖')}}>{zh?'来源异常':'Source gaps'} <b>{d.sources.length&&!d.failed?missing.length:'—'}</b></button>
    </div>
    {quiet?<QuietEdition issue={d} complete={groups.complete} inspect={inspect} show={show}/>:<div className="charts">
      <section className="lead bulletin">
        <div className="period"><span/>{features.C&&d.edition!==d.latest?(zh?'执行摘要':'Executive summary'):tr("本期要点")}<b>·</b>{tr("上海时间")} {date} {time}</div>
        <h2>{tr((!d.baseline&&focus?focus.fact:d.lead)||'本期没有新的重点变化。')}</h2>
        {focus&&<><small>{tr(focus.badge)} · {zh?'观测':'Observed'} {focus.period||focus.day}
          {focus.published&&' · '+(zh?'发布 ':'Published ')+focus.published} · {zh?'采集':'Collected'} {d.made}</small>
          {delta&&<p>{delta}</p>}
          <p>{tr(focus.why)}</p></>}
        {focus&&<details className="dailyFocus"><summary>{zh?'对照与其他解释':'Comparison and alternatives'}</summary>
          <button onClick={()=>inspect(focus)}>{tr("资料详情")} <ChevronRight size={13}/></button>
          <button onClick={()=>inspect(focus)}>{tr(focus.caveat)} <ChevronRight size={13}/></button>
          {!d.baseline&&d.lead!==focus.fact&&<p>{tr(d.lead)}</p>}
        </details>}
        {graph && <div className="featureGraph"><DailyChart item={graph}/>
          <button onClick={()=>inspect(graph)}>{tr(graph.org)} · {graph.day} <ChevronRight size={14}/></button>
        </div>}
        <div className="dailyFocus">
          {change&&<button onClick={()=>show('跟踪')}><b>{zh?'上次关注':'Follow-up'}</b>{tr(change.relation)} · {reviewLabel(change.reviews.at(-1)!.state,zh)}</button>}
          {focus&&<button onClick={()=>inspect(focus)}><b>{zh?'下一次看':'Next check'}</b>{tr(focus.next)} <ChevronRight size={13}/></button>}
        </div>
        <div className="leadFoot between">
          <span>{d.baseline && !d.status.includes('首期')?tr('首期基线 · '):''}{tr(d.status)}</span>
          <button onClick={()=>show('来源与覆盖')}>{tr("来源正常")} {d.sources.length-missing.length}/{d.sources.length}<ArrowRight size={14}/></button>
        </div>
      </section>
      <section className="gridTable dailyNews" aria-label={tr("本期动态")}>
        <div className="newsToggle">
          <button aria-pressed={!signal} onClick={()=>setSignal(false)}>{tr("重大变化")} <small>{d.major.length}</small></button>
          <button aria-pressed={signal} onClick={()=>setSignal(true)}>{tr("小信号")} <small>{d.signals.length}</small></button>
        </div>
        <div className="features">{featured.length?featured.map(item=>{
          const Icon=item.metric==='wages'?UsersRound:item.metric==='policy'?Landmark:Globe2
          return <button key={item.id} className="story" onClick={()=>inspect(item)}>
            <span className={'symbol '+item.metric}><Icon size={17}/></span>
            <span><small>{tr(item.region)} · {item.day}{tr(item.stale?' · 沿用上期':'')}</small><strong>{tr(item.title)}</strong></span>
            <ChevronRight size={15}/>
          </button>
        }):<p className="quiet">{tr("本期没有入选的资料。")}</p>}</div>
        <button className="newsAll" onClick={()=>show('全部资料')}>{tr("查看全部")} {d.entries.length} {tr("条资料")}<ArrowRight size={15}/></button>
      </section>
    </div>}
    {features.C&&d.edition===d.latest&&<>
      <SinceReading last={readFrom} issue={d} invalid={!!target.error}/>
      <PendingFindings snapshot={snapshot} onLeave={finding=>{
        history.replaceState({...history.state,dailyReview:{readFrom,edition:d.edition,view:currentView(),finding,signal,onlyMissing,scroll:scrollY}},'')
      }}/>
      <PublicChanges snapshot={snapshot}/>
    </>}
    {!!d.policy?.changes.length&&<button className="policyJump" onClick={()=>{pickTopic('all');show('政策观察')}}>
      {zh?'政策新增或修订':'New or revised policies'} · {d.policy.changes.length}<ArrowRight size={14}/>
    </button>}
    <div className="dailyContent" ref={content}>
      <div className="dailySectionNav">
        <div className="dailyTabs" role="group" aria-label={tr("日报栏目")}>
          {sections.map(s=>s==='政策观察'&&!d.policy?null:
            <button key={s} aria-pressed={section===s} onClick={()=>show(s)}>{s==='政策观察'&&!zh?'Policy watch':tr(s)}{counts[s]!=null&&<span>{counts[s]}</span>}</button>)}
        </div>
        {section!=='全部资料'&&shortcut}
      </div>
      {temporary && <p className="notice">{tr("浏览器限制本地存储，本次跟踪只能在当前页面保留。")} <button onClick={openDesk}>{zh?'去工作台导出':'Export in workspace'}</button></p>}
      {section==='政策观察'&&d.policy&&<PolicyWatch issue={d} watch={d.policy} records={byId}
        topicId={policyTopic} onTopic={pickTopic}
        windowId={policyWindow} bankId={policyBank} onWindow={setPolicyWindow} onBank={setPolicyBank}
        inspect={inspect} openIdea={openIdea} selectedId={selected?.id??returnedRecord.current} selectedRow={selectedRow}/>}
      {section==='关联与猜想' && <div className="ideas">
        {!d.links.length && <p className="quiet">{tr("本期没有足够证据提出新的关联猜想。")}</p>}
        {d.links.map((idea,index)=><article key={idea.id} className="gridTable idea">
          <h3><button aria-expanded={expanded===idea.id} ref={target.idea===idea?openedIdea:undefined}
            onClick={()=>{if(expanded===idea.id){expand('');locate()}else openIdea(idea.id)}}>
            <span className="indexNo">{String(index+1).padStart(2,'0')}</span>{tr(idea.title)}
            <small className={['资料不足','待复核','已过期'].includes(idea.state)?'needsReview':undefined}>{reviewLabel(idea.state,zh)}</small><ChevronDown size={17}/>
          </button></h3>
          {expanded===idea.id && <div className="ideaBody">
            <div className="evidence">
              <small>{d.edition} · {idea.id}</small>
              <div className="between"><h4>{tr("已经观察到")}</h4><SaveButton active={keys.has('idea/'+idea.id)} onClick={()=>toggle('idea/'+idea.id,idea.title)}/></div>
              {onResearch && <button className="researchDaily" onClick={()=>{
                locate('idea',idea.id)
                research('idea',idea.id)
              }}>{zh?'研究这个问题':'Research this question'}<ArrowRight size={15}/></button>}
              {lookup(idea.evidence).map(e=><button key={e.id} onClick={()=>inspect(e)}>
                <span>{tr(e.org)} · {e.day}<ChevronRight size={14}/></span>{tr(e.fact)}
              </button>)}
              {policyLink('',[idea.id])}
            </div>
            <div className="interpret">
              <h4>{tr("待验证的猜想")}{idea.relation && ' · '+tr(idea.relation)}</h4>
              <p>{tr(idea.hypothesis)}</p>
              <h4>{tr("另一种解释")}</h4><p>{tr(idea.alternative)}</p>
              <div className="conditions">
                <div><h4>{tr("什么会支持")}</h4><p>{tr(idea.support)}</p></div>
                <div><h4>{tr("什么会削弱")}</h4><p>{tr(idea.weaken)}</p></div>
              </div>
              <p className="nextCheck"><strong>{tr("下一次看")}</strong>{tr(idea.next)}</p>
              {activeTrack && <Review track={activeTrack} review={activeTrack.reviews.at(-1)!} compact/>}
              {!activeTrack && idea.update && <p className="progressNote">{tr(idea.update)}</p>}
            </div>
          </div>}
        </article>)}
      </div>}
      {section==='全部资料' && <section className="gridTable library" aria-label={tr("全部资料")}
        onKeyDown={event=>{
          if(event.nativeEvent.isComposing || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey)return
          const row=event.target
          if(!(row instanceof HTMLElement))return
          const searching=row===input.current
          if(!searching && !row.matches('.libraryRow,.librarySeries'))return
          if(event.key==='Enter' && event.repeat){
            event.preventDefault()
            return
          }
          if(event.key!=='ArrowDown' && event.key!=='ArrowUp' && !(searching && event.key==='Enter'))return
          if(!matches.length)return
          event.preventDefault()
          const rows=[...event.currentTarget.querySelectorAll<HTMLElement>('.libraryRow,.librarySeries')]
          const index=searching?-1:rows.indexOf(row)
          const next=index+(event.key==='ArrowUp'?-1:1)
          if(next<0){
            input.current?.focus()
          }else if(rows[next]){
            rows[next].focus({preventScroll:true})
            rows[next].scrollIntoView({block:'nearest'})
          }
        }}>
        <div className="libraryFilters">
          <label><Search size={16}/><input ref={input} type="search" aria-label={tr("搜索日报资料")}
            placeholder={zh?'搜本期，如「美国 SOFR」':'Search this edition'} value={text} onChange={e=>search(e.target.value)}/></label>
          {filterOptions.map(({key:k,options})=><select key={k} data-filtered={!!filters[k]}
            aria-label={tr(fields[k])} value={filters[k]||''} onChange={e=>filter({...filters,[k]:e.target.value})}>
              <option value="">{tr("全部"+fields[k])}</option>
              {options.map(v=><option key={v} value={v}>{tr(v)}</option>)}
          </select>)}
        </div>
        <div className="between libraryCount">
          <span role="status">{zh?'本期':'This edition'}{outcome?' · '+editionOutcomes[outcome][zh?0:1]:''}　<strong>{matches.length}</strong>{filtered?' / '+d.entries.length:''} {tr("条资料")}</span>
          {filtered && <button onClick={()=>reset()}><RotateCcw size={14}/>{tr("清空筛选")}</button>}
        </div>
        {text.trim().toUpperCase()==='SOFR'&&!shortcutCount&&<p className="notice" role="status">{zh?'本期无法核实完整的 SOFR 序列。仅列出可查的相关资料。':'This edition has no verified complete SOFR series. Only matching records are shown.'}</p>}
        {sofr&&<div className="libraryView" role="group" aria-label={zh?'资料显示方式':'Record display'}>
          <button aria-pressed={!series} onClick={()=>setSeries(undefined)}>{zh?'逐条':'Individual records'}</button>
          <button aria-pressed={!!series} onClick={()=>setSeries(series??'closed')}>{zh?'按系列':'By series'}</button>
          {shortcut}
        </div>}
        {grouped&&<button className="librarySeries" aria-expanded={series==='open'} onClick={()=>setSeries(series==='open'?'closed':'open')}>
          <span><strong>{zh?'美国 SOFR':'US SOFR'} · {grouped.amounts.get(grouped.latest)}</strong>
            {grouped.change&&<span>{zh?'利率变化 ':'Rate change '}{tr(grouped.change)}</span>}
            <ReadingSource entry={grouped.latest}/>
            <small>{grouped.entries.at(-1)?.period} – {grouped.latest.period}</small>
          </span>
          <strong>{grouped.entries.length} {zh?'条':'records'}</strong><ChevronDown size={16} aria-hidden="true"/>
        </button>}
        {visible.map((e,index)=><Fragment key={e.id}>
          <button className="libraryRow" aria-haspopup="dialog"
            ref={(selected?.id??returnedRecord.current)===e.id?selectedRow:undefined} onClick={()=>inspect(e)}>
            <time dateTime={grouped?.amounts.has(e)?e.period:e.day}>{grouped?.amounts.has(e)?e.period:e.day}</time><span>{tr(e.org)}</span>
            <strong>{grouped?.amounts.has(e)?'SOFR · '+grouped.amounts.get(e):tr(e.title)}<small>{tr(e.region)} · {tr(e.topic)}</small></strong>
            <small>{e.stale?tr('沿用上期'):
              e.metric==='sofr'&&e.badge==='新增'?(zh?'新交易日':'New trading day'):
              e.metric==='sofr'&&e.badge==='修订'?(zh?'旧读数修订':'Revised reading'):
              e.provisional?(zh?'初值待更新':'Provisional'):tr(e.badge)}</small><ChevronRight size={16}/>
          </button>
          {visible.length>10 && ((index+1)%20===0 || index+1===visible.length) &&
            <div className="between libraryProgress">
              <span>{index+1} / {visible.length}</span>
              <button onClick={()=>show('全部资料','search')}><ArrowUp size={15}/>{zh?'回到筛选':'Back to filters'}</button>
            </div>}
        </Fragment>)}
        {!matches.length && <div className="libraryEmpty">
          <p>{tr("没有符合条件的资料，请更换关键词或清空筛选。")}</p>
          {textOnly>0&&<button onClick={()=>reset('text')}>{zh?'仅用关键词':'Keep keywords only'} · {textOnly}</button>}
          {filtersOnly>0&&<button onClick={()=>reset('filters')}>{zh?'仅用筛选条件':'Keep filters only'} · {filtersOnly}</button>}
        </div>}
        {!matches.length&&text.trim()&&(onSearchAll?<button type="button" className="secondary searchDailyGlobal"
          onClick={()=>onSearchAll(text.trim())}>
          <Search size={15}/>{zh?'改搜全站':'Search all pages'}</button>:
          <p role="status">{zh?'主库尚未连接，当前仅能搜索本期。':'Only this edition is searchable while the main data is unavailable.'}</p>)}
      </section>}
      {section==='跟踪' && <div className="tracking">
        <section className="gridTable"><h3>{zh?'本期跟踪':'Tracked in this edition'}</h3>
          {!issuePins.length && <p className="quiet">{tr("在猜想或资料详情中点击「加入跟踪」，即可保存在当前浏览器。")}</p>}
          {issuePins.map(pin=>{
            const ref=pinTarget(pin)
            return <div key={pinKey(pin)} className="tracked">
              {ref?<button onClick={()=>{
                if(ref.kind==='entry')locate('entry',ref.id)
                else openIdea(ref.id)
              }}><span>{tr(pin.title)}<br/><small>{ref.id}</small></span><ChevronRight size={14}/></button>:
                <span>{tr(pin.title||pin.key)} · {zh?'待核对':'Needs verification'}</span>}
              <button aria-label={(zh?'取消跟踪 ':'Untrack ')+tr(pin.title)} onClick={()=>save(pin)}><Bookmark size={16} fill="currentColor"/></button>
            </div>
          })}
          {pins.length>0&&<button className="secondary" onClick={openDesk}>
            {zh?'在工作台查看全部跟踪':'All tracked items in workspace'} ({pins.length})<ArrowRight size={15}/>
          </button>}
        </section>
        <section className="gridTable"><h3>{tr("后续要核对的事")}</h3>
          {d.tracking.map((t,i)=><div key={i} className="nextItem"><strong>{tr(t.title)}</strong><p>{tr(t.state)} · {tr(t.detail)}</p></div>)}
          {!d.tracking.length && <p className="quiet">{tr("本期没有到期的复查事项。")}</p>}
        </section>
        <DailyReviews issue={d}/>
      </div>}
      {section==='来源与覆盖' && <section className="gridTable coverage">
        <div className="between"><h3>{tr("本期采集状态")}</h3><small>{tr("新增")} {groups.buckets.new.length||(groups.complete?0:'—')} {tr("· 修订")} {groups.buckets.revised.length||(groups.complete?0:'—')}</small></div>
        {onlyMissing&&<button type="button" className="secondary" onClick={()=>limitSources(false)}>
          {zh?'显示全部来源':'Show all sources'} · {d.sources.length}</button>}
        {(onlyMissing?missing:d.sources).map(s=><div className="sourceRow" key={s.key}>
          <strong>{tr(s.name)}</strong><span className={s.status==='正常'?'good':'gap'}>{s.status==='正常'&&<Check size={14}/>}{tr(s.status)}</span>
          <span>{s.count} {tr("条")}</span><small>{tr(s.detail)}</small>
        </div>)}
        <EditorialAudit issue={d} inspect={inspect}/>
        <DailyTrial issue={d}/>
      </section>}
    </div>
    <WeeklyLink/>
    <a className="dailyStudy" href="?story=jobs&country=CHN&year=2023">
      {zh?'独立专题 · 中国青年就业 2023':'Independent study · Youth employment in China, 2023'}<ArrowRight size={16}/>
    </a>
    <footer>{tr("生成于")} {d.made} {tr("（上海时间） · 期号")} {d.edition}</footer>
    {selected && <Dialog kind="dailyDetails" title={tr("资料详情")} close={closeRecord}>
      <div className="details record">
        <RecordTracking entry={selected} issue={d} pins={pins} toggle={toggle}/>
        <h2>{tr(selected.title)}</h2>
        <small>{d.edition} · {selected.id}</small>
        {temporary && <p role="status">{tr("浏览器限制本地存储，本次跟踪只能在当前页面保留。")} <button onClick={()=>{closeRecord();openDesk()}}>{zh?'去工作台导出':'Export in workspace'}</button></p>}
        <p>{tr(selected.fact)}</p>
        {selected.badge==='修订'&&<p>{revision(selected)||(zh?'上版读数缺失或无可比数值变化。':'Previous figures unavailable or no comparable numeric change.')}</p>}
        {policyLink(selected.id,linked.map(i=>i.id))}
        {selected.annual_context&&<p className="annualLink">
          <b>{zh?'月度原刊':'Monthly record'} · {selected.annual_context.period}</b>　{zh?'发布日期':'Published'} · {selected.published||(zh?'待核对':'Unverified')}
          {selected.first&&<><br/>{zh?'本站首次收录（上海时间）':'First archived here (Shanghai time)'} · {selected.first}</>}
          <br/>{zh?'年度背景':'Annual context'} · {selected.annual_context.annual_end-1}–{selected.annual_context.annual_end} ·
          {zh?' 年度样本只用于对照，不能复算当月变化。':' Annual figures provide context only and cannot reproduce monthly changes.'}
        </p>}
        {linked.length>1 && <p>{zh?'请选择要研究的猜想':'Choose the question to research'}</p>}
        {linked.map(idea=><details key={idea.id} className="linkedQuestion" open={linked.length>1 || undefined}>
          <summary>{tr(idea.relation)} · {tr(idea.title)}</summary>
          <h3>{tr("待验证的猜想")}</h3><p>{tr(idea.hypothesis)}</p>
          <h3>{tr("另一种解释")}</h3><p>{tr(idea.alternative)}</p>
          <h3>{tr("什么会支持")}</h3><p>{tr(idea.support)}</p>
          <h3>{tr("什么会削弱")}</h3><p>{tr(idea.weaken)}</p>
          <p>{tr(idea.next)}</p>
          <p>{zh?'本期原判':'Published assessment'} · {reviewLabel(idea.state,zh)} · {tr(idea.update)}</p>
          {linked.length>1 && onResearch && <button className="researchDaily" onClick={()=>research('entry',selected.id,idea.id)}>
            {zh?'研究这个问题':'Research this question'}<ArrowRight size={15}/></button>}
        </details>)}
        {linked.length<=1 && onResearch && <button className="researchDaily"
          onClick={()=>research('entry',selected.id,linked[0]?.id)}>
          {zh?'研究这个问题':'Research this question'}<ArrowRight size={15}/></button>}
        {selected.stale && <p className="notice">{tr("本条沿用上次结果。")}</p>}
        {selected.warning && <p className="notice">{tr(selected.warning)}</p>}
        <DailyChart item={selected}/>
        <h3>{tr("为什么看")}</h3><p>{tr(selected.why)}</p>
        <h3>{tr("另一种解释")}</h3><p>{tr(selected.caveat)}</p>
        <h3>{tr("下一次看")}</h3><p>{tr(selected.next)}</p>
        <h3>{tr("时间与口径")}</h3>
        <dl>
          <dt>{tr("发布时间")}</dt><dd>{selected.published||(zh?'未确认':'Unconfirmed')}</dd>
          {d.cutoff && <><dt>{zh?'证据截止':'Evidence cutoff'}</dt><dd>{d.cutoff}</dd></>}
          {selected.metric==='sofr' && <><dt>{zh?'交易有效日':'Effective trade date'}</dt><dd>{selected.day}</dd></>}
          {selected.effective && <><dt>{tr("生效日")}</dt><dd>{selected.effective}</dd></>}
          {selected.period && <><dt>{tr("观察期")}</dt><dd>{selected.period}</dd></>}
          {selected.start && <><dt>{tr("比较起点")}</dt><dd>{selected.start}</dd></>}
          <dt>{tr("记录日期")}</dt><dd>{selected.day}</dd>
          <dt>{tr("首次收录（上海时间）")}</dt><dd>{selected.first}</dd>
          {selected.provisional && <><dt>{tr("数据版本")}</dt><dd>{tr("含初值")}</dd></>}
        </dl>
        {selected.metric==='sofr'&&selected.values.threshold!=null&&<p>{zh?'单日筛选参考线':'Daily screening threshold'} · {selected.values.threshold} {tr('基点')} {zh?'（跨期复核沿用原线）':'(follow-up uses the original threshold)'}</p>}
        {selected.metrics.map(([label,value])=><div className="between detailMetric" key={label}><span>{tr(label)}</span><b>{tr(value)}</b></div>)}
        <div className="recordLinks">
          {selected.urls.map((url,i)=><a key={url} className="sourceLink" href={url} target="_blank" rel="noopener noreferrer">
            {i?(zh?'对照出处 ':'Reference ')+i:tr('官方原文')}<ArrowUpRight size={15}/></a>)}
        </div>
        {selectedCountry && context && <div className="relatedIndicator">
          <h3>{tr("相关指标 ·")} {tr(selected.region)}</h3>
          <p>{tr("以下链接使用工作台的独立序列，口径和观测期可能与原文不同。浏览器后退可回到本期资料。")}</p>
          <button onClick={()=>explore(selectedCountry.iso,context[0])}>{tr(context[1])}<ArrowRight size={15}/></button>
          <button onClick={()=>explore(selectedCountry.iso,context[0],'provenance')}>{tr("查看指标来源与版本")}<ArrowRight size={15}/></button>
        </div>}
        {selectedCountry && <button className="secondary" onClick={()=>explore(selectedCountry.iso)}>{zh?"查看"+selected.region+"概览":"View "+tr(selected.region)+" overview"}<ArrowRight size={15}/></button>}
      </div>
    </Dialog>}
  </div>
}
