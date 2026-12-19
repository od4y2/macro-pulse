import { useLanguage, LanguageSwitch, LanguageProvider } from './Language.tsx'
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { FolderHeart, NotebookText, FlaskConical, History, ChartColumn, MapPin, RefreshCw, ArrowLeft, Check, ChevronDown, Database, Download, FileText, LayoutDashboard, Link2, Menu, PanelLeft, Globe2, Search, Star } from 'lucide-react'
import { encodeCsv, headlineMetric, metrics, type Metric, readFilter, resolve, type Filter, type Snapshot } from './model.ts'
import { MetricChoice } from './MetricChoice.tsx'
import { Across, Flag, Lead, SeriesTools, Tile } from './Overview.tsx'
import { Details, Dialog, Picker } from './Panels.tsx'
import './style.css'
import { readEdition } from './dailyModel.ts'
import { Daily, type ReaderActions } from './Daily.tsx'

import { Country, Comparison } from './Compare.tsx'
import { Research, Provenance } from './Research.tsx'
import { Briefing } from './DailyBrief.tsx'
import { useCountries } from './desk.ts'
import { Desk } from './Desk.tsx'
import { Review, reviewRoute } from './Review.tsx'
import { StudyGuide } from './StudyGuide.tsx'
import { BackgroundNote, EvidenceStudy, evidenceHref, hasSource, sourceFields } from './EvidenceStudy.tsx'
import { request } from './request.ts'
import './chartTools.css'
import './workspace.css'
import './night.css'
import {Journal} from './JournalView.tsx'
import {JournalLink} from './JudgmentCard.tsx'
import './judgment.css'
import {Story,DefaultPage} from './Story.tsx'
import './design.css'

function currentMetric():Metric {
  const metric=new URLSearchParams(location.search).get('metric')
  return metric && Object.hasOwn(metrics,metric)?metric as Metric:'gdp_real_growth'
}

const pages = {
  overview:['Overview',LayoutDashboard],
  country:['Country view',MapPin],
  comparison:['Comparison view',ChartColumn],
  research:['Research lab',FlaskConical],
  provenance:['Provenance view',History],
  briefing:['AI briefing',NotebookText],
} as const
type Page = keyof typeof pages
function view():Page{
  const page=new URLSearchParams(location.search).get('page')
  return page && Object.hasOwn(pages,page)?page as Page:'overview'
}
const panels = {
  table:'Indicator details', sources:'Indicator details', country:'Select economy',
  search:'Quick search', nav:'MacroPulse',desk:'My workspace'
}
type Panel = keyof typeof panels | null
function linkedPanel():Panel {
  return new URLSearchParams(location.search).get('panel')==='desk'?'desk':null
}
function navigate(query:string){
  if(location.search!==query)history.pushState(null,'',query)
  window.dispatchEvent(new PopStateEvent('popstate'))
  window.scrollTo(0,0)
}
function localLink(e:React.MouseEvent){
  if(e.defaultPrevented||e.metaKey||e.ctrlKey||e.shiftKey||e.altKey||e.button!==0)return
  const link=(e.target as Element).closest<HTMLAnchorElement>('a[href^="?"]')
  if(!link||link.target||link.hasAttribute('download'))return
  e.preventDefault()
  navigate(link.search)
}

function Dashboard({snapshot,logo,load,loading,error}:{snapshot:Snapshot,logo:ReactNode,load:(metric:Metric,refresh?:boolean)=>void,loading:boolean,error:string}) {
  const {tr,zh}=useLanguage()
  const {cached}=snapshot
  const [expired,expire]=useState(false)
  useEffect(()=>{
    const ms=Date.parse(snapshot.retrieved)+900000-Date.now()
    expire(ms<=0)
    if(ms<=0)return
    const timer=setTimeout(()=>expire(true),ms)
    return ()=>clearTimeout(timer)
  },[snapshot.retrieved])
  const {economies} = snapshot
  const [filter,setFilter] = useState(()=>readFilter(location.search,economies))
  const [edition,setEdition] = useState(readEdition)
  const daily = edition!==null
  const [page,show] = useState(view)
  const [entry,restore] = useState(0)
  const [peer,setPeer] = useState(()=>new URLSearchParams(location.search).get('peer')??'')
  const overview=page==='overview'
  const chartPage=overview || page==='country' || page==='comparison'
  const label=pages[page][0]
  const reader = useRef<ReaderActions>(null)
  const story=!daily&&(!location.search||new URLSearchParams(location.search).get('story')==='jobs')
  function lookup(){
    open(null)
    if(daily) reader.current?.find()
    else open('search')
  }
  useEffect(()=>{
    document.title='MacroPulse · '+(story?(zh?'就业专题':'Labour study'):tr(daily?'每日宏观观察':label))
  },[daily,story,label,zh,tr])
  const [panel,open] = useState<Panel>(linkedPanel)
  function dismissPanel(){
    if(linkedPanel()){
      const url=new URL(location.href)
      url.searchParams.delete('panel')
      if(!url.search)url.searchParams.set('page','overview')
      history.replaceState(history.state,'',url)
    }
    open(null)
  }
  const [compact,collapse] = useState(false)
  const {countries:saved,toggle:toggleCountry}=useCountries()
  const params=new URLSearchParams(location.search)
  const source=hasSource(params)
  const guide=page==='research'&&params.get('guide')==='1'
  const review=page==='research'&&params.get('review')==='1'
  const journal=page==='research'&&params.get('journal')==='1'
  const independent=page==='research'&&(guide||source||review||journal)
  const [message,notify] = useState('')
  const [actionError,setActionError]=useState('')
  const pendingRefresh=useRef<Snapshot|null>(null)
  function refresh(){
    pendingRefresh.current=snapshot
    load(metric,true)
  }
  useEffect(()=>{
    if(!pendingRefresh.current || loading)return
    if(pendingRefresh.current!==snapshot && !error && !cached && !snapshot.warning)notify('Data refreshed')
    pendingRefresh.current=null
  },[snapshot,loading,error,cached])
  useEffect(()=>setActionError(''),[filter,panel,page,daily])
  const {economy,card:primary,fallback} = resolve(economies,filter)
  const card=overview ? primary : economy.cards.find(c=>c.indicator_id===filter.metric)??primary
  const {range,country,metric} = filter
  const isPinned = saved.includes(country)
  const watchlist = saved.flatMap(iso=>economies.filter(c=>c.iso===iso))
  const snapshotDate = new Date(snapshot.retrieved).toLocaleDateString(zh?'zh-CN':'en-US',{day:'numeric',month:'short',year:'numeric'})
  useEffect(()=>{
    function back(){
      open(linkedPanel())
      setEdition(readEdition())
      show(view())
      restore(n=>n+1)
      setPeer(new URLSearchParams(location.search).get('peer')??'')
      const next=readFilter(location.search,economies)
      if(new URLSearchParams(location.search).get('story')!=='jobs')prepare(next.metric)
      setFilter(next)
    }
    function keys(e:KeyboardEvent){
      if(e.key.toLowerCase()==='k' && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        if(reader.current){open(null);reader.current.find()}
        else open(current=>current==='search' ? null : 'search')
      }
    }
    window.addEventListener('popstate',back)
    window.addEventListener('keydown',keys)
    return ()=>{window.removeEventListener('popstate',back);window.removeEventListener('keydown',keys)}
  },[economies,loading,error])
  useEffect(()=>{
    if(!message) return
    const timer = setTimeout(()=>notify(''),2600)
    return ()=>clearTimeout(timer)
  },[message])
  function changeView(issue:string|null) {
    if(issue===null){select({},'overview');return}
    const params = new URLSearchParams(filter)
    params.set('daily','1')
    if(issue)params.set('edition',issue)
    const query = '?'+params
    if(location.search!==query) history.pushState(null,'',query)
    if(issue===edition)restore(n=>n+1)
    setEdition(issue)
    open(null)
    window.scrollTo(0,0)
  }
  function prepare(metric:Metric){
    if(!headlineMetric(metric) || loading || error || Date.now()-Date.parse(snapshot.retrieved)>900000)load(metric)
  }
  function select(patch:Partial<Filter>,target:Page=daily?'overview':page,other=target==='comparison'?peer:''){
    const next = {...filter,...patch}
    const search=new URLSearchParams(next)
    const background=target==='overview'||target==='provenance'
    if(background&&(daily||(!patch.country&&!patch.metric&&page===target))){
      const origin=new URLSearchParams(location.search)
      if(origin.has('record')||origin.has('idea')){
        for(const [k,v] of Object.entries(sourceFields(origin)))search.set(k,v)
      }
    }
    if(target!=='overview')search.set('page',target)
    if(other)search.set('peer',other)
    if(!daily && target===page&&!independent){
      for(const [k,v] of new URLSearchParams(location.search)){
        if(!k.startsWith('opt_'))continue
        if(target==='comparison' && (next.country!==filter.country || (k==='opt_basis' && (next.metric!==filter.metric || next.range!==filter.range))))continue
        if(target==='provenance' && (next.country!==filter.country || next.metric!==filter.metric))continue
        if(target==='country' && k==='opt_peer' && next.country!==filter.country)continue
        search.set(k,v)
      }
    }
    const query = '?'+search
    if(target==='comparison' && next.country!==filter.country)restore(n=>n+1)
    show(target)
    setPeer(other)
    if(location.search!==query) history.pushState(null,'',query)
    if(next.metric!==filter.metric || Date.now()-Date.parse(snapshot.retrieved)>900000)prepare(next.metric)
    setEdition(null)
    setFilter(next)
    open(null)
    if(!patch.range) window.scrollTo(0,0)
  }
  function pin() {
    notify(toggleCountry(country)?(isPinned?'Removed from watchlist':'Added to watchlist'):'Watchlist updated for this session only')
  }
  async function copy(){
    setActionError('')
    notify('')
    try {
      await navigator.clipboard.writeText(location.origin+location.pathname+(location.search || '?'+new URLSearchParams(filter)))
      notify('Local link copied')
    } catch {setActionError('Copy the link from your address bar')}
  }
  function download(){
    setActionError('')
    notify('')
    try {
      const a = document.createElement('a')
      const url = URL.createObjectURL(new Blob([encodeCsv(snapshot,country,card,range)],{type:'text/csv;charset=utf-8'}))
      a.href=url
      a.download=[country,card.indicator_id,range].join('-')+'.csv'
      setTimeout(()=>URL.revokeObjectURL(url),1000)
      a.click()
      notify('CSV download requested')
    } catch {setActionError('Could not start the download. Try again.')}
  }
  const missingSeries=!!card.latest && !card.points.length
  const feedback=actionError ? <div role="alert" className="actionError notice">{tr(actionError)}</div>
    : message && <div role="status" className="toast">{message==='Local link copied' && <Check size={16}/>}{tr(message)}</div>
  const showDetails=panel==='table'||panel==='sources'
  const navigation = <>
    <nav>
      <h4>{tr("Workspace")}</h4>
      {(Object.keys(pages) as Page[]).map(key=>{
        const [name,Icon]=pages[key]
        return <button key={key} aria-current={!daily && page===key?'page':undefined} onClick={()=>select({},key)}><Icon/>{tr(name)}</button>
      })}
      <button aria-current={daily?'page':undefined} onClick={()=>changeView(edition ?? '')}><FileText/>{tr("每日宏观观察")}</button>
      <button onClick={()=>open('desk')}><FolderHeart/>{zh?'我的工作台':'My workspace'}</button>
      <div className="divider"/>
      <div className="between"><h4>{tr("Watchlist")}</h4><button className="icon" aria-label={tr("Browse economies")} title={tr("Select an economy to star")} onClick={()=>open('country')}><Globe2 size={16}/></button></div>
      {watchlist.map(e=><button key={e.iso} onClick={()=>select({country:e.iso})} aria-current={e.iso===country}>
        <Flag iso={e.iso}/>{tr(e.name)}{e.iso===country && <i/>}
      </button>)}
      {!watchlist.length && <p>{tr("Star an economy to add it here.")}</p>}
    </nav>
    {!daily && <div className="railFoot">
      <button onClick={()=>open('sources')} aria-haspopup="dialog"><Database/><span>{tr(cached?'Saved snapshot':'Local snapshot')}<small>{tr(snapshotDate)}</small></span></button>
    </div>}
  </>
  if(story)return <div className="storyPage" onClick={localLink}>
    <div className="storyMast">
      <a className="brand" href="?story=jobs">{logo}</a>
      <div className="storyNav" role="navigation">
        <a href="?page=overview">{zh?'查数据':'Data'}</a>
        <a href="?daily=1">{zh?'每日观察':'Daily'}</a>
        <a href="?page=research">{zh?'研究室':'Research lab'}</a>
        <a href="?page=overview&panel=desk">{zh?'工作台':'Workspace'}</a>
      </div>
      <button className="storySearch" aria-label={tr("Quick search")} onClick={lookup}><Search size={17}/><span>{tr("Search")}</span><kbd>⌘ K</kbd></button>
      <LanguageSwitch/>
    </div>
    <Story snapshot={snapshot}/>
    {panel==='search'&&<Dialog kind="search" title={tr(panels.search)} close={dismissPanel}>
      <Picker metric={metric} economies={economies} economy={economy} select={patch=>select(patch,'overview')} search/>
    </Dialog>}
  </div>
  return <div data-page={daily?'daily':page} className={'app'+(compact?' compact':'')} onClick={localLink}>
    <aside>
      <a className="brand" href="?story=jobs">{logo}</a>
      {navigation}
    </aside>
    <main>
      <header>
        <div className="heading">
          <button className="icon railToggle" aria-label={tr("Toggle sidebar")} onClick={()=>collapse(!compact)}><PanelLeft size={18}/></button>
          <button className="icon mobile" aria-label={tr("Open menu")} onClick={()=>open('nav')}><Menu size={21}/></button>
          <a className="mobile brand" href="?story=jobs">{logo}</a>
          <span className="crumb">{tr(daily?'每日宏观观察':label)}</span>
        </div>
        <div className="headerTools">
          {daily && <button className="readerBack" aria-label={tr("返回概览")} title={tr("返回概览")} onClick={()=>changeView(null)}>
            <ArrowLeft size={16}/><span>{tr("返回概览")}</span>
          </button>}
          <button className="search" aria-label={tr(daily?'搜索日报资料':'Quick search')} onClick={lookup}><Search size={17}/><span>{tr(daily?'搜索日报资料':'Search economies or indicators')}</span><kbd>⌘ K</kbd></button>
          <LanguageSwitch/>
        </div>
      </header>
      <div className="canvas">
        {edition!==null?<Daily key={edition+':'+entry} onResearch={(ref,id)=>navigate(evidenceHref(ref,id))} actions={reader} edition={edition} choose={changeView} economies={economies} visit={(country,metric,to='overview')=>select(metric?{country,metric}:{country},to)}/>:<>
        {independent?<div className="sourceTools">
          <a href={'?page=research&country='+filter.country}><ArrowLeft size={15}/>{tr('Research lab')}</a>
          <button className="secondary" onClick={copy}><Link2 size={16}/>{tr('Copy local link')}</button>
        </div>:<div className="countryBar between">
          <div className="countryName">
            <h1><button onClick={()=>open('country')}><Flag iso={country}/>{tr(economy.name)}<ChevronDown size={21}/></button></h1>
            <button className="icon star" aria-label={tr(isPinned?'Remove from watchlist':'Add to watchlist')} onClick={pin} aria-pressed={isPinned}>
              <Star size={19} fill={isPinned?'currentColor':'none'}/>
            </button>
          </div>
          <div className="actions">
            <button className="secondary copy" title={tr("Copy page and applied filters")} aria-label={tr("Copy local link")} onClick={copy}><Link2 size={17}/></button>
            {overview && <button className="secondary export" aria-label={tr("Export CSV")} onClick={download} disabled={!card.latest || missingSeries}><Download size={16}/><span>{tr("Export CSV")}</span></button>}
          </div>
        </div>}
        {source&&page!=='research'&&<BackgroundNote/>}
        <div className="catalogBar">
          {chartPage && <MetricChoice key={page+country+entry} cards={economy.cards} metric={metric} choose={id=>select({metric:id})}/>}
          {chartPage && !overview && <div className="scope" role="group" aria-label={tr("Time range")}>
            {(['5Y','10Y','All'] as const).map(r=><button key={r} aria-pressed={r===range} onClick={()=>select({range:r})}>{tr(r)}</button>)}
          </div>}
          <div className="batchTools">
            <span className="batchSummary" title={tr("Retrieved")+' · '+new Date(snapshot.retrieved).toISOString()}>
              <span data-state={cached?'saved':snapshot.revision?'pinned':'unpinned'}>
                {tr(cached?'Saved snapshot':snapshot.revision?'Pinned revision':'Unpinned revision')}
              </span>
              <time dateTime={snapshot.retrieved}>{zh?'读取于 ':'Read '}{tr(snapshotDate)}</time>
            </span>
            <button aria-label={tr("Refresh data")} title={tr(loading?"Refreshing…":"Refresh data")} aria-busy={loading} onClick={refresh} disabled={loading}><RefreshCw size={15}/><span>{tr(loading?'Refreshing…':'Refresh data')}</span></button>
          </div>
        </div>
        {!showDetails && actionError && feedback}
        {expired && !cached && <p className="notice" role="status">{tr("The current batch is over 15 minutes old.")} <button onClick={refresh} disabled={loading}>{tr("Refresh data")}</button></p>}
        {cached && <p className="notice">{tr(snapshot.warning)} {tr("Showing the last saved batch from")} {tr(snapshotDate)}.</p>}
        {error && <p className="notice" role="alert">{tr(error)} {tr("Previous batch from")} {tr(snapshotDate)}. <button onClick={refresh} disabled={loading}>{tr("Retry")}</button></p>}
        {overview && fallback && <p role="status" className="notice">{zh ? tr(economy.name)+'暂无「'+tr(metrics[metric].label)+'」数据，暂时显示「'+tr(card.title)+'」。切到有数据的经济体后将恢复原指标。' : metrics[metric].label+' is unavailable for '+economy.name+'. Showing '+card.title.toLowerCase()+' instead. Your selection will return where available.'}</p>}
        {page==='briefing' ? <Briefing snapshot={snapshot} filter={filter}
           select={(patch,to)=>to==='daily'?changeView(''):select(patch,to)}/> :
         page==='research' ? source?<EvidenceStudy key={entry} snapshot={snapshot}/>:review?<Review key={entry}/>:journal?<Journal/>:<>
            <StudyGuide key={'guide'+entry+country} snapshot={snapshot} filter={filter}/>
            {!guide&&<>
              <DefaultPage/><div className="jResearchLinks"><JournalLink/><div className="reviewLink"><a href={reviewRoute}><FolderHeart size={16}/>{zh?'复核或比较研究包':'Verify or compare research ZIPs'}</a></div></div>
              <Research key={entry} snapshot={snapshot} filter={filter} select={select}/>
            </>}
          </> :
         page==='provenance' ? <Provenance key={entry} snapshot={snapshot} filter={filter} select={select}/> :
         page==='country' ? <Country key={entry} snapshot={snapshot} filter={filter} select={select} onCompare={iso=>select({},'comparison',iso)}/> :
         page==='comparison' ? <Comparison key={entry} snapshot={snapshot} filter={filter} select={select} peer={peer}/> :
         missingSeries ? <p role="status">{tr(loading?'Loading observations…':'Series unavailable in this batch.')}</p> : <>
        <div className="charts" key={snapshot.batch_id+country+card.indicator_id}>
          <Lead card={card} range={range} setRange={r=>select({range:r})} showData={()=>open('table')} showSource={()=>open('sources')}/>
          <div className="tiles">{economy.cards.filter(c=>c!==card && headlineMetric(c.indicator_id)).slice(0,3).map(c=>
            <Tile key={c.indicator_id} card={c} range={range} select={()=>select({metric:c.indicator_id})}/>)}</div>
        </div>
        <Across card={card} economy={economy} economies={economies} range={range} select={iso=>select({country:iso})}/>
        </>}
        <footer>
          {!independent && (!overview || !card.latest) && <div className="seriesContext">
            <span>{tr(economy.name)} · {tr(card.title)}</span>
            <SeriesTools card={card} disabled={missingSeries} showData={()=>open('table')} showSource={()=>open('sources')}/>
          </div>}
          <span className="snapshotStamp"><Database size={14}/> {tr("Local snapshot ·")} {tr(snapshotDate)} · {tr(snapshot.revision?'Pinned revision':'Unpinned revision')}
            {overview && <a className="classicLink" href="/classic/">{zh?'经典界面':'Classic dashboard'}</a>}
          </span>
        </footer>
        </>}
      </div>
    </main>
    {panel && <Dialog key={panel} kind={panel} title={panel==='desk'&&zh?'我的工作台':tr(panels[panel])} close={dismissPanel}>
      {panel==='desk'?<Desk snapshot={snapshot} filter={filter} close={dismissPanel} refresh={()=>load(metric,true)}/>:panel==='nav' ? navigation : panel==='country' || panel==='search' ?
        <Picker metric={metric} economies={economies} economy={economy} select={select} search={panel==='search'}/> :
        <>{feedback}<Details snapshot={snapshot} economy={economy} card={card} range={range} source={panel==='sources'} download={download} cached={cached}/></>}
    </Dialog>}
    {!showDetails && !actionError && feedback}
  </div>
}

export function App(props:{logo?:ReactNode}) {
  return <LanguageProvider><Workspace {...props}/></LanguageProvider>
}

function Workspace({logo = <><img className="mark" src="/pulse.svg" alt=""/>MacroPulse</>}: {logo?:ReactNode}) {
  const {tr,zh}=useLanguage()
  const [personal,open]=useState(false)
  const [snapshot,set] = useState<Snapshot|null>(null)
  const [error,fail] = useState('')
  const [loading,busy] = useState(false)
  const cancel=useRef<(()=>void)|null>(null)
  function load(metric:Metric,refresh=false){
    cancel.current?.()
    fail('')
    busy(true)
    const failed=(message:string)=>{fail(message);busy(false)}
    cancel.current=request<Snapshot>('/api/overview?metric='+metric+(refresh?'&refresh=1':''),'',data=>{
      if(data.schema!==2 || !data.batch_id || !data.economies?.length ||
        !data.economies.every(e=>e.cards.length && e.cards.every(c=>Object.hasOwn(metrics,c.indicator_id)))){
        failed('The service returned an incomplete catalog.')
        return
      }
      set(data)
      busy(false)
    },failed)
  }
  useEffect(()=>{
    load(currentMetric())
    return ()=>cancel.current?.()
  },[])
  if(snapshot)return <Dashboard snapshot={snapshot} logo={logo} load={load} loading={loading} error={error}/>
  const edition=readEdition()
  const params=new URLSearchParams(location.search)
  const archive=view()==='research'&&hasSource(params)
  const journal=view()==='research'&&params.get('journal')==='1'
  const audit=view()==='research'&&params.get('review')==='1'
  const desk=<><button className="secondary" onClick={()=>open(true)}><FolderHeart size={15}/>{zh?'我的工作台':'My workspace'}</button>
    {personal&&<Dialog kind="desk" title={zh?'我的工作台':'My workspace'} close={()=>open(false)}><Desk close={()=>open(false)}/></Dialog>}</>
  if(edition!==null||((archive||audit||journal)&&error))return <div className="canvas">
    <div className="sourceTools"><LanguageSwitch/>{desk}<a href="?page=overview">{tr("返回概览")}</a></div>
    {error&&<p role="status" className="notice">{tr(error)} <button onClick={()=>load(currentMetric(),true)}>{tr('Retry')}</button></p>}
    {edition!==null?<OfflineDaily edition={edition}/>:archive?<EvidenceStudy/>:journal?<Journal/>:<Review/>}
  </div>
  return <div className="empty" role="status"><LanguageSwitch/>
    <img src="/pulse.svg" width="48" alt="MacroPulse"/>
    <h2>{tr(error || 'Loading observations…')}</h2>
    {error && <><p>{tr("Check the local service on port 8001 and retry.")}</p>
      <button className="secondary" onClick={()=>load(currentMetric(),true)}>{tr("Retry")}</button></>}
    {error&&<>{desk}<a href={reviewRoute}>{zh?'复核研究包':'Verify research ZIPs'}</a></>}
    <a href="?daily=1">{tr("每日宏观观察")}</a>
  </div>
}

function OfflineDaily({edition}:{edition:string}){
  const actions=useRef<ReaderActions>(null)
  return <Daily edition={edition} actions={actions} economies={[]}
    onResearch={(ref,id)=>location.assign(evidenceHref(ref,id))}
    choose={id=>location.assign(id===null?'/':'?daily=1&edition='+encodeURIComponent(id))}
    visit={(iso,metric,to='overview')=>location.assign('?'+new URLSearchParams({country:iso,metric:metric??currentMetric(),page:to,...sourceFields(new URLSearchParams(location.search))}))}/>
}
