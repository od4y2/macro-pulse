import { useEffect, useId, useRef, useState } from 'react'
import { ChartNoAxesCombined, Check, ChevronDown, CircleMinus, Landmark, LayoutGrid, Search, UsersRound, Wallet, X } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { cardGroups, coverageLabel, matchesIndicator, type ComparisonCatalog } from './metricIndex.ts'
import { dateLabel, metrics, type Card, type Metric } from '../shared/model.ts'
import { profileValue } from '../comparison/profileModel.ts'
import { navigate } from '../app/workspaceRoutes.ts'
import type { Interval } from './exploreInterval.ts'
import { shareChoices, shareLabels, shareLink } from './laborShares.ts'
import './metricIndex.css'

const sections=[
  ['core','核心指标','Key indicators',ChartNoAxesCombined],
  ['output','产出与利率','Output & rates',Landmark],
  ['social','就业与民生','Jobs & welfare',UsersRound],
  ['access','金融与通信','Finance & connectivity',Wallet],
  ['missing','该经济体暂无数据','Unavailable for this economy',CircleMinus],
] as const
const compact:Partial<Record<Metric,string>> = {
  gdp_real_growth:'GDP growth', gdp_real_level:'GDP (constant LCU)',
  neet_rate:'Youth NEET rate', policy_rate_international:'Policy rate (intl.)',
}

// Short phones keep all four shortcuts on one line. The accessible name
// and the open catalog always use the complete indicator name.
const short:Record<Metric,[string,string]>={
  gdp_real_growth:['GDP增速','GDP'],cpi_inflation:['CPI','CPI'],
  unemployment_rate:['失业率','Jobless'],policy_rate:['利率','Rate'],
  policy_rate_international:['国际利率','BIS rate'],
  gdp_real_level:['实际GDP','Real GDP'],gdp_real_level_usa:['季度GDP','US GDP'],
  youth_unemployment_rate:['青年失业','Youth'],neet_rate:['NEET','NEET'],
  tertiary_enrollment:['高教','College'],health_expenditure_pct_gdp:['卫生支出','Health'],
  account_ownership_pct:['有账户','Accounts'],digital_payments_made_pct:['数字支付','Payments'],
  internet_users_pct:['上网率','Internet'],mobile_subscriptions_per100:['移动通信','Mobile'],
}

export function MetricChoice({cards,metric,choose,catalog,group,explorer=false,country,interval}:{
  country:string,interval?:Interval
  explorer?:boolean
  group?:()=>string[]|null|undefined
  cards:Card[], metric:Metric, choose:(id:Metric)=>void, catalog?:ComparisonCatalog
}) {
  const {tr,zh}=useLanguage()
  const [expanded,setExpanded]=useState(()=>new URLSearchParams(location.search).get('catalog')==='1')
  const [query,setQuery]=useState('')
  const root=useRef<HTMLDivElement>(null)
  const toggle=useRef<HTMLButtonElement>(null)
  const filter=useRef<HTMLInputElement>(null)
  const libraryId=useId()
  const groups=catalog?.groups??cardGroups(cards)
  const shortcuts=Object.values(groups).flat().slice(0,4)
  const current=cards.find(card=>card.indicator_id===metric)
  if(current && !shortcuts.includes(current))shortcuts[3]=current
  const all=zh?'全部 '+cards.length+' 项':'All '+cards.length
  const visible=sections.map(([id,cn,en,Icon])=>({
    id,label:catalog&&id==='missing'?(zh?'暂无法跨国比较':'Unavailable for comparison'):zh?cn:en,
    Icon,items:groups[id].filter(card=>!query.trim() || matchesIndicator(card,query))
  })).filter(group=>group.items.length)
  const shares=catalog?[]:shareChoices(query)
  const count=visible.reduce((sum,group)=>sum+group.items.length,shares.length)
  function openShare(key:'p'|'e'){
    const period=interval&&!interval.reason?{from:interval.start.period.slice(0,4),through:interval.end.period.slice(0,4)}:undefined
    history.replaceState({...history.state,restoreCompare:{selector:'.metricAll',y:scrollY}},'')
    navigate(shareLink(key,country,period))
  }
  const covered=cards.length-groups.missing.length
  const selected=expanded&&catalog?group?.():undefined

  useEffect(()=>{
    if(!expanded)return
    // Opening the index from the home page is a one-time action.
    const url=new URL(location.href)
    if(url.searchParams.get('catalog')==='1'){
      url.searchParams.delete('catalog')
      if(!url.search)url.searchParams.set('page','overview')
      history.replaceState(history.state,'',url)
    }
    // Avoid opening the software keyboard when browsing on touch devices.
    if(window.matchMedia('(pointer: fine)').matches)filter.current?.focus({preventScroll:true})
    function outside(event:MouseEvent){
      // The clear button can unmount before this event reaches the document.
      if(root.current && !event.composedPath().includes(root.current)){
        setExpanded(false)
        setQuery('')
      }
    }
    // Capture a completed click. The click that navigated here has already
    // passed capture and must not immediately close a newly mounted index.
    document.addEventListener('click',outside,true)
    return ()=>document.removeEventListener('click',outside,true)
  },[expanded])

  function close(){
    setExpanded(false)
    setQuery('')
    toggle.current?.focus({preventScroll:true})
  }
  function item(card:Card,quick=false){
    const {indicator_id:id,latest}=card
    const full=tr(metrics[id].label)
    const label=quick && compact[id]?tr(compact[id]):full
    const brief=short[id][zh?0:1]
    const source=id==='policy_rate'?'FRED':id==='policy_rate_international'?'BIS':''
    const active=id===metric
    const excluded=selected?.filter(iso=>!catalog?.coverage.get(id)?.some(e=>e.iso===iso))
    const value=latest && !quick && !catalog?profileValue(latest.value,latest.unit,zh):null
    return <button type="button" key={id} data-metric={id} aria-pressed={active}
      title={label!==full?full:undefined} aria-label={quick?full:undefined}
      onClick={()=>{
        if(expanded)close()
        choose(id)
      }}>
      {quick&&<span className="shortMetric">{brief}</span>}
      <span className="metricTitle">{label}{!quick && source && <em>{source}</em>}{!quick && active && <Check size={15} strokeWidth={2.5} aria-hidden="true"/>}</span>
      {value && latest && <small>
        <time dateTime={latest.period}>{tr(dateLabel(latest.period,latest.frequency))}</time>
        <strong>{value.number}{value.suffix==='%'?'%':' '+value.suffix}</strong>
      </small>}
      {catalog?!quick&&<small>{coverageLabel(catalog,id,zh)}
        {selected&&excluded&&<span className="chosenCoverage">{zh?'已选有值 ':'Selected '}{selected.length-excluded.length}/{selected.length}
          {excluded.length>0&&(zh?' · 缺 ':' · Missing ')+excluded.join(', ')}</span>}
        </small>:!latest&&<small>{tr('No data')}</small>}
    </button>
  }

  const searchLabel=zh?'搜索指标':'Find indicator'
  const field=<div>
    <Search size={17} aria-hidden="true"/>
    {explorer&&<label htmlFor={libraryId+'-search'}>{searchLabel}</label>}
    <input ref={filter} id={libraryId+'-search'} autoComplete="off" aria-controls={libraryId}
      aria-label={explorer?searchLabel+' · '+tr(metrics[metric].label):zh?'筛选指标':'Filter indicators'}
      placeholder={explorer?expanded?(zh?'名称或代码':'Name or code'):tr(metrics[metric].label):zh?'输入指标名或代码':'Indicator name or code'}
      onFocus={()=>setExpanded(true)} onClick={()=>setExpanded(true)}
      value={query} onChange={event=>setQuery(event.target.value)}/>
    {query?<button type="button" aria-label={tr('Clear search')} onClick={()=>{setQuery('');filter.current?.focus()}}><X size={16}/></button>:
      explorer&&<button type="button" aria-expanded={expanded} aria-controls={libraryId}
        aria-label={zh?'指标目录':'Indicator list'} onClick={()=>expanded?close():filter.current?.focus()}>
        <ChevronDown size={16} aria-hidden="true"/>
      </button>}
  </div>
  return <div className="metricChoice" ref={root} onKeyDown={event=>{
    if(!expanded || event.nativeEvent.isComposing || event.nativeEvent.keyCode===229)return
    if(event.key==='Escape'){event.preventDefault(); close()}
    if((event.metaKey || event.ctrlKey) && event.key.toLowerCase()==='k')close()
    if(event.key==='Enter' && event.target===filter.current && count){
      event.preventDefault()
      close()
      if(visible.length)choose(visible[0].items[0].indicator_id)
      else openShare(shares[0])
    }
    if(event.key==='ArrowDown'||event.key==='ArrowUp'){
      const results=[...event.currentTarget.querySelectorAll<HTMLButtonElement>('.metricLibrary .metricSection button')]
      const index=results.indexOf(event.target as HTMLButtonElement)
      if(index<0&&event.target!==filter.current)return
      event.preventDefault()
      const next=index+(event.key==='ArrowDown'?1:-1)
      if(next<0)filter.current?.focus()
      else results[next]?.focus()
    }
  }}>
    {explorer&&<div className="metricFilter metricFinder" data-open={expanded}
      onClick={event=>{if(!(event.target as Element).closest('button'))filter.current?.focus()}}>{field}</div>}
    <div className="metricStrip">
      <div className="metricQuick" role="group" aria-label={tr('Quick indicators')}>
        {shortcuts.map(card=>item(card,true))}
      </div>
      <button className="metricAll" type="button" ref={toggle}
        aria-controls={libraryId} aria-expanded={expanded}
        aria-label={all+(zh?'指标':' indicators')} onClick={()=>expanded?close():setExpanded(true)}>
        <LayoutGrid size={15} aria-hidden="true"/>{all}<ChevronDown size={15} aria-hidden="true"/>
      </button>
    </div>
    <div className="metricLibrary" id={libraryId} hidden={!expanded} role="group" aria-label={tr('Indicator')}>
      {expanded && <>
        <div className="metricFilter">
          {explorer?<strong>{tr(metrics[metric].label)}</strong>:field}
          <span role="status">{query.trim()
            ? zh?'找到 '+count+' 项':count+' matches'
            : catalog?(zh?covered+' / '+cards.length+' 项有多国数据':covered+' of '+cards.length+' with multi-country data')
            : zh?covered+' / '+cards.length+' 项有数据':covered+' of '+cards.length+' available'}</span>
        </div>
        {visible.map(({id,label,Icon,items})=>
          <div key={id} className={'metricSection '+id} role="group" aria-label={label}>
            <h3><Icon size={16} aria-hidden="true"/>{label}</h3>
            {items.map(card=>item(card))}
          </div>)}
        {!!shares.length&&<div className="metricSection" role="group" aria-label={zh?'补充资料':'Supplement'}>
          <h3>{zh?'补充资料':'Supplement'} · WDI</h3>
          {shares.map(k=><button key={k} type="button" data-share={k} onClick={()=>openShare(k)}>
            {shareLabels[k][zh?0:1]}<small>{shareLabels[k][2]}</small></button>)}
        </div>}
        {!count && <p className="metricNoMatch">{zh?'没有匹配项。试试「失业率」或「CPI」。':'No matches. Try unemployment or CPI.'}</p>}
      </>}
    </div>
  </div>
}
