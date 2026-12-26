import { Flag } from './Flag.tsx'
import {initialMetric, explore, counterpart, rememberFilter, carryComparison, carryCalendar, comparisonLink} from './exploration.ts'
import {calendarWindow} from './comparisonModel.ts'
import {labTab,labTabs,tabNames,useLabTabs} from './labTabs.ts'
import {guideRoute} from './guideRoute.ts'
import {visitSection} from './StudyFields.tsx'
import { useLanguage, LanguageSwitch, LanguageProvider } from './Language.tsx'
import { ThemeProvider, ThemePreference } from './ThemeSwitch.tsx'
import { Fragment, useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Bookmark, House, FolderHeart, RefreshCw, ArrowLeft, ArrowRight, ChevronDown, Database, Download, Link2, Menu, PanelLeft, Globe2, Search, Star } from 'lucide-react'
import { encodeCsv, headlineMetric, metrics, queryId, type Metric, resolve, type Filter, type Snapshot } from './model.ts'
import { MetricChoice } from './MetricChoice.tsx'
import { Across, Lead, SeriesTools, Tile } from './Overview.tsx'
import {IntervalPanel} from './IntervalPanel.tsx'
import {exploreInterval,type Dates} from './exploreInterval.ts'
import { Details, Dialog, Picker } from './Panels.tsx'
import type {QuickAction} from './lookup.ts'
import './refinements.css'
import './style.css'
import { readEdition, dailyHref } from './dailyModel.ts'
import { Daily, type ReaderActions } from './Daily.tsx'
import { DailyFrame, DailySlot } from './DailyFrame.tsx'

import { editDesk, removeIndicator, saveIndicator, useCountries, useDesk } from './desk.ts'
import { defaultCountries, metricKey, metricRange, type SavedFilter } from './deskModel.ts'
import { Review, reviewRoute } from './Review.tsx'
import { BackgroundNote, EvidenceStudy, evidenceHref, hasSource, sourceFields } from './EvidenceStudy.tsx'
import { request } from './request.ts'
import {BatchRecovery} from './api.ts'
import './chartTools.css'
import './workspace.css'
import './night.css'
import {Journal} from './JournalView.tsx'
import {JournalLink, journalRoute} from './JudgmentCard.tsx'
import './judgment.css'
import {Story,DefaultPage} from './Story.tsx'
import {jobYear,lastStoryHref} from './storyRoute.ts'
import './design.css'
import { destinations, pages, sections, shortcuts, type Destination, type Page } from './navigation.ts'
import { comparisonCatalog, coreCards } from './metricIndex.ts'
import './experience.css'
import './explore.css'
import './select.css'
import './labMenu.css'

import {Deferred,loadView} from './Deferred.tsx'

const Country=loadView(()=>import('./Compare.tsx').then(m=>m.Country))
const Comparison=loadView(()=>import('./Compare.tsx').then(m=>m.Comparison))
const Research=loadView(()=>import('./Research.tsx').then(m=>m.Research))
const Provenance=loadView(()=>import('./Research.tsx').then(m=>m.Provenance))
const Briefing=loadView(()=>import('./DailyBrief.tsx').then(m=>m.Briefing))
const CaseLibrary=loadView(()=>import('./Research.tsx').then(m=>m.CaseLibrary))
const StudyHome=loadView(()=>import('./StudyGuide.tsx').then(m=>m.StudyHome))
const StudyGuide=loadView(()=>import('./StudyGuide.tsx').then(m=>m.StudyGuide))
const Desk=loadView(()=>import('./Desk.tsx').then(m=>m.Desk))
const currentMetric=()=>initialMetric(location.search)
const sidebarKey='macropulse.sidebar.compact.v1'

function view():Page{
  const params=new URLSearchParams(location.search)
  // Let the guide reject conflicting links before another view can run a query.
  if(params.has('plan'))return 'research'
  const page=params.get('page')
  return page && Object.hasOwn(pages,page)?page as Page:'overview'
}
function dashboardEdition(){
  return new URLSearchParams(location.search).has('plan')?null:readEdition()
}
const panels = {
  table:'Indicator details', sources:'Indicator details', country:'Select economy',
  search:'Quick search', nav:'MacroPulse',desk:'My workspace',saved:'My workspace'
}
type Panel = keyof typeof panels | null
type Overlay = 'nav'|'search'
function overlay():Overlay|null{
  const value=history.state?.mpOverlay
  return value==='nav'||value==='search'?value:null
}
function linkedPanel():Panel {
  return new URLSearchParams(location.search).get('panel')==='desk'?'desk':null
}
function deskParent():string{
  return linkedPanel()&&typeof history.state?.deskFrom==='string'?history.state.deskFrom:''
}
function deskQuery(href:string){
  return (new URL(href).search||'?story=jobs')+'&panel=desk'
}
// A selection consumes the temporary history entry, so Back reaches the source page.
function destination(query:string,state:unknown=null,trigger?:string){
  // Store only a public destination and focus marker. An unopened or shared
  // comparison has no parent. Never place a draft or personal note in a link.
  if(!state&&new URLSearchParams(query).get('page')==='comparison'&&view()!=='comparison'&&!linkedPanel()){
    const origin=new URLSearchParams(location.search)
    const from=!location.search||origin.has('story')?'story':view()
    if(['research','overview','country','story'].includes(from)&&readEdition()===null&&!origin.has('journal')){
      const selector=trigger??(from==='research'?'.economyOffer a':from==='story'?'.storyTypes a[href*="comparison"]':from==='country'?'.countryLead button':'.compareLink')
      state={compareFrom:from}
      const offer=from==='research'&&origin.get('guide')==='1'&&document.querySelector('.economyOffer a')
        ?query:undefined
      if(!overlay())history.replaceState({...history.state,restoreCompare:{selector,y:window.scrollY,offer}},'')
    }
  }
  if(overlay())history.replaceState(state,'',query)
  else if(location.search!==query)history.pushState(state,'',query)
}
function navigate(query:string){
  destination(query)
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
  const refreshLabel=tr(loading?'Refreshing…':error?'Retry':'Refresh data')
  const [expired,expire]=useState(false)
  useEffect(()=>{
    const ms=Date.parse(snapshot.retrieved)+900000-Date.now()
    expire(ms<=0)
    if(ms<=0)return
    const timer=setTimeout(()=>expire(true),ms)
    return ()=>clearTimeout(timer)
  },[snapshot.retrieved])
  const {economies} = snapshot
  const [filter,setFilter] = useState(()=>explore(location.search,economies).filter)
  const [edition,setEdition] = useState(dashboardEdition)
  const daily = edition!==null
  const [page,show] = useState(view)
  const [entry,restore] = useState(0)
  const [question,setQuestion] = useState('')
  const [lookupText,setLookupText]=useState('')
  const [rankTarget,jumpToRank]=useState(false)
  useEffect(()=>{
    if(!rankTarget)return
    const frame=requestAnimationFrame(()=>{visitSection('peer-ranking');jumpToRank(false)})
    return ()=>cancelAnimationFrame(frame)
  },[rankTarget])
  const [guideDirty,setGuideDirty]=useState(false)
  // replaceState edits the mounted guide but cannot edit a panel ahead of it.
  // Synchronize that panel only if Forward actually reopens it.
  const revisedParent=useRef('')
  const onGuideChange=useCallback((href:string,country:string,dirty:boolean)=>{
    if(location.search!==href){
      history.replaceState(history.state,'',href)
      revisedParent.current=location.href
    }
    setGuideDirty(dirty)
    setFilter(current=>({...current,country:country||current.country}))
  },[])
  const label=pages[page][0]
  const reader = useRef<ReaderActions>(null)
  const params=new URLSearchParams(location.search)
  const plan=params.has('plan')
  const applied=plan?guideRoute(params,economies.map(e=>e.iso)):null
  const story=!daily&&!plan&&(!location.search||params.get('story')==='jobs')
  const [homeHref,rememberHome]=useState(()=>lastStoryHref(economies))
  const homeLabel=tr(destinations.story[0])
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
  const catalog=comparing?comparisonCatalog(economies):undefined
  const title=story?(zh?'就业专题':'Labour study'):overview?(zh?'数据探索':'Explore data'):tr(daily?'每日宏观观察':journal?'My judgments':review?'Verify research ZIPs':label)
  useEffect(()=>{
    document.title='MacroPulse · '+title
  },[title])
  const [panel,open] = useState<Panel>(()=>overlay()??linkedPanel())
  const overlayOrigin=useRef(overlay()?location.href:'')
  const afterDismiss=useRef<(()=>void)|null>(null)
  function showOverlay(kind:Overlay,query=''){
    setLookupText(query)
    revisedParent.current=''
    overlayOrigin.current=location.href
    const state={...history.state,mpOverlay:kind}
    if(overlay())history.replaceState(state,'')
    else history.pushState(state,'')
    open(kind)
  }
  function lookup(){
    if(reader.current){
      if(overlay()){
        afterDismiss.current=()=>reader.current?.find()
        dismissPanel()
      }else{
        open(null)
        reader.current.find()
      }
    }else if(panel==='search')dismissPanel()
    else showOverlay('search')
  }
  function dismissPanel(){
    if(overlay()){history.back();return}
    if(linkedPanel()){
      if(history.state?.deskFrom){history.back();return}
      const url=new URL(location.href)
      url.searchParams.delete('panel')
      if(!url.search)url.searchParams.set('page','overview')
      history.replaceState(history.state,'',url)
    }
    open(null)
  }
  const deskOrigin=useRef(deskParent())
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
  const invalid=explore(location.search,economies).invalid
  const badPeer=overview&&counterpart(params,filter.country,economies).invalid
  const guide=page==='research'&&(plan||params.get('guide')==='1')
  const independent=page==='research'&&(guide||source||review||journal)
  const studio=current==='research'&&!independent
  const labNav=current==='research'&&!source&&!review
  const multiple=labNav&&guide&&!plan&&!params.has('policy')&&params.has('factors')
  const tab=studio||multiple?labTab(params):null
  const asking=tab==='ask'
  const hasStudy=params.has('opt_study')||params.get('fromPair')==='1'
  const {action,change:switchLab,restoreTab,pairMounted,factors,previous}=useLabTabs(entry,tab,filter,navigate)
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
    if(pendingRefresh.current!==snapshot && !error && !cached && !snapshot.warning)notify('Data refreshed')
    pendingRefresh.current=null
  },[snapshot,loading,error,cached])
  useEffect(()=>setActionError(''),[filter,panel,page,daily])
  const {economy,card:primary,fallback,missingCountry} = resolve(economies,filter)
  const unavailable=!independent&&!daily&&!story&&(missingCountry||invalid.includes('country'))
  const card=economy.cards.find(c=>c.indicator_id===filter.metric)??primary
  const {range,country,metric} = filter
  const activeCountry=singleEconomy||(story&&!invalid.includes('country'))?country:undefined
  const [,refreshInterval]=useState(0)
  const interval=overview?exploreInterval(card,range,params):null
  const activeSeries:SavedFilter|undefined=singleSeries&&!unavailable&&!invalid.length&&!fallback&&card.latest&&card.points.length&&!interval?.invalid
    ? interval?.custom?{...filter,opt_interval:interval.start.period+','+interval.end.period}:filter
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
  const watchlist = saved.flatMap(iso=>economies.filter(c=>c.iso===iso))
  const snapshotDate = new Date(snapshot.retrieved).toLocaleDateString(zh?'zh-CN':'en-US',{day:'numeric',month:'short',year:'numeric'})
  useEffect(()=>{
    function back(){
      // A menu/search history step must leave the mounted study and scroll position intact.
      const layer=overlay()
      const revised=revisedParent.current
      revisedParent.current=''
      if(location.href===overlayOrigin.current&&(layer||panel==='nav'||panel==='search')){
        if(layer&&revised){
          history.replaceState(history.state,'',revised)
          overlayOrigin.current=revised
        }
        open(layer??(linkedPanel()&&history.state?.deskTab==='saved'?'saved':linkedPanel()))
        const run=afterDismiss.current
        afterDismiss.current=null
        if(run&&!layer)requestAnimationFrame(run)
        return
      }
      overlayOrigin.current=layer?location.href:''
      // Keep the same mounted page while Back and Forward toggle its desk.
      if((panel==='desk'||panel==='saved')&&!linkedPanel()&&location.href===deskOrigin.current){
        open(null)
        return
      }
      if(!layer&&deskOrigin.current&&deskParent()===deskOrigin.current){
        if(revised){
          history.replaceState({...history.state,deskFrom:revised},'',deskQuery(revised))
          deskOrigin.current=revised
        }
        open(history.state.deskTab==='saved'?'saved':'desk')
        return
      }
      if(!layer&&!linkedPanel()&&restoreTab()){
        open(null)
        return
      }
      // A different page requires a full restoration, even with a desk on top.
      deskOrigin.current=deskParent()
      setQuestion('')
      setGuideDirty(false)
      open(layer??linkedPanel())
      setEdition(dashboardEdition())
      show(view())
      restore(n=>n+1)
      const next=explore(location.search,economies).filter
      if(new URLSearchParams(location.search).get('story')!=='jobs')prepare(next.metric)
      setFilter(next)
      const marker=history.state?.restoreCompare
      if(marker&&typeof marker.selector==='string'&&Number.isFinite(marker.y)){
        const target=view()
        let tries=0
        const focus=()=>{
          // A country view may canonicalize opt_peer before the first frame.
          if(view()!==target||history.state?.restoreCompare?.selector!==marker.selector||overlay()||linkedPanel())return
          const element=document.querySelector<HTMLElement>(marker.selector)
          const shifting=element?.closest('.storyPage')?.querySelector('.storyPlot[aria-busy=true]')
          if((!element||shifting)&&++tries<120){requestAnimationFrame(focus);return}
          if(!element)return
          element.focus({preventScroll:true})
          window.scrollTo(0,marker.y)
          const rect=element.getBoundingClientRect()
          if(rect.top<0||rect.bottom>innerHeight-65)element.scrollIntoView({block:'center'})
        }
        requestAnimationFrame(focus)
      }
    }
    function keys(e:KeyboardEvent){
      if(e.isComposing || e.repeat)return
      if(e.key.toLowerCase()==='k' && (e.metaKey || e.ctrlKey)) {
        e.preventDefault()
        lookup()
      }
    }
    window.addEventListener('popstate',back)
    window.addEventListener('keydown',keys)
    return ()=>{window.removeEventListener('popstate',back);window.removeEventListener('keydown',keys)}
  },[snapshot,loading,error,panel,action,tab])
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
    if(missing || loading || error || Date.now()-Date.parse(snapshot.retrieved)>900000)load(metric)
  }
  function select(patch:Partial<Filter>,target:Page=daily?'overview':page,other?:string,trigger?:string){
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
    const currentRoute=new URLSearchParams(location.search)
    if(!daily && target===page&&!independent){
      for(const [k,v] of currentRoute){
        if(!k.startsWith('opt_')||k==='opt_group'||k==='opt_peer')continue
        if(k==='opt_interval'&&(target!=='overview'||next.country!==country||next.metric!==metric||next.range!==range))continue
        if(target==='comparison' && (next.country!==filter.country || (k==='opt_basis' && (next.metric!==filter.metric || next.range!==filter.range))))continue
        if(target==='provenance' && (next.country!==filter.country || next.metric!==filter.metric))continue
        search.set(k,v)
      }
    }
    if(target==='overview'||target==='country'||target==='comparison'){
      carryComparison(search,currentRoute,country,economies,other)
      const studyYear=jobYear(currentRoute,country)
      if(studyYear&&target==='overview'&&next.country===country&&next.metric==='unemployment_rate')search.set('job_year',String(studyYear))
      carryCalendar(search,currentRoute,patch.range!==undefined)
    }
    const query = '?'+search
    if(target!==page||next.country!==filter.country||independent)restore(n=>n+1)
    setQuestion('')
    setGuideDirty(false)
    show(target)
    // Editing a comparison reached from another page must keep Back one step away.
    if(comparing&&target==='comparison'&&history.state?.compareFrom&&!overlay()&&!linkedPanel()){
      history.replaceState(history.state,'',query)
    }else destination(query,null,trigger)
    if(next.metric!==filter.metric || Date.now()-Date.parse(snapshot.retrieved)>900000)prepare(next.metric)
    setEdition(null)
    setFilter(next)
    open(null)
    if(!patch.range) window.scrollTo(0,0)
  }
  function showDesk(tab:'desk'|'saved'){
    revisedParent.current=''
    deskOrigin.current=location.href
    if(!linkedPanel())destination(deskQuery(location.href),{deskFrom:location.href,deskTab:tab})
    open(tab)
  }
  function findReport(){
    const target=document.getElementById('study-save')??document.getElementById('review-report')
    if(!target)return navigate(reviewRoute)
    afterDismiss.current=()=>asking?switchLab('report'):visitSection(target.id)
    dismissPanel()
  }
  function visit(target:Destination){
    if(target==='research'&&tab&&!panel)return switchLab('ask')
    if(target==='story')return navigate(homeHref)
    if(target==='desk')return showDesk('desk')
    if(target==='journal')return navigate(journalRoute)
    if(target==='guide')return navigate('?page=research&guide=1&country='+country)
    if(target==='review')return navigate(reviewRoute)
    if(target==='daily')return changeView(edition ?? '')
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
  const localAddress=['localhost','127.0.0.1','[::1]'].includes(location.hostname)
  const copyHint=localAddress?(zh?'复制本机链接，仅在这台电脑打开':'Copy a link for this device only'):tr("Copy page and applied filters")
  async function copy(){
    setActionError('')
    notify('')
    try {
      const current=new URLSearchParams(location.search)
      const link=current.has('plan')?guideRoute(current,economies.map(e=>e.iso)):null
      if(link && link.status!=='valid')return
      const year=overview&&activeSeries?.metric==='unemployment_rate'?jobYear(current,country):undefined
      const trend=year&&activeSeries?'?'+new URLSearchParams({page:'overview',...activeSeries,job_year:String(year)}):null
      const query=comparing?comparisonLink(current,filter,economies):link?.href || trend || location.search || '?'+new URLSearchParams(filter)
      if(!query){setActionError(zh?'请先修正比较条件。':'Check the comparison settings before copying.');return}
      await navigator.clipboard.writeText(location.origin+location.pathname+query)
      notify(localAddress?(zh?'已复制本机链接，仅在这台设备运行服务时可用。':'Link copied. Open it on this device while the service is running.'):(zh?'链接已复制':'Link copied'))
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
    aria-label={copyHint} onClick={copy}><Link2 size={17}/></button>
  const navigation = <>
    <nav aria-label={zh?'主导航':'Main navigation'}>
      {sections.map(([heading,keys])=><Fragment key={heading}>
        <h4>{tr(heading)}</h4>
        {keys.map(key=>{
          const [name,Icon]=destinations[key]
          const shortcut=heading==='Analysis'
          const label=key==='overview'?(zh?'数据探索':'Explore data'):tr(name)
          return <button key={key} data-view={shortcut?undefined:key} data-shortcut={shortcut?key:undefined}
            aria-label={shortcut?(zh?'打开':'Open ')+label:undefined}
            aria-haspopup={key==='desk'?'dialog':undefined} aria-current={current===key?'page':undefined}
            onClick={()=>visit(key)}><Icon/>{label}</button>
        })}
      </Fragment>)}
      <div className="divider"/>
      <div className="between"><h4>{tr("Watchlist")}{saved.join(',')===defaultCountries.join(',')&&<small>{zh?' · 默认':' · Default'}</small>}</h4><button className="icon" aria-label={tr("Browse economies")}
        title={tr(singleSeries?"Select an economy to star":"Browse economies")} aria-haspopup="dialog" onClick={()=>open('country')}><Globe2 size={16}/></button></div>
      {watchlist.map(e=><button key={e.iso} onClick={()=>openEconomy({country:e.iso})}
        title={singleEconomy?undefined:(zh?'查数据 · ':'Explore · ')+tr(e.name)} aria-current={e.iso===activeCountry||undefined}>
        <Flag iso={e.iso}/>{tr(e.name)}{e.iso===activeCountry && <i/>}
      </button>)}
      {!watchlist.length && <p>{tr("Star an economy to add it here.")}</p>}
    </nav>
    {singleSeries && <div className="railFoot">
      <button onClick={()=>open('sources')} aria-haspopup="dialog"><Database/><span>{tr(cached?'Saved snapshot':'Local snapshot')}<small>{tr(snapshotDate)}</small></span></button>
    </div>}
  </>
  const exploreLinks=overview&&<div className="dataModes exploreLinks" role="group" aria-label={zh?'切换视图':'Switch view'}>
    {(['country','comparison'] as const).map(key=>{
      const [name,Icon]=pages[key]
      return <button key={key} data-view={key} aria-label={tr(name)} onClick={()=>select({},key,undefined,'.exploreLinks [data-view=comparison]')}>
        <Icon size={15}/>{tr(name)}</button>
    })}
  </div>
  return <div data-page={story?'story':daily?'daily':page} data-research-nav={labNav?'true':undefined} data-studio={studio?tab:undefined} className={'app'+(compact?' compact':'')} onClick={localLink}>
    <aside id="workspace-sidebar">
      <a className="brand" href={homeHref} aria-label={brandLabel}>{logo}</a>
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
          {singleSeries||story||daily?<span className="crumb">{story?(zh?'首页':'Home'):title}</span>:<h1 className="crumb">{title}</h1>}
        </div>
        {labNav&&<div className="labMenu" role="group" aria-label={zh?'研究工具':'Research tools'}>
          {labTabs.map(key=><button key={key} type="button" data-lab={key}
            aria-pressed={key===(tab??'ask')} onClick={()=>switchLab(key)}>{tabNames[key][zh?0:1]}</button>)}
        </div>}
        <div className="headerTools">
          {labNav&&<a className="labJournal" href={journalRoute}>{zh?'我的判断':'My judgments'}</a>}
          {daily && <button className="readerBack" aria-label={tr("返回概览")} title={tr("返回概览")} onClick={()=>changeView(null)}>
            <ArrowLeft size={16}/><span>{tr("返回概览")}</span>
          </button>}
          <button className="search" aria-haspopup="dialog" aria-keyshortcuts="Meta+k Control+k" aria-label={tr(daily?'搜索日报资料':'Quick search')} onClick={lookup}><Search size={17}/><span>{daily?tr('搜索日报资料'):zh?'搜索国家、指标或功能':'Find economies, indicators or pages'}</span><kbd>{/Mac/.test(navigator.platform)?'⌘':'Ctrl'} K</kbd></button>
          <LanguageSwitch/>
        </div>
      </header>
      <div className="canvas">
        {comparing&&history.state?.compareFrom&&<button className="returnFromComparison" onClick={()=>history.back()}>
          <ArrowLeft size={15}/>{zh?'返回':'Back to '}{history.state.compareFrom==='overview'?(zh?'数据探索':'data exploration'):
            history.state.compareFrom==='story'?(zh?'就业专题':'jobs study'):history.state.compareFrom==='country'?(zh?'国家概况':'country profile'):(zh?'研究室':'the lab')}
        </button>}
        {story&&error&&<p className="notice" role="alert">{tr(error)} <button type="button" disabled={loading} onClick={refresh}>{tr('Retry')}</button></p>}
        {unavailable?<section className="notice" role="alert">
          <h2>{zh?'请重新选择经济体':'Choose an economy again'}</h2>
          <p>{zh?'当前批次无法匹配所选经济体。已暂停导出和收藏。':'The selected economy is unavailable in this batch. Export and saving are paused.'}</p>
          <button type="button" className="secondary" onClick={()=>open('country')}>{tr('Select economy')}</button>
          <button type="button" className="secondary" disabled={loading} onClick={refresh}>{tr('Refresh data')}</button>
        </section>:story?<div className="storyPage">
          <Story key={params.get('layout')==='partial'?'partial':'full'} snapshot={snapshot} onRead={rememberHome}/>
        </div>:edition!==null?<DailySlot><Daily key={edition+':'+entry} onSearchAll={query=>showOverlay('search',query)} onResearch={(ref,id)=>navigate(evidenceHref(ref,id))} actions={reader} edition={edition} choose={changeView} openDesk={()=>visit('desk')} economies={economies} visit={(country,metric,to='overview')=>select(metric?{country,metric}:{country},to)}/></DailySlot>:<>
        {!independent&&(invalid.length>0||badPeer)&&<p role="alert" className="notice">
          {zh?'链接中的条件无效或重复，请核对当前显示的默认值。':'Invalid or repeated link options. Review the displayed defaults.'} {invalid.join(' · ')} {badPeer?'peer / group':''}
        </p>}
        {linkedStudy&&<div className="sourceBanner"><span>{zh?'年度背景按当前版本回算，不能代表原刊当时所知。':'Annual context uses current data. Availability at publication is unverified.'}</span>
          <a href={dailyHref(params.get('edition')??'','entry',params.get('record')??'')}>{zh?'回到原资料':'Return to source'}</a></div>}
        {independent?<div className="sourceTools">
          {multiple?<button className="labReturn" onClick={()=>previous?history.back():switchLab('ask')}><ArrowLeft size={16}/>{backLabel}</button>:
            <a href={'?page=research&country='+filter.country}><ArrowLeft size={15}/>{zh?'返回研究室':'Back to the lab'}</a>}
          {showBatch&&<button className="secondary" onClick={copy} title={copyHint}
            disabled={guideDirty||applied?.status==='invalid'}><Link2 size={16}/>
            {applied?.status==='valid'?(zh?'复制研究条件':'Copy study settings'):tr('Copy local link')}</button>}
          {guideDirty&&<span role="status">{zh?'请先确认研究条件，再复制链接。':'Confirm the study settings before copying the link.'}</span>}
          {!guideDirty&&applied?.status==='valid'&&<small>
            {applied.plan.country} · {applied.plan.period?.from||'…'}{applied.plan.period?.from===applied.plan.period?.through&&applied.plan.period?.from?'':'–'+(applied.plan.period?.through||(zh?'最新':'latest'))}
            {' · '}{zh?'仅复制条件，重开时按当时的数据批次读取。':'Settings only. Reopening uses the data available then.'}
          </small>}
        </div>:singleSeries&&<div className="countryBar between">
          <div className="countryName">
            <h1><button aria-haspopup="dialog" onClick={()=>open('country')}><Flag iso={country}/>{tr(economy.name)}<ChevronDown size={21}/></button></h1>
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
            {copyLink}
            {overview && <button className="secondary export" aria-label={tr("Export CSV")} onClick={download} disabled={!activeSeries}><Download size={16}/><span>{interval?.custom?(zh?'导出区间 CSV':'Export period CSV'):tr("Export CSV")}</span></button>}
          </div>
        </div>}
        {current==='country'&&<div className="dataModes" role="group" aria-label={zh?'数据视图与工具':'Views and tools'}>
          {(['overview','country','comparison'] as const).map(key=>{
            const [name,Icon]=pages[key]
            const compactName={overview:zh?'概览':'Overview',country:zh?'国家':'Country',comparison:zh?'比较':'Compare'}[key]
            return <button key={key} data-view={key} aria-pressed={page===key} aria-label={tr(name)} onClick={()=>select({},key,undefined,'.dataModes [data-view=comparison]')}>
              <Icon size={15}/><span className="longName">{tr(name)}</span><span className="shortName">{compactName}</span>
            </button>
          })}
          {(['provenance','briefing'] as const).map(key=>{
            const [name,Icon]=pages[key]
            return <button className="dataTool" key={key} data-view={key} title={tr(name)} aria-label={tr(name)} aria-pressed={page===key} onClick={()=>select({},key)}>
              <Icon size={16}/><span>{tr(name)}</span>
            </button>
          })}
        </div>}
        {source&&page!=='research'&&<BackgroundNote/>}
        {showBatch&&<div className="catalogBar">
          {chartPage && <MetricChoice key={page+country+entry} cards={catalog?.cards??economy.cards} catalog={catalog}
            group={()=>counterpart(new URLSearchParams(location.search),country,economies).group}
            metric={metric} choose={id=>select({metric:id})}/>}
          {chartPage && !overview && <div className="scope" role="group" aria-label={tr("Time range")}>
            {(['5Y','10Y','All'] as const).map(r=><button key={r} aria-pressed={compareYears===undefined&&r===range}
              onClick={()=>{if(!comparing||compareYears!==undefined||r!==range||invalid.length)select({range:r})}}>{tr(r)}</button>)}
          </div>}
          <div className="batchTools">
            <span className="batchSummary" title={tr("Retrieved")+' · '+new Date(snapshot.retrieved).toISOString()}>
              <span role="status" data-state={cached?'saved':snapshot.revision?'pinned':'unpinned'}>
                {loading?tr('Refreshing…'):tr(cached?'Saved snapshot':snapshot.revision?'Pinned revision':'Unpinned revision')}
              </span>
              <time dateTime={snapshot.retrieved} className={expired&&!cached?'outdated':undefined}
                title={expired&&!cached?tr("The current batch is over 15 minutes old."):undefined}>
                {expired&&!cached?(zh?'读取已超 15 分钟':'Read over 15 min ago'):zh?'读取于 '+snapshotDate:'Read '+snapshotDate}</time>
            </span>
            <button aria-label={refreshLabel} title={refreshLabel} aria-busy={loading} aria-describedby={error?'batchError':undefined}
              onClick={refresh} disabled={loading}><RefreshCw size={15}/><span>{refreshLabel}</span></button>
          </div>
          {!singleSeries&&!independent&&copyLink}
        </div>}
        {!showDetails && actionError && feedback}
        {showBatch && cached && !error && <p className="notice">{zh?'可继续查阅本地数据。连接恢复后点“刷新数据”。':'Browse saved data or refresh when reconnected.'} {tr(snapshot.warning)} {tr("Showing the last saved batch from")} {tr(snapshotDate)}. {zh?'该日期为读取日，实际观测期见图表。':'This is the read date. See each chart for the observation period.'}</p>}
        {temporary&&overview&&<p role="status" className="notice">{zh?'当前修改仅保存在此标签页，关闭前请导出备份。':'Changes only persist in this tab. Export before closing.'} <button onClick={()=>showDesk('saved')}>{zh?'打开工作台':'Open workspace'}</button></p>}
        {showBatch && error && <p className="notice" id="batchError" role="alert">{zh?'可继续查看上一次成功读取的图表。':'The previous charts remain available. '}{tr(error)} {cached&&tr(snapshot.warning)} {tr("Previous batch from")} {tr(snapshotDate)}.</p>}
        {showBatch&&(cached||error)&&<p className="notice">
          {zh?'距读取约 ':'Read about '}{Math.max(0,Math.floor((Date.now()-Date.parse(snapshot.retrieved))/60000))}{zh?' 分钟':' min ago'}
          {overview&&card.latest&&' · '+(zh?'观测期 ':'Observation ')+card.latest.period}
        </p>}
        {overview && fallback && <p role="status" className="notice">{zh ? tr(economy.name)+'暂无「'+tr(metrics[metric].label)+'」数据。已保留所选指标，可切换经济体或选择其他指标。' : metrics[metric].label+' is unavailable for '+economy.name+'. Your selection is preserved. Choose a different economy or indicator.'}
          {alternative&&economy.cards.some(c=>c.indicator_id===alternative&&c.latest)&&
            <button onClick={()=>select({metric:alternative})}>{zh?'查看':'View '}{tr(metrics[alternative].label)}</button>}
        </p>}
        <Deferred view={page}>
        {page==='briefing' ? <Briefing snapshot={snapshot} filter={filter}
           select={(patch,to)=>to==='daily'?changeView(''):select(patch,to)}/> :
         page==='research' ? source?<EvidenceStudy key={entry} snapshot={snapshot}/>:review?<Review key={entry}/>:journal?<Journal/>:<>
            {!tab&&<StudyGuide key={'guide'+entry} snapshot={snapshot} filter={filter} question={question}
              onGuideChange={onGuideChange} onAsk={text=>{visit('guide');setQuestion(text)}}/>}
            {tab&&<StudyHome key={'home'+entry+country} snapshot={snapshot} filter={filter}
              focusQuestion={asking&&action?.target==='ask'?action:undefined}
              onFactors={example=>switchLab('factors',{example})}
              onAsk={text=>{visit('guide');setQuestion(text)}}/>}
            {tab&&factors&&<div hidden={!multiple}>
              <StudyGuide key={entry} snapshot={snapshot} filter={filter} factorSearch={factors} onPair={()=>switchLab('pair')}/>
            </div>}
            {tab==='cases'&&<CaseLibrary key={entry+country} country={country} snapshot={snapshot}
              backLabel={backLabel} leave={()=>previous?history.back():switchLab('ask')}
              openCase={caseId=>switchLab('cases',{caseId})}/>}
            {asking&&<button type="button" className="openPair" onClick={()=>switchLab('pair')}>
              {hasStudy||pairMounted?(zh?'返回当前指标配对':'Return to the current pair study'):(zh?'查看指标配对示例':'View a sample study')}
              <span>{!hasStudy&&!pairMounted&&tr(economy.name)+(zh?' · 失业率与 CPI 涨幅':' · Unemployment and CPI inflation')} <ArrowRight size={16}/></span>
            </button>}
            {tab&&pairMounted&&<div className="pairPanel" hidden={tab!=='pair'}>
              <Research key={entry+'-'+(action?.pairVersion??0)} snapshot={snapshot} filter={filter} openStudy={navigate}
                openCases={()=>switchLab('cases')} action={action}/>
            </div>}
            {studio&&tab!=='cases'&&<div className="jResearchLinks"><DefaultPage/><JournalLink/><div className="reviewLink"><a href={reviewRoute}><FolderHeart size={16}/>{zh?'复核或比较研究 ZIP':'Verify or compare research ZIPs'}</a></div></div>}
          </> :
         page==='provenance' ? <Provenance key={entry} snapshot={snapshot} filter={filter} select={select}/> :
         page==='country' ? <Country key={entry} snapshot={snapshot} filter={filter} select={select} onCompare={iso=>select({},'comparison',iso)}/> :
         page==='comparison' ? <Comparison key={entry} snapshot={snapshot} filter={filter} select={select}/> :
         missingSeries ? <p role="status">{tr(loading?'Loading observations…':'Series unavailable in this batch.')}</p> : <>
        {interval&&<>
          {interval.invalid&&<p className="notice" role="status">{zh?'链接中的区间不可用，已显示当前范围。':'The linked dates are unavailable. Showing the current range.'}
            <button onClick={()=>setDates(null)}>{zh?'清除无效区间':'Clear unavailable dates'}</button>
          </p>}
          <div className="charts" key={snapshot.batch_id+country+card.indicator_id}>
            <Lead studyYear={jobYear(params,country)} card={card} range={range} setRange={r=>select({range:r})} showData={()=>open('table')} showSource={()=>open('sources')}
              interval={interval} setDates={setDates}/>
            <IntervalPanel card={card} economy={economy} interval={interval} setDates={setDates}/>
          </div>
          {shortPhone&&exploreLinks}
          <Across key={country+metric} card={card} interval={interval} economy={economy} economies={economies}
            select={iso=>select({country:iso})} compare={()=>select({metric:card.indicator_id},'comparison')}/>
          <section className="otherMeasures">
            <h2>{tr(economy.name)} · {zh?'其他核心指标':'Other key indicators'}</h2>
            <div className="tiles">{coreCards(economy.cards).filter(c=>c!==card).slice(-3).map(c=>
              <Tile key={c.indicator_id} card={c} range={range} select={()=>select({metric:c.indicator_id})}/>)}</div>
          </section>
        </>}
        </>}
        </Deferred>
        {showBatch&&<footer>
          {singleSeries && (!overview || !card.latest) && <div className="seriesContext">
            <span>{tr(economy.name)} · {tr(card.title)}</span>
            <SeriesTools card={card} disabled={missingSeries} showData={()=>open('table')} showSource={()=>open('sources')}/>
          </div>}
          <span className="snapshotStamp"><Database size={14}/> {tr("Local snapshot ·")} {tr(snapshotDate)} · {tr(snapshot.revision?'Pinned revision':'Unpinned revision')}
            {overview && <><small>{zh?'经典界面独立选数。返回时恢复国家、指标与时间范围。':'Classic has separate filters. Return to restore this economy, indicator and range.'}</small>
              <a className="classicLink" href={'/classic/?'+new URLSearchParams({origin:'overview',...filter,
                ...(interval?.custom?{opt_interval:interval.start.period+','+interval.end.period}:{}),lang:zh?'zh':'en'})}>{zh?'经典界面':'Classic dashboard'}</a></>}
          </span>
        </footer>}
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
        <Picker onQuestion={text=>{visit('guide');setQuestion(text)}} metric={chartPage?metric:undefined} economies={economies} economy={economy} activeCountry={activeCountry}
          catalog={catalog} visit={visit} findReport={findReport} runQuick={runQuick} initialQuery={panel==='search'?lookupText:''} select={panel==='search'?find:openEconomy} search={panel==='search'}/> :
        unavailable?<p role="alert">{zh?'请先重新选择经济体。':'Choose an economy again.'}</p>:
        <>{feedback}<Details snapshot={snapshot} economy={economy} card={exportCard} range={range} custom={interval?.custom} source={panel==='sources'} download={download} cached={cached}/></>}
    </Dialog>}
    {!showDetails && !actionError && feedback}
  </div>
}

export function App(props:{logo?:ReactNode}) {
  return <ThemeProvider><LanguageProvider><Workspace {...props}/></LanguageProvider></ThemeProvider>
}

function Workspace({logo = <><img className="mark" src="/pulse.svg" alt=""/>MacroPulse</>}: {logo?:ReactNode}) {
  const {tr,zh}=useLanguage()
  const [personal,open]=useState(false)
  const [snapshot,set] = useState<Snapshot|null>(null)
  const [error,fail] = useState('')
  const [loading,busy] = useState(false)
  const [slow,showIndependent]=useState(false)
  const cancel=useRef<(()=>void)|null>(null)
  const pending=useRef<Metric|null>(null)
  const lastRead=useRef(0)
  const recovering=useRef<{from:string,to?:string,path:string}|null>(null)
  function recover(batch:string,path:string,expired:boolean){
    if(!snapshot||queryId(snapshot)!==batch)return
    // Changing a year while recovery is in flight replaces the query. A
    // success on its new parameters still completes this endpoint's retry.
    const endpoint=path.split('?')[0]
    if(!expired){
      if(recovering.current?.to===batch&&recovering.current.path===endpoint)recovering.current=null
      return
    }
    if(pending.current)return
    if(recovering.current?.to===batch){
      fail(zh?'数据批次再次变化，请手动刷新。':'The data changed again. Refresh to retry.')
      return
    }
    recovering.current={from:batch,path:endpoint}
    // Read the server's current batch without forcing another upstream refresh.
    // The changed ID re-runs only still-mounted queries with their latest inputs.
    load(currentMetric(),false,true)
  }
  function load(metric:Metric,refresh=false,recovery=false){
    if(!refresh&&pending.current===metric)return
    if(!refresh&&!recovery&&snapshot&&!error&&!pending.current&&Date.now()-lastRead.current<60000&&
      snapshot.economies.every(e=>e.cards.every(c=>c.indicator_id!==metric||!c.latest||c.points.length)))return
    if(!recovery)recovering.current=null
    cancel.current?.()
    pending.current=metric
    fail('')
    busy(true)
    const failed=(message:string)=>{
      if(!snapshot&&dashboardEdition()!==null)showIndependent(true)
      pending.current=null;fail(message);busy(false)
    }
    cancel.current=request<Snapshot>('/api/overview?metric='+metric+(refresh?'&refresh=1':''),'',data=>{
      if(data.schema!==2 || !data.batch_id || !data.economies?.length || !Number.isFinite(Date.parse(data.retrieved)) ||
        !data.economies.every(e=>Array.isArray(e.cards)&&e.cards.length&&/^[A-Z0-9]{3}$/.test(e.iso)) ||
        new Set(data.economies.map(e=>e.iso)).size!==data.economies.length){
        failed('The service returned an incomplete catalog.')
        return
      }
      const supported=data.economies.map(e=>({...e,cards:e.cards.filter(c=>Object.hasOwn(metrics,c.indicator_id))}))
      if(supported.some(e=>!e.cards.length||new Set(e.cards.map(c=>c.indicator_id)).size!==e.cards.length)){
        failed('The service returned an incomplete catalog.')
        return
      }
      if(recovery&&recovering.current){
        if(queryId(data)===recovering.current.from){
          failed(zh?'数据批次尚未恢复，请手动刷新。':'The batch is still unavailable. Refresh to retry.')
          return
        }
        recovering.current.to=queryId(data)
      }
      pending.current=null
      lastRead.current=Date.now()
      set({...data,economies:supported})
      busy(false)
    },failed)
  }
  useEffect(()=>{
    load(currentMetric())
    // Do not mount a second Daily reader during an ordinary overview fetch.
    const timer=dashboardEdition()!==null?setTimeout(()=>{if(!lastRead.current)showIndependent(true)},500):undefined
    return ()=>{clearTimeout(timer);cancel.current?.()}
  },[])
  function frame(content:ReactNode){
    return <BatchRecovery value={recover}>{slow?<DailyFrame onClick={snapshot?localLink:undefined}>{content}</DailyFrame>:content}</BatchRecovery>
  }
  if(snapshot)return frame(<Dashboard snapshot={snapshot} logo={logo} load={load} loading={loading} error={error}/>)
  const edition=dashboardEdition()
  const params=new URLSearchParams(location.search)
  const archive=view()==='research'&&hasSource(params)
  const journal=view()==='research'&&params.get('journal')==='1'
  const audit=view()==='research'&&params.get('review')==='1'
  const desk=<><button className="secondary" onClick={()=>open(true)}><FolderHeart size={15}/>{zh?'我的工作台':'My workspace'}</button>
    {personal&&<Dialog kind="desk" title={zh?'我的工作台':'My workspace'} close={()=>open(false)}><Deferred view="desk"><Desk close={()=>open(false)}/></Deferred></Dialog>}</>
  if((edition!==null&&slow)||((archive||audit||journal)&&error))return frame(<div className="canvas">
    <div className="sourceTools"><LanguageSwitch/>{desk}<a href={lastStoryHref()}><House size={15}/>{zh?'首页':'Home'}</a><a href="?page=overview">{tr("返回概览")}</a></div>
    {error&&<p role="status" className="notice">{tr(error)} <button onClick={()=>load(currentMetric(),true)}>{tr('Retry')}</button></p>}
    {edition!==null?<OfflineDaily edition={edition} openDesk={()=>open(true)}/>:archive?<EvidenceStudy/>:journal?<Journal/>:<Review/>}
  </div>)
  return <div className="empty" role="status"><LanguageSwitch/>
    <img src="/pulse.svg" width="48" alt="MacroPulse"/>
    <h2>{tr(error || 'Loading observations…')}</h2>
    {error && <><p>{tr("Check the local service on port 8001 and retry.")}</p>
      <button className="secondary" onClick={()=>load(currentMetric(),true)}>{tr("Retry")}</button></>}
    {error&&<>{desk}<a href={reviewRoute}>{zh?'复核研究包':'Verify research ZIPs'}</a></>}
    <a href="?daily=1">{tr("每日宏观观察")}</a>
  </div>
}

function OfflineDaily({edition,openDesk}:{edition:string,openDesk:()=>void}){
  const actions=useRef<ReaderActions>(null)
  return <DailySlot><Daily key={edition+':0'} edition={edition} actions={actions} economies={[]} openDesk={openDesk}
    onResearch={(ref,id)=>location.assign(evidenceHref(ref,id))}
    choose={id=>location.assign('?daily=1&edition='+encodeURIComponent(id))}
    visit={(iso,metric,to='overview')=>location.assign('?'+new URLSearchParams({country:iso,metric:metric??currentMetric(),page:to,...sourceFields(new URLSearchParams(location.search))}))}/></DailySlot>
}
