import {completeYears,readAnnual,writeAnnual} from '../research/annualQuestion.ts'
import { SeriesExecutive } from '../shared/Executive.tsx'
import { features } from '../shared/features.ts'
import { readOkun } from '../research/okun.ts'
import { chartLink, reference, sampleText } from '../charts/chartLink.ts'
import { Resume, SaveView } from "./Continue.tsx"
import { Flag } from '../shared/Flag.tsx'
import { explore, counterpart, rememberFilter, comparisonLink } from '../explore/exploration.ts'
import { calendarWindow } from '../comparison/comparisonModel.ts'
import { labTab, labTabs, tabNames, useLabTabs } from '../research/labTabs.ts'
import { guideRoute } from '../research/guideRoute.ts'
import { visitSection } from '../research/StudyFields.tsx'
import { useLanguage, LanguageSwitch } from '../shared/Language.tsx'
import { ThemePreference } from '../shared/ThemeSwitch.tsx'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Bookmark, House, FolderHeart, ArrowLeft, ChevronDown, Database, Download, Link2, Menu, PanelLeft, Search, Star } from 'lucide-react'
import { validCalendar, encodeCsv, headlineMetric, metrics, queryId, type Metric, resolve, type Filter, type Snapshot } from '../shared/model.ts'
import { MetricChoice } from '../explore/MetricChoice.tsx'
import { Across, Lead, SeriesTools, Tile } from '../explore/Overview.tsx'
import { ReferenceSeries } from '../explore/ReferenceSeries.tsx'
import { IntervalPanel, companion } from '../explore/IntervalPanel.tsx'
import { exploreInterval, type Dates } from '../explore/exploreInterval.ts'
import { Details, Dialog, Picker } from './Panels.tsx'
import type { QuickAction } from './lookup.ts'
import '../styles/refinements.css'
import '../styles/style.css'
import { dailyHref } from '../daily/dailyModel.ts'
import type { ReaderActions } from '../daily/Daily.tsx'
import '../daily/policyWatch.css'
import '../daily/daily.css'
import { DailySlot } from '../daily/DailyFrame.tsx'
import { editDesk, removeIndicator, saveIndicator, useCountries, useDesk } from '../workspace/desk.ts'
import { metricKey, metricRange, type SavedFilter } from '../workspace/deskModel.ts'
import { BackgroundNote, reviewRoute, evidenceHref, hasSource, sourceFields } from '../research/sourceRoute.tsx'
import { hosted, readExpiry } from '../shared/runtime.ts'
import { snapshotStatus } from './snapshotStatus.ts'
import { DataStatus } from './DataStatus.tsx'
import { useEditionUpdate } from './useEditionUpdate.ts'
import { startStudy } from '../shared/request.ts'
import '../charts/chartTools.css'
import '../styles/workspace.css'
import '../styles/night.css'
import { JournalLink, journalRoute } from '../workspace/JournalLink.tsx'
import '../workspace/judgment.css'
import '../home/laborFigure.css'
import '../home/jobsReading.css'
import { DefaultPage } from '../home/DefaultPage.tsx'
import { homeStory, topicLabel, jobYear, lastStoryHref, studyInput } from '../home/storyRoute.ts'
import '../styles/design.css'
import { destinations, pages, shortcuts, type Destination, type Page } from './navigation.ts'
import { comparisonCatalog, coreCards, firstExploreMetric } from '../explore/metricIndex.ts'
import '../styles/experience.css'
import '../explore/explore.css'
import '../styles/select.css'
import '../research/labMenu.css'
import '../styles/terminal.css'
import '../explore/discovery.css'
import { ChangeFinder } from '../explore/ChangeFinder.tsx'
import { ChartDesk } from '../charts/ChartDesk.tsx'
import { Deferred } from './Deferred.tsx'
import { view, dashboardEdition, panels, overlay, linkedPanel, destination, navigate, localLink } from './workspaceRoutes.ts'
import { CrossStudy, Story, Review, EvidenceStudy, Daily, Journal, Country, Comparison, Research, Provenance, Briefing, CaseLibrary, StudyHome, StudyExamples, StudyGuide, Desk } from './views.ts'
import { Inventory, LocalTools } from '../research/LocalTools.tsx'
import { SiteInfo } from './SiteInfo.tsx'
import { Sidebar } from './Sidebar.tsx'
import { selectionRoute } from './selectionRoute.ts'
import { usePanelHistory } from './usePanelHistory.ts'

const sidebarKey='macropulse.sidebar.compact.v1'

export function Dashboard({snapshot,logo,load,loading,error}:{snapshot:Snapshot,logo:ReactNode,load:(metric:Metric,refresh?:boolean,guard?:()=>boolean)=>void,loading:boolean,error:string}) {
  const {tr,zh}=useLanguage()
  const {cached}=snapshot
  const display=snapshotStatus(snapshot,zh,tr)
  const editionOnline=display.edition
  const expiry=readExpiry(snapshot)
  const {economies} = snapshot
  const search=location.search
  const params=useMemo(()=>new URLSearchParams(search),[search])
  const {filter:initial,invalid}=useMemo(()=>explore(search,economies),[search,economies])
  const [filter,setFilter]=useState(initial)
  const [edition,setEdition] = useState(dashboardEdition)
  const daily = edition!==null
  const [page,show] = useState(view)
  const [entry,restore] = useState(0)
  const [question,setQuestion] = useState('')
  // Keep the active prompt in memory only, scoped to the chart's parent.
  const chartParent=useRef<{url:string,text:string}|null>(null)
  const {panel,open,edit,draft:lookupDraft,showOverlay,showDesk,dismissPanel,dismissThen,reviseParent,restorePanel}=usePanelHistory()
  const [rankTarget,jumpToRank]=useState(false)
  useEffect(()=>{
    if(!rankTarget)return
    const frame=requestAnimationFrame(()=>{visitSection('peer-ranking');jumpToRank(false)})
    return ()=>cancelAnimationFrame(frame)
  },[rankTarget])
  const [guideDirty,setGuideDirty]=useState(false)
  const onGuideChange=useCallback((href:string,country:string,dirty:boolean)=>{
    reviseParent(href)
    setGuideDirty(dirty)
    setFilter(current=>({...current,country:country||current.country}))
  },[reviseParent])
  const label=pages[page][0]
  const reader = useRef<ReaderActions>(null)
  const plan=params.has('plan')
  const applied=plan?guideRoute(params,economies.map(e=>e.iso)):null
  const story=!daily&&!plan&&(!location.search||!!homeStory(params))
  const recent=useRef<string|null>(null)
  recent.current??=lastStoryHref(economies)
  const homeHref='?story=home&country='+filter.country
  const homeLabel=zh?'首页 · 经济发现':'Home · Economic discoveries'
  const brandLabel='MacroPulse · '+homeLabel
  const journal=!daily && !plan && page==='research' && params.get('journal')==='1'
  const review=!plan&&page==='research'&&params.get('review')==='1'
  // The URL also stores the last exploration. Only the visible view owns controls.
  const current=story?'story':daily?'daily':journal?'journal':page
  const overview=current==='overview'
  const singleSeries=overview||current==='country'
  const comparing=current==='comparison'
  const compareYears=comparing?calendarWindow(params):undefined
  const chartPage=singleSeries||comparing
  const singleEconomy=singleSeries||current==='provenance'||current==='briefing'
  const catalog=useMemo(()=>comparing?comparisonCatalog(economies):undefined,[comparing,economies])
  const title=story?params.has('match')?(zh?'同年对照':'Same-year comparison'):topicLabel(params,zh):overview?(zh?'数据探索':'Explore data'):tr(daily?'每日宏观观察':journal?'My judgments':review?'Verify research ZIPs':label)
  useEffect(()=>{
    document.title='MacroPulse · '+title
  },[title])
  function lookup(){
    if(!reader.current)return panel==='search'?dismissPanel():showOverlay('search')
    if(overlay())return dismissThen(()=>reader.current?.find())
    open(null)
    reader.current.find()
  }
  const [compact,setCompact] = useState(()=>{
    try{return sessionStorage.getItem(sidebarKey)==='1'}catch{return false}
  })
  function toggleSidebar(){
    setCompact(!compact)
    try{
      if(compact)sessionStorage.removeItem(sidebarKey)
      else sessionStorage.setItem(sidebarKey,'1')
    }catch{/* The mounted workspace still shares the choice when storage is blocked. */}
  }
  const [shortPhone,setShortPhone]=useState(()=>matchMedia('(max-height:700px) and (max-width:590px)').matches)
  useEffect(()=>{
    const screen=matchMedia('(max-height:700px) and (max-width:590px)')
    const update=()=>setShortPhone(screen.matches)
    screen.addEventListener('change',update)
    return ()=>screen.removeEventListener('change',update)
  },[])
  const {countries:saved,toggle:toggleCountry}=useCountries()
  const linkedStudy=!plan&&params.get('context')==='daily'&&params.get('guide')==='1'&&
    ['context','guide','country','edition','record','laborYear'].every(key=>params.getAll(key).length===1)&&
    /^\d{4}-\d{2}-\d{2}-\d{6}-[a-f0-9]{6}$/.test(params.get('edition')!)&&
    /^bls:jobs:\d{4}-\d{2}$/.test(params.get('record')!)&&params.get('country')==='USA'&&
    Number(params.get('laborYear'))<Number(params.get('edition')!.slice(0,4))
  const source=!plan&&hasSource(params)&&!linkedStudy
  const shared=reference(params)
  const sharedCount=shared&&comparing?counterpart(params,filter.country,economies).group?.length:undefined
  const badPeer=overview&&counterpart(params,filter.country,economies).invalid
  const guide=page==='research'&&(plan||params.get('guide')==='1')
  const independent=page==='research'&&(guide||source||review||journal)
  const studio=current==='research'&&!independent
  const labNav=current==='research'&&!source&&!review
  const multiple=labNav&&guide&&!plan&&!params.has('policy')&&params.has('factors')
  const routeTab=studio||multiple?labTab(params):null
  const {tab,csv,action,change:switchLab,restoreTab,pairMounted,factors,previous}=useLabTabs(entry,routeTab,filter,navigate)
  const asking=tab==='ask'
  const resumePair=pairMounted||params.has('opt_study')||params.get('fromPair')==='1'
  function ask(text:string){
    visit('guide')
    setQuestion(text)
  }
  const backLabel=(zh?'返回':'Back to ')+tabNames[previous??'ask'][zh?0:1]
  const savedStudy=guide&&!plan&&params.get('archive')==='1'&&(params.has('factors')||params.has('policy'))
  const showBatch=!journal&&!review&&!savedStudy
  const [message,notify] = useState('')
  const [receipt,receiptFor]=useState<{text:string,indicator?:SavedFilter,iso?:string,restore?:boolean}>()
  const [actionError,setActionError]=useState('')
  const pendingRefresh=useRef<Snapshot|null>(null)
  function refresh(){
    pendingRefresh.current=snapshot
    load(metric,true)
  }
  useEffect(()=>{
    if(!pendingRefresh.current || loading)return
    if(pendingRefresh.current!==snapshot && !error && !cached && !snapshot.warning){
      if(editionOnline)notify(pendingRefresh.current.batch_id!==snapshot.batch_id?
        (zh?'已载入新版数据':'New data loaded'):(zh?'已载入当前版本':'Current edition loaded'))
      else notify(snapshot.frozen?(zh?'已重新读取冻结快照，未访问上游。':'Frozen snapshot reread. No upstream refresh.'):'Data refreshed')
    }
    pendingRefresh.current=null
  },[snapshot,loading,error,cached])
  useEffect(()=>setActionError(''),[filter,panel,page,daily])
  const {economy,card:primary,fallback,missingCountry} = resolve(economies,filter)
  const unavailable=!independent&&!daily&&!story&&(missingCountry||invalid.includes('country'))
  const rawCard=economy.cards.find(c=>c.indicator_id===filter.metric)??primary
  const {range,country,metric} = filter
  const chosen=singleSeries&&params.get('opt_calendar')
  const calendar=rawCard.latest?.frequency==='annual'&&validCalendar(chosen,range)&&params.getAll('opt_calendar').length===1?chosen:undefined
  const card=useMemo(()=>calendar?{...rawCard,calendar}:rawCard,[rawCard,calendar])
  const selectedFilter=calendar?{...filter,opt_calendar:calendar}:filter
  const watch=editionOnline&&showBatch&&!daily&&!error&&!cached
  const available=useEditionUpdate(watch?snapshot.batch_id:'',story&&!panel,guard=>load(metric,true,guard))
  const [pairs,setPairs]=useState<Record<string,Metric>>({})
  const axis=country+'/'+metric
  const other=pairs[axis]??companion[metric]
  function chooseOther(v:Metric){setPairs(prev=>({...prev,[axis]:v}))}
  const activeCountry=singleEconomy||(story&&!invalid.includes('country'))?country:undefined
  const [,refreshInterval]=useState(0)
  const interval=useMemo(()=>overview?exploreInterval(card,range,params):null,[overview,card,range,params])
  const activeSeries:SavedFilter|undefined=singleSeries&&!unavailable&&!invalid.length&&!fallback&&card.latest&&card.points.length&&!interval?.invalid
    ? interval?.custom?{...selectedFilter,opt_interval:interval.start.period+','+interval.end.period}:selectedFilter
    : undefined
  const exportCard=interval?.custom?{...card,points:interval.points}:card
  function setDates(dates:Dates|null){
    const url=new URL(location.href)
    if(dates)url.searchParams.set('opt_interval',dates.join(','))
    else url.searchParams.delete('opt_interval')
    history.replaceState(history.state,'',url)
    refreshInterval(n=>n+1)
  }
  useEffect(()=>{
    if(!daily&&!story&&!independent&&!unavailable&&!invalid.length)rememberFilter(filter)
  },[filter,daily,story,independent,unavailable,invalid.length])
  const isPinned = saved.includes(country)
  const {data:desk,temporary}=useDesk()
  const bookmarked=!!activeSeries&&desk.indicators.some(item=>metricKey(item)===metricKey(activeSeries))
  const saveLabel=bookmarked?tr('View saved indicators'):tr('Save indicator')
  async function bookmark(){
    if(!activeSeries)return
    if(bookmarked){showDesk('saved');return}
    setActionError('')
    const saved=await saveIndicator(activeSeries)
    const text=saved?'Indicator and range saved to My workspace':'Indicator saved for this session only'
    receiptFor({text,indicator:activeSeries})
    notify(text)
  }
  const snapshotDate = editionOnline?snapshot.retrieved.slice(0,10):new Date(snapshot.retrieved).toLocaleDateString(zh?'zh-CN':'en-US',{day:'numeric',month:'short',year:'numeric'})
  // An immediate Escape must see the current overlay, even before the first paint.
  useLayoutEffect(()=>{
    function back(){
      if(restorePanel(restoreTab))return
      const parent=chartParent.current
      setQuestion(history.state?.restoreCompare?.offer&&parent?.url===location.href?parent.text:'')
      setGuideDirty(false)
      setEdition(dashboardEdition())
      show(view())
      restore(n=>n+1)
      const next=explore(location.search,economies).filter
      const dest=new URLSearchParams(location.search)
      if(!story&&!loading&&!error&&!dest.has('match')&&!dest.has('plan')&&dashboardEdition()===null&&
        (!location.search||dest.get('story')==='jobs')){
        const {path}=studyInput(dest,economies)
        if(path)startStudy(queryId(snapshot),path)
      }
      if(!homeStory(dest)||homeStory(dest)==='rates')prepare(next.metric)
      setFilter(next)
      const marker=history.state?.restoreCompare
      if(marker&&typeof marker.selector==='string'&&Number.isFinite(marker.y)){
        const target=view()
        let tries=0
        const focus=()=>{
          // A country view may canonicalize opt_peer before the first frame.
          if(view()!==target||history.state?.restoreCompare?.selector!==marker.selector||overlay()||linkedPanel())return
          const targets=document.querySelectorAll<HTMLElement>(marker.selector)
          const detail=targets[0]?.closest<HTMLDetailsElement>('.discoveryList details')
          if(detail&&!detail.open)detail.open=true
          const element=Array.from(targets).find(el=>el.getClientRects().length)
          const shifting=element?.closest('.storyPage')?.querySelector('.storyPlot[aria-busy=true]')
          if((!element||shifting)&&++tries<120){requestAnimationFrame(focus);return}
          if(!element)return
          element.focus({preventScroll:true})
          window.scrollTo(0,marker.y)
          const rect=element.getBoundingClientRect()
          if(rect.top<55||rect.bottom>innerHeight-65)element.scrollIntoView({block:'center'})
        }
        requestAnimationFrame(focus)
      }
    }
    function keys(e:KeyboardEvent){
      if(e.defaultPrevented || e.isComposing || e.keyCode===229 || e.repeat)return
      if(e.key.toLowerCase()==='k' && (e.metaKey || e.ctrlKey)) {
        if(e.target instanceof Element&&e.target.closest('dialog.judgment,dialog.chartZoomDialog'))return
        e.preventDefault()
        lookup()
      }
    }
    window.addEventListener('popstate',back)
    window.addEventListener('keydown',keys)
    return ()=>{window.removeEventListener('popstate',back);window.removeEventListener('keydown',keys)}
  },[snapshot,loading,error,panel,action,tab,story])
  useEffect(()=>{
    if(!message) return
    const timer = setTimeout(()=>notify(''),receipt?.text===message?6500:2600)
    return ()=>clearTimeout(timer)
  },[message,receipt])
  function changeView(issue:string|null) {
    if(issue===null){select({},'overview');return}
    const params = new URLSearchParams(filter)
    params.set('daily','1')
    if(issue)params.set('edition',issue)
    const query = '?'+params
    destination(query)
    if(issue===edition)restore(n=>n+1)
    setQuestion('')
    setGuideDirty(false)
    setEdition(issue)
    open(null)
    window.scrollTo(0,0)
  }
  function prepare(metric:Metric){
    const missing=!headlineMetric(metric)&&economies.some(e=>e.cards.some(c=>c.indicator_id===metric&&c.latest&&!c.points.length))
    if(missing || loading || error || Date.now()>=expiry)load(metric)
  }
  function setAnnual(p:URLSearchParams,next:Filter,explicit=false){
    const c=economies.find(v=>v.iso===next.country)?.cards.find(v=>v.indicator_id===next.metric)
    if(c?.latest?.frequency!=='annual'||p.has('cmp_from'))return
    const intent=(explicit&&readAnnual(new URLSearchParams(location.search))?.intent)||'mean'
    if(next.range==='All'){writeAnnual(p,{intent});return}
    const span=!explicit&&calendar?{from:calendar.slice(0,4),through:calendar.slice(5)}:completeYears(+snapshot.retrieved.slice(0,4),parseInt(next.range))
    if(!span)return
    p.delete('range')
    p.delete('opt_basis')
    p.set('cmp_from',span.from)
    p.set('cmp_through',span.through)
    writeAnnual(p,{intent,timeMode:'calendar'})
  }
  function select(patch:Partial<Filter>,target:Page=daily?'overview':page,other?:string,trigger?:string){
    // Child controls can replace the current history entry without a parent render.
    const params=new URLSearchParams(location.search)
    const {next,query:raw}=selectionRoute({
      params,filter,page,daily,independent,economies,source:sourceFields(params),
      interval:activeSeries&&interval?.custom
        ?{dates:[interval.start.period,interval.end.period],annual:card.latest?.frequency==='annual'}:undefined,
    },patch,target,other)
    const route=new URLSearchParams(raw)
    if(target==='comparison'&&(patch.range||!comparing&&!params.has('return_cmp_from')&&!params.has('return_mp_v')))setAnnual(route,next,!!patch.range)
    route.delete('opt_calendar')
    if(target==='overview'||target==='country'){
      const annual=economies.find(e=>e.iso===next.country)?.cards.find(c=>c.indicator_id===next.metric)?.latest?.frequency==='annual'
      if(annual&&next.range!=='All'){
        const span=completeYears(+snapshot.retrieved.slice(0,4),parseInt(next.range))
        if(patch.range)route.delete('opt_interval')
        if(span&&(patch.range||!singleSeries&&!comparing))route.set('opt_calendar',span.from+'-'+span.through)
        else if(calendar)route.set('opt_calendar',calendar)
      }
    }
    const query='?'+route
    if(target!==page||next.country!==filter.country||independent)restore(n=>n+1)
    setQuestion('')
    setGuideDirty(false)
    show(target)
    // Editing a comparison reached from another page must keep Back one step away.
    if(comparing&&target==='comparison'&&history.state?.compareFrom&&!overlay()&&!linkedPanel()){
      history.replaceState(history.state,'',query)
    }else destination(query,null,trigger)
    if(next.metric!==filter.metric || Date.now()>=expiry)prepare(next.metric)
    setEdition(null)
    setFilter(next)
    open(null)
    if(!patch.range) window.scrollTo(0,0)
  }
  function findReport(){
    const target=document.getElementById('study-save')??document.getElementById('review-report')
    if(!target)return navigate(reviewRoute)
    dismissThen(()=>asking||csv?.local?switchLab('report'):visitSection(target.id))
  }
  function visit(target:Destination){
    if(target==='research'&&tab&&!panel)return switchLab('ask')
    if(target==='story')return navigate(homeHref)
    if(target==='desk')return showDesk('desk')
    if(target==='journal')return navigate(journalRoute)
    if(target==='guide')return navigate('?page=research&guide=1&country='+country)
    if(target==='review')return navigate(reviewRoute)
    if(target==='daily')return changeView(edition ?? '')
    if(target==='overview')return select({metric:firstExploreMetric(economy.cards)},target)
    select({},target,undefined,target==='comparison'?'aside [data-shortcut=comparison]':undefined)
  }
  function find(patch:Partial<Filter>){
    // Searching for a measure keeps the comparison. An explicit economy opens
    // its own data without replacing the user's comparison with a new group.
    select(patch,singleSeries||(comparing&&!patch.country)?page:'overview')
  }
  function runQuick(intent:QuickAction){
    if(intent.kind==='saved')return showDesk('saved')
    if(intent.kind==='ranking'){
      select(card.latest&&card.latest.unit!=='constant_local_currency'?{}:{metric:'unemployment_rate'},'overview')
      jumpToRank(true)
    }
    if(intent.kind==='sofr'){
      const p=new URLSearchParams({daily:'1',series:'SOFR'})
      if(edition)p.set('edition',edition)
      navigate('?'+p)
    }
    if(intent.kind==='pair'){
      const p=new URLSearchParams({page:'comparison',country:intent.first.iso,peer:intent.second.iso,
        metric:intent.metric??metric,range})
      setAnnual(p,{...filter,country:intent.first.iso,metric:intent.metric??metric})
      if(!intent.metric)p.set('catalog','1')
      navigate('?'+p)
    }
    if(intent.kind==='compare')visit('comparison')
  }
  function openEconomy(patch:Partial<Filter>){
    select(patch,singleEconomy?page:'overview')
  }
  async function pin() {
    const text=(await toggleCountry(country))?(isPinned?'Removed from watchlist':'Added to watchlist'):'Watchlist updated for this session only'
    receiptFor({text,iso:country,restore:isPinned})
    notify(text)
  }
  const localAddress=!hosted
  const copyHint=localAddress?(zh?'复制本机链接，仅在这台电脑打开':'Copy a link for this device only'):tr("Copy page and applied filters")
  async function copy(){
    setActionError('')
    notify('')
    try {
      const current=new URLSearchParams(location.search)
      const link=current.has('plan')?guideRoute(current,economies.map(e=>e.iso)):null
      if(link && link.status!=='valid')return
      if(current.has('okun')&&!readOkun(current,economies.map(e=>e.iso))){
        setActionError(zh?'请先核对研究条件。':'Check the study settings first.')
        return
      }
      const year=overview&&activeSeries?.metric==='unemployment_rate'?jobYear(current,country):undefined
      const trend=year&&activeSeries?'?'+new URLSearchParams({page:'overview',...activeSeries,job_year:String(year)}):null
      const profileYear=current.get('page')==='country'&&document.querySelector<HTMLSelectElement>('.profileCalendar select')?.value
      const publicView=comparing?comparisonLink(current,filter,economies):
        singleSeries&&activeSeries?trend||'?'+new URLSearchParams({page,...activeSeries,
          ...(profileYear?{opt_profileYear:JSON.stringify(profileYear)}:{})}):null
      const query=comparing||singleSeries?chartLink(publicView,snapshot.batch_id):link?.href || location.search || '?'+new URLSearchParams(filter)
      if(!query){setActionError(zh?'请先修正比较条件。':'Check the comparison settings before copying.');return}
      await navigator.clipboard.writeText(location.origin+location.pathname+query)
      const copied=localAddress?(zh?'已复制本机链接，仅在这台设备运行服务时可用。':'Link copied. Open it on this device while the service is running.'):(zh?'链接已复制。':'Link copied.')
      notify(copied+(chartPage?(zh?'按打开时的数据重读，不含个人判断。':' Opens current data without personal judgments.') : ''))
    } catch {setActionError('Copy the link from your address bar')}
  }
  function download(){
    if(!activeSeries)return
    setActionError('')
    notify('')
    try {
      const a = document.createElement('a')
      const url = URL.createObjectURL(new Blob([encodeCsv(snapshot,country,exportCard,range)],{type:'text/csv;charset=utf-8'}))
      a.href=url
      a.download=[country,card.indicator_id,...(interval?.custom?[interval.start.period,interval.end.period]:[range])].join('-')+'.csv'
      setTimeout(()=>URL.revokeObjectURL(url),1000)
      a.click()
      notify('CSV download requested')
    } catch {setActionError('Could not start the download. Try again.')}
  }
  const alternative=metric==='policy_rate'?'policy_rate_international':metric==='gdp_real_level_usa'?'gdp_real_level':null
  const missingSeries=!!card.latest && !card.points.length
  const confirmation=receipt&&message===receipt.text?receipt:null
  const feedback=actionError ? <div role="alert" className="actionError notice">{tr(actionError)}</div>
    : confirmation ? <div role="status" className="toast savedAction">
      {tr(message)} · {tr(economies.find(e=>e.iso===(confirmation.iso??confirmation.indicator?.country))?.name??'')}
      {confirmation.indicator&&' · '+tr(metrics[confirmation.indicator.metric].label)+' · '+metricRange(confirmation.indicator,tr)}
      <button onClick={()=>{notify('');showDesk('saved')}}>{zh?'查看列表':'View list'}</button>
      <button onClick={async()=>{
        const {indicator,iso,restore}=confirmation
        notify('')
        if(indicator)await removeIndicator(indicator)
        if(iso)await editDesk(d=>d.countries.includes(iso)===restore?d:
          {...d,countries:restore?[...d.countries,iso]:d.countries.filter(c=>c!==iso)})
      }}>{zh?'撤销':'Undo'}</button>
    </div>
    : message && <div role="status" className="toast">{tr(message)}</div>
  const showDetails=panel==='table'||panel==='sources'
  const copyLink=<button className="secondary copy" title={copyHint}
    aria-label={copyHint} disabled={!!invalid.length||badPeer||(singleSeries&&!activeSeries)} onClick={copy}><Link2 size={17}/>{asking&&(zh?'复制本页链接':'Copy page link')}</button>
  const catalogCopy=!singleSeries&&!independent&&!csv?.local&&!asking&&copyLink
  const footerSnapshot=display.local&&!error
  const dataStatus=<DataStatus snapshot={snapshot} display={display} date={snapshotDate} available={available&&!loading} loading={loading} error={error} retry={refresh}/>
  const navigation=<Sidebar snapshotDate={snapshotDate} dataLabel={display.label} saved={saved} economies={economies}
    current={current} singleSeries={singleSeries} singleEconomy={singleEconomy} activeCountry={activeCountry}
    visit={visit} open={kind=>kind==='sources'?showOverlay(kind):open(kind)} openEconomy={openEconomy}/>
  const exploreLinks=overview&&<div className="dataModes exploreLinks" role="group" aria-label={zh?'切换视图':'Switch view'}>
    {(['country','comparison'] as const).map(key=>{
      const [name,Icon]=pages[key]
      return <button key={key} data-view={key} aria-label={tr(name)} onClick={()=>select({},key,undefined,'.exploreLinks [data-view=comparison]')}>
        <Icon size={15}/>{zh?tr(name):key==='country'?'Profile':'Compare'}{key==='comparison'&&interval?.custom&&
          <small>{card.latest?.frequency==='annual'?interval.start.period.slice(0,4)+'–'+interval.end.period.slice(0,4):tr(range)}</small>}</button>
    })}
  </div>
  const changes=activeSeries&&interval&&<ChangeFinder card={card} range={range} interval={interval} setDates={setDates}/>
  const countryBar=singleSeries&&<div className="countryBar between">
    <div className="countryName">
      <h1 aria-label={overview?tr(metrics[metric].label)+' · '+tr(economy.name):undefined}><button aria-haspopup="dialog" onClick={()=>open('country')}><Flag iso={country}/>{tr(economy.name)}<ChevronDown size={21}/></button></h1>
      <button className="icon star" aria-label={tr(isPinned?'Remove from watchlist':'Add to watchlist')} onClick={pin} aria-pressed={isPinned}>
        <Star size={19} fill={isPinned?'currentColor':'none'}/>
      </button>
    </div>
    {!shortPhone&&exploreLinks}
    <div className="actions">
      {overview && activeSeries && <button className="secondary saveMetric" onClick={bookmark}
        data-saved={bookmarked} title={saveLabel} aria-label={saveLabel} aria-haspopup={bookmarked?'dialog':undefined}>
        <Bookmark size={16} fill={bookmarked?'currentColor':'none'}/>
        <span>{bookmarked?tr('View saved'):saveLabel}</span>
      </button>}
      {current==='country'&&(['provenance','briefing'] as const).map(key=>{
        const [name,Icon]=pages[key]
        return <button type="button" className="secondary dataTool" key={key} data-view={key} title={tr(name)} aria-label={tr(name)} onClick={()=>select({},key)}>
          <Icon size={16}/><span>{tr(name)}</span>
        </button>
      })}
      {copyLink}
      {overview && <button className="secondary export" aria-label={tr("Export CSV")} onClick={download} disabled={!activeSeries}><Download size={16}/><span>{interval?.custom?(zh?'导出区间 CSV':'Export period CSV'):tr("Export CSV")}</span></button>}
    </div>
  </div>
  // Keep editors mounted across tab changes. Only a new history entry or
  // study version resets the corresponding draft.
  function renderResearch(){
    if(source)return <EvidenceStudy key={entry} snapshot={snapshot}/>
    if(review)return <Review key={entry}/>
    if(journal)return <Journal snapshot={snapshot}/>
    return <>
      {!tab&&<StudyGuide key={'guide'+entry} snapshot={snapshot} filter={filter} question={question}
        onChart={text=>{chartParent.current={text,url:location.href}}}
        onGuideChange={onGuideChange} onAsk={ask}/>}
      {tab&&<StudyHome key={'home'+entry+country} snapshot={snapshot} filter={filter}
        focusQuestion={asking&&action?.target==='ask'?action:undefined}
        resumePair={resumePair} resumeFactors={!!factors}
        onStart={tool=>{
          if(tool==='pair'||tool==='factors')return switchLab(tool,{local:false})
          const selector='#analyze-'+tool
          if(tool==='overview')history.replaceState({...history.state,restoreCompare:{selector,y:scrollY}},'')
          select({},tool,undefined,selector)
        }} onAsk={ask}/>}
      {csv&&<LocalTools snapshot={snapshot} country={country} zh={zh} flow={csv}/>}
      {asking&&<StudyExamples snapshot={snapshot} filter={filter} onFactors={example=>switchLab('factors',{example})}/>}
      {tab&&factors&&<div hidden={!multiple}>
        <StudyGuide key={entry} snapshot={snapshot} filter={filter} factorSearch={factors} onPair={()=>switchLab('pair',{local:false})}/>
      </div>}
      {tab==='cases'&&<CaseLibrary key={entry+country} country={country} snapshot={snapshot}
        backLabel={backLabel} leave={()=>previous?history.back():switchLab('ask')}
        openCase={caseId=>switchLab('cases',{caseId})}/>}
      {tab&&pairMounted&&<div className="pairPanel" hidden={routeTab!=='pair'}>
        <Research key={entry+'-'+(action?.pairVersion??0)} snapshot={snapshot} filter={filter} openStudy={navigate}
          openCases={()=>switchLab('cases')} action={csv?.local?undefined:action}/>
      </div>}
      {studio&&tab!=='cases'&&<div className="jResearchLinks"><DefaultPage/><JournalLink/>{asking&&copyLink}<div className="reviewLink"><a href={reviewRoute}><FolderHeart size={16}/>{zh?'复核或比较研究 ZIP':'Verify or compare research ZIPs'}</a></div></div>}
    </>
  }

  function renderOverview(){
    if(missingSeries)return <p role="status">{tr(loading?'Loading observations…':'Series unavailable in this batch.')}</p>
    if(!interval)return null
    return <>
      {interval.invalid&&<p className="notice" role="status">{zh?'链接中的区间不可用，已显示当前范围。':'The linked dates are unavailable. Showing the current range.'}
        <button onClick={()=>setDates(null)}>{zh?'清除无效区间':'Clear unavailable dates'}</button>
      </p>}
      {features.A&&activeSeries&&<SeriesExecutive iso={country} name={economy.name} card={card} points={interval.points}/>}
      {!features.A&&!shortPhone&&changes}
      <div className="charts" key={snapshot.batch_id+country+card.indicator_id}>
        <Lead studyYear={jobYear(params,country)} card={card} range={range} setRange={r=>select({range:r})} showData={()=>showOverlay('table')} showSource={()=>showOverlay('sources')}
          interval={interval} setDates={setDates}/>
        {!features.A&&shortPhone&&changes}
        <IntervalPanel other={other} choose={chooseOther} card={card} economy={economy} interval={interval} setDates={setDates}/>
      </div>
      {features.A&&changes}
      <ReferenceSeries batch={queryId(snapshot)} country={country} metric={card.indicator_id}/>
      {shortPhone&&exploreLinks}
      <div className="dataAccess">
        {activeSeries&&<SaveView key={metricKey(activeSeries)} batch={snapshot.batch_id} link={()=>'?'+new URLSearchParams({page:'overview',...activeSeries})}/>}
        <Inventory snapshot={snapshot} country={country} zh={zh}/>
      </div>
      {activeSeries&&<ChartDesk other={other} choose={chooseOther} key={'desk-'+country+metric} snapshot={snapshot} economy={economy} card={card} points={interval.points} ask={query=>showOverlay('search',query)}/>}
      <Across key={country+metric} card={card} interval={interval} economy={economy} economies={economies}
        select={iso=>select({country:iso})} compare={()=>select({metric:card.indicator_id},'comparison')}/>
      <section className="otherMeasures">
        <h2>{tr(economy.name)} · {zh?'其他核心指标':'Other key indicators'}</h2>
        <div className="tiles">{coreCards(economy.cards).filter(c=>c!==card).slice(-3).map(c=>
          <Tile key={c.indicator_id} card={c} range={range} select={()=>select({metric:c.indicator_id})}/>)}</div>
      </section>
    </>
  }

  function renderPage(){
    const validFilters=!invalid.length
    switch(page){
      case 'overview':return renderOverview()
      case 'research':return renderResearch()
      case 'briefing':return <Briefing snapshot={snapshot} filter={filter}
        select={(patch,to)=>to==='daily'?changeView(''):select(patch,to)}/>
      case 'provenance':return <Provenance key={entry} snapshot={snapshot} filter={filter} select={select}/>
      case 'country':return <Country key={entry} snapshot={snapshot} filter={filter} select={select}
        validFilters={validFilters} onCompare={iso=>select({},'comparison',iso)}/>
      case 'comparison':return <Comparison key={entry} snapshot={snapshot} filter={filter} select={select}
        validFilters={validFilters} ask={query=>showOverlay('search',query)}/>
    }
  }

  return <div data-page={story?'story':daily?'daily':page} data-research-nav={labNav?'true':undefined} data-studio={studio?tab:undefined} className={'app'+(compact?' compact':'')} onClick={localLink}>
    <aside id="workspace-sidebar">
      <a className="brand" href={homeHref} aria-label={brandLabel}>{logo}</a>
      <div className="editionMark"><span>MacroPulse {features.A?'4.7':'4.0'}</span>{!editionOnline&&!display.local&&<span>{cached?'CACHE':'LOCAL'}</span>}</div>
      {navigation}
    </aside>
    <main>
      <header>
        <div className="heading">
          <button className="icon railToggle" aria-controls="workspace-sidebar" aria-expanded={!compact}
            aria-label={tr("Toggle sidebar")} onClick={toggleSidebar}><PanelLeft size={18}/></button>
          <button className="icon mobile" aria-haspopup="dialog" aria-label={tr("Open menu")} onClick={()=>showOverlay('nav')}><Menu size={21}/></button>
          <a className="mobile brand" href={homeHref} aria-label={brandLabel}>{logo}</a>
          {!story&&<a className="headerHome" href={homeHref} aria-label={homeLabel}><House size={16}/>{zh?'首页':'Home'}</a>}
          {singleSeries||story||daily?<span className="crumb">{title}</span>:<h1 className="crumb">{title}</h1>}
        </div>
        {labNav&&<div className="labMenu" role="group" aria-label={zh?'分析工具':'Analysis tools'}>
          {labTabs.map(key=><button key={key} type="button" data-lab={key}
            aria-pressed={key===(tab??'ask')} onClick={()=>switchLab(key)}>{tabNames[key][zh?0:1]}</button>)}
        </div>}
        <div className="headerTools">
          {labNav&&<a className="labJournal" href={journalRoute}>{zh?'我的判断':'My judgments'}</a>}
          {daily && <button className="readerBack" aria-label={tr("返回概览")} title={tr("返回概览")} onClick={()=>changeView(null)}>
            <ArrowLeft size={16}/><span>{tr("返回概览")}</span>
          </button>}
          <button className="search" aria-haspopup="dialog" aria-keyshortcuts="Meta+k Control+k" aria-label={tr(daily?'搜索日报资料':'Quick search')} onClick={lookup}><Search size={17}/><span>{daily?tr('搜索日报资料'):zh?'查 GDP、物价、就业或提问':'GDP, prices, jobs or a question'}</span><kbd>{/Mac/.test(navigator.platform)?'⌘':'Ctrl'} K</kbd></button>
          <LanguageSwitch/>
        </div>
      </header>
      <div className="canvas">
        {comparing&&history.state?.compareFrom&&<button className="returnFromComparison" onClick={()=>history.back()}>
          <ArrowLeft size={15}/>{zh?'返回':'Back to '}{history.state.compareFrom==='overview'?(zh?'数据探索':'data exploration'):
            history.state.compareFrom==='story'?(zh?'首页专题':'home study'):history.state.compareFrom==='country'?(zh?'国家概况':'country profile'):(zh?'提问与分析':'Ask & analyze')}
        </button>}
        {story&&error&&<p className="notice" role="alert">{tr(error)} <button type="button" disabled={loading} onClick={refresh}>{tr('Retry')}</button></p>}
        {unavailable?<section className="notice" role="alert">
          <h2>{zh?'请重新选择经济体':'Choose an economy again'}</h2>
          <p>{zh?'当前批次无法匹配所选经济体。已暂停导出和收藏。':'The selected economy is unavailable in this batch. Export and saving are paused.'}</p>
          <button type="button" className="secondary" onClick={()=>open('country')}>{tr('Select economy')}</button>
          <button type="button" className="secondary" disabled={loading} onClick={refresh}>{display.reload}</button>
        </section>:story?<div className="storyPage">
          {params.has('match')?<Deferred view="match"><CrossStudy snapshot={snapshot}/></Deferred>:<>
          {history.state?.fromCross&&<button className="returnFromComparison" onClick={()=>history.back()}>← {zh?'返回同年对照':'Back to comparison'}</button>}
          <Resume snapshot={snapshot}/>
          <Deferred view="story"><Story ask={(query,example)=>showOverlay('search',query,example)} loading={loading} key={params.get('layout')==='partial'?'partial':'full'} snapshot={snapshot} recent={recent}/></Deferred></>}
        </div>:edition!==null?<DailySlot><Deferred view="daily"><Daily snapshot={snapshot} key={edition+':'+entry} onSearchAll={query=>showOverlay('search',query)} onResearch={(ref,id)=>navigate(evidenceHref(ref,id))} actions={reader} edition={edition} choose={changeView} openDesk={()=>visit('desk')} economies={economies} visit={(country,metric,to='overview')=>select(metric?{country,metric}:{country},to)}/></Deferred></DailySlot>:<>
        {!independent&&(invalid.length>0||badPeer)&&<p role="alert" className="notice">
          {zh?'链接中的条件无效或重复，请核对当前显示的默认值。':'Invalid or repeated link options. Review the displayed defaults.'} {invalid.join(' · ')} {badPeer?'peer / group':''}
        </p>}
        {!independent&&shared&&<p className={shared[0]===snapshot.batch_id.slice(0,12)?'sharedSample':'notice'} role="status">
          {zh?'原图样本':'Original sample'} · {sampleText(shared,params,zh,card.latest?.frequency,sharedCount??0)} · {shared[0]} · {shared[0]!==snapshot.batch_id.slice(0,12)?
            zh?'批次已变，请重新核对。':'Batch changed. Recheck observations.':zh?'同批':'Same batch'}
        </p>}
        {linkedStudy&&<div className="sourceBanner"><span>{zh?'年度背景按当前版本回算，不能代表原刊当时所知。':'Annual context uses current data. Availability at publication is unverified.'}</span>
          <a href={dailyHref(params.get('edition')??'','entry',params.get('record')??'')}>{zh?'回到原资料':'Return to source'}</a></div>}
        {independent?<div className="sourceTools">
          {history.state?.fromAnalysis?<button className="labReturn" onClick={()=>history.back()}><ArrowLeft size={16}/>{zh?'返回提问与分析':'Back to Ask & analyze'}</button>:
           multiple?<button className="labReturn" onClick={()=>previous?history.back():switchLab('ask')}><ArrowLeft size={16}/>{backLabel}</button>:
            <a href={'?page=research&country='+filter.country}><ArrowLeft size={15}/>{zh?'返回提问与分析':'Back to Ask & analyze'}</a>}
          {showBatch&&<button className="secondary" onClick={copy} title={copyHint}
            disabled={guideDirty||applied?.status==='invalid'}><Link2 size={16}/>
            {applied?.status==='valid'?(zh?'复制研究条件':'Copy study settings'):tr('Copy local link')}</button>}
          {guideDirty&&<span role="status">{zh?'请先确认研究条件，再复制链接。':'Confirm the study settings before copying the link.'}</span>}
          {!guideDirty&&applied?.status==='valid'&&<small>
            {applied.plan.country}{applied.plan.topic==='economies'&&' / '+applied.plan.peer} · {applied.plan.period?.from||'…'}{applied.plan.period?.from===applied.plan.period?.through&&applied.plan.period?.from?'':'–'+(applied.plan.period?.through||(zh?'最新':'latest'))}
            {' · '}{zh?'仅复制条件，重开时按当时的数据批次读取。':'Settings only. Reopening uses the data available then.'}
          </small>}
        </div>:!overview&&countryBar}
        {source&&page!=='research'&&<BackgroundNote/>}
        {showBatch&&(chartPage||!footerSnapshot||catalogCopy)&&<div className="catalogBar">
          {chartPage && <MetricChoice country={country} interval={card.latest?.frequency==='annual'?interval??undefined:undefined} explorer={overview} key={page+country+entry} cards={catalog?.cards??economy.cards} catalog={catalog}
            group={()=>counterpart(new URLSearchParams(location.search),country,economies).group}
            metric={metric} choose={id=>select({metric:id})}/>}
          {overview&&countryBar}
          {chartPage && !overview && <div className="scope" role="group" aria-label={tr("Time range")}>
            {(['5Y','10Y','All'] as const).map(r=><button key={r} aria-pressed={compareYears?params.get('mp_time')==='calendar'&&+compareYears.through- +compareYears.from+1===parseInt(r):compareYears===undefined&&r===range}
              onClick={()=>{if(!comparing||compareYears!==undefined||r!==range||invalid.length||card.latest?.frequency==='annual')select({range:r})}}>{tr(r)}</button>)}
          </div>}
          {!footerSnapshot&&dataStatus}
          {catalogCopy}
        </div>}
        {calendar&&<small>{zh?'完整日历年':'Complete calendar years'} · {calendar}</small>}
        {singleSeries&&params.has('opt_calendar')&&!calendar&&<p role="alert">{zh?'日历年无效，请重选范围。':'Invalid annual dates. Reselect the range.'}</p>}
        {!showDetails && actionError && feedback}
        {showBatch && cached && !error && <p className="notice">{zh?'可继续查阅已保存的数据。连接恢复后点“重试”。':'Browse saved data and retry when reconnected.'} {tr(snapshot.warning)} {tr("Showing the last saved batch from")} {tr(snapshotDate)}. {zh?'该日期为读取日，实际观测期见图表。':'This is the read date. See each chart for the observation period.'}</p>}
        {temporary&&overview&&<p role="status" className="notice">{zh?'当前修改仅保存在此标签页，关闭前请导出备份。':'Changes only persist in this tab. Export before closing.'} <button onClick={()=>showDesk('saved')}>{zh?'打开工作台':'Open workspace'}</button></p>}
        {showBatch && error && <p className="notice" id="batchError" role="alert">{zh?'可继续查看上一次成功读取的图表。':'The previous charts remain available. '}{tr(error)} {cached&&tr(snapshot.warning)} {tr("Previous batch from")} {tr(snapshotDate)}.</p>}
        {showBatch&&!snapshot.frozen&&(cached||error)&&<p className="notice">
          {zh?'距读取约 ':'Read about '}{Math.max(0,Math.floor((Date.now()-Date.parse(snapshot.retrieved))/60000))}{zh?' 分钟':' min ago'}
          {overview&&card.latest&&' · '+(zh?'观测期 ':'Observation ')+card.latest.period}
        </p>}
        {overview && fallback && <p role="status" className="notice">{zh ? tr(economy.name)+'暂无「'+tr(metrics[metric].label)+'」数据。已保留所选指标，可切换经济体或选择其他指标。' : metrics[metric].label+' is unavailable for '+economy.name+'. Your selection is preserved. Choose a different economy or indicator.'}
          {alternative&&economy.cards.some(c=>c.indicator_id===alternative&&c.latest)&&
            <button onClick={()=>select({metric:alternative})}>{zh?'查看':'View '}{tr(metrics[alternative].label)}</button>}
        </p>}
        <Deferred view={page}>{renderPage()}</Deferred>
        {showBatch&&<footer>
          {singleSeries && (!overview || !card.latest) && <div className="seriesContext">
            <span>{tr(economy.name)} · {tr(card.title)}</span>
            <SeriesTools card={card} disabled={missingSeries} showData={()=>showOverlay('table')} showSource={()=>showOverlay('sources')}/>
          </div>}
          <div className="snapshotStamp">
            {footerSnapshot?dataStatus:<><Database size={14}/> {editionOnline?tr(display.label):zh?'数据快照':'Data snapshot'} · {snapshotDate} · </>}
            {editionOnline?snapshot.batch_id.slice(0,12):display.version}
            {overview && <a className="classicLink" href={'/classic/?'+new URLSearchParams({origin:'overview',...filter,
                ...(interval?.custom?{opt_interval:interval.start.period+','+interval.end.period}:{}),lang:zh?'zh':'en'})}>{zh?'经典界面':'Classic dashboard'}</a>}
          </div>
        </footer>}
        {hosted&&<SiteInfo snapshot={snapshot}/>}
        </>}
      </div>
    </main>
    <div className="phoneBar" role="navigation" aria-label={zh?'常用功能':'Shortcuts'}>
      {shortcuts.map(([target,cn,en])=>{
        const Icon=destinations[target][1]
        const section=panel==='desk'||panel==='saved'?'desk':current==='journal'?'research':
          current==='country'||current==='comparison'||current==='provenance'||current==='briefing'?'overview':current
        return <button key={target} data-to={target} aria-current={section===target?'page':undefined}
          aria-haspopup={target==='desk'?'dialog':undefined}
          onClick={()=>visit(target)}><Icon size={20}/>{zh?cn:en}</button>
      })}
    </div>
    {(panel==='desk'||panel==='saved'||(overlay()&&linkedPanel()))&&<Dialog kind="desk" title={tr(panels.desk)} close={dismissPanel}>
      <Deferred view="desk"><Desk initialPanel={panel==='saved'||history.state?.deskTab==='saved'?'indicators':'pins'} snapshot={snapshot} filter={activeSeries}
        refreshing={loading} refreshFailed={!!error} close={dismissPanel} refresh={()=>load(metric,true)}/></Deferred>
    </Dialog>}
    {panel && panel!=='desk'&&panel!=='saved'&&<Dialog key={panel} kind={panel} title={tr(panels[panel])} close={dismissPanel}>
      {panel==='nav' ? <><ThemePreference zh={zh}/>{navigation}</> : panel==='country' || panel==='search' ?
        <Picker snapshot={snapshot} scope={chartPage?filter:undefined} onQuestion={ask} metric={chartPage?metric:undefined} economies={economies} economy={economy} activeCountry={activeCountry}
          catalog={catalog} visit={visit} findReport={findReport} runQuick={runQuick} onEdit={edit} initialQuery={panel==='search'?lookupDraft:''} select={panel==='search'?find:openEconomy} search={panel==='search'}/> :
        unavailable?<p role="alert">{zh?'请先重新选择经济体。':'Choose an economy again.'}</p>:
        <>{feedback}<Details snapshot={snapshot} economy={economy} card={exportCard} range={range} custom={interval?.custom} source={panel==='sources'} download={download} cached={cached}/></>}
    </Dialog>}
    {!showDetails && !actionError && feedback}
  </div>
}
