import {reference} from '../charts/chartLink.ts'
import {asShared,newGoal,sharedCount,sharedLabel,latestShared,readAnnual,writeAnnual,objectives,type Objective} from '../research/annualQuestion.ts'
import {GoalPicker} from '../research/GoalPicker.tsx'
import { Executive, SeriesExecutive } from '../shared/Executive.tsx'
import { context as seriesContext } from '../shared/seriesBrief.ts'
import { series } from '../shared/model.ts'
import { useMatrixExecutive } from './MatrixExecutive.tsx'
import { features } from '../shared/features.ts'
import { isRate } from '../shared/evidence.ts'
import {validCalendar} from '../shared/model.ts'
import { auditTable, fivePlan, auditRows, surveyAudit, rateEvidence } from '../research/annualGap.ts'
import { Finding, FindingNext } from './Finding.tsx'
import { chartDates, ComparisonNotes } from '../charts/ChartDesk.tsx'
import { EconomyAnswer } from '../research/EconomyStudy.tsx'
import { annualStudyPath, canCompareYears } from '../research/guideRoute.ts'
import { SaveView } from "../app/Continue.tsx"
import { comparisonLink } from "../explore/exploration.ts"
import { calendarWindow, comparisonBasis, comparisonContext, comparisonCoverage, deltaValue, emptyBasis, isSurvey, sameGroup, type CalendarWindow } from './comparisonModel.ts'
import { counterpart, rememberGroup, writeComparison } from '../explore/exploration.ts'
import { useLanguage } from '../shared/Language.tsx'
import { Loading } from '../shared/Loading.tsx'
import { useLayoutEffect, useRef, useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpRight, ChevronDown, Download } from 'lucide-react'
import { queryId, dateLabel, metrics, type Filter, type Metric, type Snapshot } from '../shared/model.ts'
import { useQuery } from '../shared/api.ts'
import { Trend } from '../charts/Trend.tsx'
import { Flag, EconomyOption } from '../shared/Flag.tsx'
import './compare.css'
import { CountryProfile, ProfileValue } from './CountryProfile.tsx'
import { profileChange } from './profileModel.ts'
import { useOption } from '../shared/route.ts'
import { visitSection } from '../research/StudyFields.tsx'
import { type Props, type Profile, type Matrix, modes, type Mode } from './comparisonTypes.ts'
import { stamp, toggle, fields, download } from './comparisonFormat.ts'
import { Bars, Lines, Grid } from './ComparisonCharts.tsx'
import { ReadingGaps, CalendarCoverage, ComparisonSummary } from './ComparisonSummary.tsx'

function Notes({notes}:{notes:string[]}) {
  const {tr}=useLanguage()
  return notes.length ? <details><summary>{tr("Coverage and methodology (")}{notes.length})</summary>
    {notes.map((n,i)=><p key={i}>{tr(n)}</p>)}</details> : null
}

function useComparisonSelection(snapshot:Snapshot,filter:Filter,covered?:string[]){
  const {country,metric,range}=filter
  const read=()=>{
    const selection=counterpart(new URLSearchParams(location.search),country,snapshot.economies)
    if(!covered||selection.group!==undefined)return selection
    // The country profile previews a pair. Start with that same pair when
    // possible, and give an unrecorded series no artificial focus country.
    const preferred=[country,selection.peer].filter(iso=>covered.includes(iso))
    return {...selection,group:[...new Set([...preferred,...covered])].slice(0,2)}
  }
  const [selection,update]=useState(read)
  function write(group:string[]){
    const url=new URL(location.href)
    for(const [key,value] of Object.entries({country,metric,range})){
      if(key==='range'&&calendarWindow(url.searchParams)!==undefined)continue
      if(!url.searchParams.has(key))url.searchParams.set(key,value)
    }
    writeComparison(url.searchParams,country,group)
    if(url.href!==location.href)history.replaceState(history.state,'',url)
  }
  // Pin a restored tab selection to this history entry without making an old
  // link the user's newest preference. Normalize links carrying both fields.
  useLayoutEffect(()=>{
    if(selection.group)write(selection.group)
  },[selection,country,metric,range])
  function select(group:string[],reverse=false){
    const p=new URLSearchParams(location.search)
    const settings=readAnnual(p)
    if(!reverse&&(settings?.omit||settings?.ten)){
      writeAnnual(p,{...settings,...newGoal(settings,'mean')})
      history.replaceState(history.state,'','?'+p)
    }
    write(group)
    rememberGroup(country,group)
    update(read())
  }
  return {...selection,select}
}

function InvalidSelection(){
  const {zh}=useLanguage()
  return <p role="alert" className="notice">{zh?'链接中的比较对象无效或重复，请重新选择。':'Invalid or duplicate economies in the link. Choose a new comparison.'}</p>
}

export function Country({snapshot,filter,select,onCompare,validFilters=true}:Props & {onCompare?:(peer:string)=>void}) {
  const {tr,zh}=useLanguage()
  const {country,metric,range}=filter
  const peers=snapshot.economies.filter(e=>e.iso!==country)
  const {peer,group,invalid,select:selectGroup}=useComparisonSelection(snapshot,filter)
  const custom=group && (group.length!==2 || !group.includes(country))
  const [extras,update]=useOption<string[]>('extras',[],a=>Array.isArray(a)&&a.every(k=>Object.hasOwn(metrics,k)))
  const ids=[...new Set([metric,...extras])]
  const economy=snapshot.economies.find(e=>e.iso===country)
  // Keep the table selection local to preserve focus and scroll during multi-select.
  const indicators=economy?.cards.map(c=>c.indicator_id).join(',')??metric
  const q=new URLSearchParams({...fields(filter),peer,indicators})
  const rawCard=economy?.cards.find(c=>c.indicator_id===metric)
  const dates=new URLSearchParams(location.search).get('opt_calendar')
  const card=rawCard?.latest?.frequency==='annual'&&validCalendar(dates,range)?{...rawCard,calendar:dates}:rawCard
  if(card?.calendar)q.set('calendar',card.calendar)
  const {data:d,error}=useQuery<Profile>('/api/country?'+q,queryId(snapshot))
  const focus=d?.items.find(r=>r.indicator_id===metric)
  const jump=useRef('')
  const prior=useRef(metric)
  useLayoutEffect(()=>{
    if(d&&(jump.current||prior.current!==metric)){
      const id=jump.current
      jump.current=''
      prior.current=metric
      if(id==='peer')document.querySelector<HTMLSelectElement>('.countryLead select')?.focus()
      else if(id===metric||matchMedia('(max-width:1019px)').matches){
        const chart=document.getElementById('country-chart')
        chart?.focus({preventScroll:true})
        const start=document.querySelector('.countrySheet[data-reading] .executive')??chart
        start?.scrollIntoView({block:matchMedia('(max-width:1019px)').matches?'start':'nearest'})
      }
    }
  },[d,metric])
  function showChart(id:Metric){
    if(id===metric){visitSection('country-chart');return}
    jump.current=id
    select({metric:id})
  }
  if(!d) return error?<p role="alert">{tr(error)}</p>:<Loading kind="chart" label={tr('Loading country profile…')}/>
  const history=d.history.filter(r=>ids.includes(r.indicator_id))
  function exportHistory(){
    if(!validFilters||!history.length)return
    download(country+'-indicators-'+range,snapshot,[
      ['economy','indicator','period','value','unit','frequency','source','vintage','evidence','quality','missing_reason'],
      ...history.map(r=>[country,r.indicator_id,r.period,r.value,r.unit,r.frequency,r.source,r.vintage,r.evidence_label,r.quality_grade,r.missing_reason]),
    ])
  }
  const compare=peer && onCompare && <button className="secondary openComparison" disabled={!validFilters||invalid} onClick={()=>onCompare(peer)}>
          {custom?(zh?'只比较 '+country+' 和 '+peer:'Compare only '+country+' and '+peer):tr("Open comparison")+" · "+peer} <ArrowUpRight size={15}/>
        </button>
  const table=<CountryProfile annualValues={d.annual_values} items={d.items} served={d.served} economy={economy?.name??country} metric={metric}
      ids={ids} focus={showChart} toggle={id=>update(toggle(extras,id))}/>
  const lead=features.A&&validFilters&&card?.latest&&card.points.length>0
  return <div className="cmp countrySheet" data-reading={lead||undefined}>
    {lead?<SeriesExecutive card={card} points={series(card,range)} iso={country} name={economy?.name??country}/>:table}
    <div className="cmp-split countryLead">
      <section className="cmp-trend" id="country-chart" tabIndex={-1}>
        <div className="countryTitle"><h2>{tr(focus?.name)}</h2>
          {card?.latest && <span>{zh?'最新 ':'Latest '}{tr(dateLabel(card.latest.period,card.latest.frequency))} · {tr(card.latest.frequency)}</span>}
        </div>
        {card?.latest && focus ? <>
          <div className="countryReading">
            <ProfileValue item={focus}/>
            {focus.change && <div><strong data-direction={focus.change.direction}>{profileChange(focus.change.display,zh)}</strong>
              <small>{tr('vs')} {tr(dateLabel(focus.change.prior_period,focus.frequency))}{focus.change.basis==='wave' && (zh?' 调查':' survey')}</small>
            </div>}
          </div>
          {!lead&&compare}
          {card.points.length>0?<Trend card={card} range={range} key={q.toString()}/>:<p role="status">{tr("Waiting for the selected series.")}</p>}
          <div className="countrySource">
            <span>{tr(focus.source)} · {tr(focus.unit_display)}</span>
            <span className={focus.status==='stale'?'ageBadge':''}>{zh?tr(focus.status):focus.status==='stale'?'Older data':focus.status==='ok'?'Current':focus.status}</span>
          </div>
        </> : <p>{tr(focus?.reason || 'No observations for this indicator.')}</p>}
      </section>
      <section>
        <div className="cmp-row">
          <h3>{tr("Peer comparison")}</h3>
          <select aria-label={tr("Peer economy")} value={peer} onChange={e=>{jump.current='peer';selectGroup([country,e.target.value])}}>
            {invalid&&<option disabled value="">{zh?'请选择经济体':'Select an economy'}</option>}
            {peers.map(e=><EconomyOption key={e.iso} iso={e.iso} name={tr(e.name)}/>)}
          </select>
        </div>
        {custom&&<p>{zh?'跨国比较已选 '+group.length+' 个经济体。选择其他对照国将改为两国比较。':
          'Comparison view has '+group.length+' selected. Changing the peer here switches to a pair.'}</p>}
        {invalid?<InvalidSelection/>:d.bars.length ? <>
          <p>{tr(metrics[metric].label)} · {tr(stamp(d.bars[0].period,focus?.frequency??'annual'))}{d.bars[0].period.length===4?tr(' · 12-month mean'):''}</p>
          <Bars bars={d.bars} styles={d.styles} unit={focus?.unit_display??''} snapshot={snapshot} metric={metric}/>
        </> : <p>{tr(d.warnings[0]||'Choose another economy to compare.')}</p>}
        {lead&&compare}
        <Notes notes={d.bars.length?d.warnings:d.warnings.slice(1)}/>

      </section>
    </div>
    <button className="sheetReturn" onClick={()=>document.querySelector<HTMLButtonElement>('.profileRow[aria-current=true] .metricName')?.focus()}>
      <ArrowUp size={15}/>{zh?'返回指标表':'Back to indicators'}
    </button>
    {lead&&table}
    <section className="countryHistory">
      <div className="cmp-row">
        <h3 id="country-history" tabIndex={-1}>{tr("Indicator history ·")} {tr(range)}</h3>
        <button className="secondary" disabled={!validFilters||!history.length} onClick={exportHistory}><Download size={14}/>{tr("History CSV")}</button>
      </div>
      <ul className="historyNames">{d.items.filter(r=>ids.includes(r.indicator_id)).map(r=>
        <li key={r.indicator_id}>{tr(r.name)}</li>)}</ul>
      {!history.length ? <p>{tr("No matching observations.")}</p> : <div className="cmp-scroll" tabIndex={0}>
        <table><thead><tr><th>{tr("Period")}</th><th>{tr("Indicator")}</th><th>{tr("Raw · unit")}</th><th>{tr("Source · vintage · evidence · quality")}</th></tr></thead>
          <tbody>{history.map(r=><tr key={r.period+r.indicator_id}><td><time dateTime={r.period} title={r.period}>{tr(dateLabel(r.period,r.frequency))}</time></td><td>{tr(metrics[r.indicator_id].label)}</td>
            <td><span className="historyRaw">{tr(r.value??r.missing_reason??'Missing')}</span>
              <small>{tr(d.items.find(i=>i.indicator_id===r.indicator_id)?.unit_display??r.unit)}</small></td>
            <td>{[r.source,r.vintage,r.evidence_label,r.quality_grade].filter(Boolean).map(v=>tr(v)).join(' · ')}</td></tr>)}</tbody>
        </table>
      </div>}
    </section>
  </div>
}

export function Comparison(props:Props){
  const {zh}=useLanguage()
  const {country,metric,range}=props.filter
  const dates=calendarWindow(new URLSearchParams(location.search))
  const frequency=props.snapshot.economies.flatMap(e=>e.cards).find(c=>c.indicator_id===metric&&c.latest)?.latest?.frequency
  const q=readAnnual(new URLSearchParams(location.search))
  if(dates===null||!q||q.timeMode==='calendar'&&dates&&dates.through>=props.snapshot.retrieved.slice(0,4))return <p role="alert" className="notice">{zh?'比较目标或年份缺失、重复、越界或冲突。请在上方重新选择时间范围。':'Invalid comparison goal or dates. Select a time range above.'}</p>
  if((dates||q.intent)&&frequency&&frequency!=='annual')return <p role="alert" className="notice">{zh?'指定日历年只适用于年度指标。请改选年度指标或在上方选择时间范围。':'Calendar years require annual data. Select an annual indicator or a time range above.'}</p>
  return <ComparePanel key={JSON.stringify([country,metric,dates??range,props.snapshot.batch_id])} dates={dates} {...props}/>
}

// A history entry may remember the inspected row, never the underlying data.
// This frame is not a study parameter or a modification to a saved view.
type Choice={group:string[],options:typeof emptyBasis|null,mode:Mode,focus:string,scroll:number}
type StudyReturn={
  batch:string,query:string,mode:Mode,period?:string,from?:string,to?:string,
  open:boolean,collapsed:boolean,y:number,previous:Choice|null
}
const labLink='a[href*="plan=economies"]'

function ComparePanel({snapshot,filter,dates,ask,validFilters=true}:Props&{dates?:CalendarWindow}){
  const {tr,zh}=useLanguage()
  const {metric,range}=filter
  // The catalog is available even on a shared link with an empty selection.
  const covered=snapshot.economies.filter(e=>e.cards.some(c=>c.indicator_id===metric&&c.latest)).map(e=>e.iso)
  const {group:selection,invalid,select:updateGroup}=useComparisonSelection(snapshot,filter,covered)
  const group=selection??[]
  const pair=['USA','CHN']
  const hasPair=pair.every(id=>covered.includes(id))
  const allSelected=sameGroup(group,covered)
  const [mode,choose]=useOption<Mode>('mode','Trend',m=>modes.includes(m))
  const context=comparisonContext(metric,range,group,dates)
  const saved=new URLSearchParams(location.search).getAll('opt_basis')
  const [options,change]=useOption<typeof emptyBasis|null>('basis',saved.length?null:emptyBasis,
    value=>saved.length===1&&!!comparisonBasis(value,context,dates))
  // Start with the result on a small screen. An empty, invalid or incomplete
  // selection needs the picker first. Keep manual edits open as the group changes.
  const [collapsed,collapse]=useState(()=>!invalid&&group.length>=2&&
    group.every(iso=>covered.includes(iso))&&matchMedia('(max-width:620px)').matches)
  const lastCountry=useRef<HTMLElement|null>(null)
  function returnToSelection(keyboard:boolean){
    collapse(false)
    requestAnimationFrame(()=>{
      visitSection('cmp-choose')
      if(keyboard&&lastCountry.current)lastCountry.current.focus()
    })
  }
  const [previous,remember]=useState<Choice|null>(null)
  const names=(ids:string[])=>ids.map(id=>tr(snapshot.economies.find(e=>e.iso===id)?.name??id)).join(zh?'、':', ')
  function setGroup(list:string[],focus:HTMLElement){
    if(sameGroup(group,list))return
    if(focus.closest('#cmp-countries'))lastCountry.current=focus
    remember(invalid?null:{group,options,mode,focus:focus.dataset.action??focus.dataset.country!,scroll:window.scrollY})
    updateGroup(list)
    change(emptyBasis)
  }
  function undo(){
    if(!previous)return
    collapse(false)
    updateGroup(previous.group)
    change(previous.options)
    choose(previous.mode)
    remember(null)
    requestAnimationFrame(()=>{
      const controls=document.querySelectorAll<HTMLButtonElement>('.cmp-choice button')
      Array.from(controls).find(el=>(el.dataset.action??el.dataset.country)===previous.focus)?.focus({preventScroll:true})
      window.scrollTo({top:previous.scroll,behavior:'instant'})
    })
  }
  const span=dates?(dates.from===dates.through?dates.from:dates.from+'–'+dates.through):tr(range)
  const toggleLabel=collapsed?(zh?'改选经济体':'Edit selection'):(zh?'收起选项':'Collapse choices')
  const {annual,base,period}=options??emptyBasis
  const q=new URLSearchParams({...fields(filter),countries:group.join(','),annual:annual?'1':'0',base,period})
  if(dates){
    q.delete('range')
    q.set('cmp_from',dates.from)
    q.set('cmp_through',dates.through)
  }
  if(!base) q.delete('base')
  if(!period) q.delete('period')
  const query=q.toString()
  const [returning,consume]=useState<StudyReturn|undefined>(()=>history.state?.studyReturn)
  const frame=returning?.batch===queryId(snapshot)&&returning.query===query&&returning.mode===mode?returning:undefined
  const badBasis=!options
  const {data:d,error}=useQuery<Matrix>(group.length&&!badBasis?'/api/comparison?'+q:null,queryId(snapshot))
  const missing=d&&!d.blocked?d.coverage.filter(r=>!r.observed).map(r=>r.country):[]
  const survey=isSurvey(metric)
  const indexed=(mode==='Indexed' && !!d?.base)||!!d?.cross_currency
  const view=d?.cross_currency?'Indexed':mode
  const coverage=d&&!d.blocked?comparisonCoverage(d,view,annual,zh):undefined
  const noBase=zh?'找不到各地都有正值的共同基期，请核对覆盖或改选经济体。':
    'No base period has positive values for all economies. Check coverage or change the selection.'
  const rates=features.A&&isRate(metric)
  const [,redraw]=useState(0)
  const params=new URLSearchParams(location.search)
  const settings=readAnnual(params)??{}
  const stale=params.has('mp_ref')&&reference(params)?.[0]!==snapshot.batch_id.slice(0,12)&&!!settings.intent
  const original=useQuery<Matrix>(settings.ten&&group.length===2?annualStudyPath({topic:'economies',country:group[0],peer:group[1],metric,period:settings.ten.period}):null,queryId(snapshot))
  const trial=history.state?.fiveTrial
  const count=!dates&&range==='5Y'?5:sharedCount(settings,dates)
  const shared=canCompareYears(metric)&&group.length===2?latestShared(snapshot,group,metric,count):[]
  function currentChart(){
    const svg=panel.current?.querySelector<SVGSVGElement>('.cmp-chart svg')?.dataset
    return {period:svg?.period,from:svg?.from,to:svg?.to}
  }
  const [restored,reset]=useState<{n:number,chart:ReturnType<typeof currentChart>}>()
  function five(restore:boolean){
    const next=fact&&fivePlan(fact,restore)
    if(!next)return
    const p=new URLSearchParams(location.search)
    const prior=settings.ten?trial:{...currentChart(),basis:p.get('opt_basis')}
    p.delete('opt_basis')
    if(restore&&prior?.basis)p.set('opt_basis',prior.basis)
    p.delete('mp_ref')
    p.set('cmp_from',next.period.from)
    p.set('cmp_through',next.period.through)
    writeAnnual(p,{intent:'mean',...next})
    history.replaceState({...history.state,fiveTrial:{...prior,restore,focus:true}},'','?'+p)
    window.dispatchEvent(new PopStateEvent('popstate'))
  }
  function revise(intent:Objective,matched=false,omit?:string){
    const p=new URLSearchParams(location.search)
    p.delete('mp_ref')
    if(matched){
      p.delete('range')
      p.delete('opt_basis')
      p.set('cmp_from',shared[0])
      p.set('cmp_through',shared.at(-1)!)
    }
    writeAnnual(p,matched?asShared({...settings,intent},shared,count):
      {...settings,...newGoal(settings,intent),omit,sample:omit?settings.sample??fact?.rows.map(r=>r.year):undefined})
    const chart=history.state?.priorChart
    if(!omit&&settings.omit&&chart)reset({chart,n:(restored?.n??0)+1})
    history.replaceState({...history.state,priorChart:omit?settings.omit?chart:currentChart():undefined},'','?'+p)
    if(matched)window.dispatchEvent(new PopStateEvent('popstate'))
    else redraw(x=>x+1)
  }
  const finding=rates&&d&&!d.blocked&&validFilters&&!invalid&&!badBasis&&group.length===2&&
    (view==='Trend'||view==='Heatmap')?stale?{reason:'period' as const}:rateEvidence(d,group,metric,snapshot,dates??range,settings,original.data):null
  const fact=finding&&!('reason' in finding)?finding:undefined
  const empty=finding&&'reason' in finding&&finding.reason==='empty'
  const annualPair=canCompareYears(metric)&&group.length===2&&(view==='Trend'||view==='Heatmap')
  const specific=annualPair&&settings.intent&&!rates
  const audit=stale?undefined:fact??(specific&&d?surveyAudit(d,group,dates??range,settings):undefined)
  // A valid link can become stale when a missing year is filled. Keep the
  // observations available, without attaching the old conclusion to new rows.
  const unverified=stale||!!(settings.omit||settings.ten)&&!fact||annualPair&&!audit&&!!(settings.intent||settings.members||finding&&!empty)
  const extra=useMatrixExecutive(features.A&&!unverified&&!specific&&(!finding||empty&&!settings.intent)&&validFilters&&!invalid&&!badBasis&&d&&!d.blocked&&
    group.length===d.countries.length&&group.every((id,i)=>d.countries[i]===id)?d:undefined,snapshot,metric,view)
  const indexLimit=features.A&&validFilters&&d&&!d.blocked&&view==='Indexed'&&(!d.eligible||!d.bases.length)
  const reading=!!fact||!!extra
  const panel=useRef<HTMLElement>(null)
  useLayoutEffect(()=>{
    const result=panel.current
    if(result&&trial?.focus&&fact){
      history.replaceState({...history.state,fiveTrial:trial.restore?undefined:{...trial,focus:false}},'')
      const target=result.querySelector<HTMLButtonElement>(trial.restore?'.tryFive':'.restoreFive')
      target?.focus({preventScroll:true})
      target?.closest('.finding41')?.scrollIntoView({block:'start',behavior:'instant'})
    }
    if(!result||!frame)return
    consume(undefined)
    // Leave the marker on this entry for Forward → Back. A changed sample
    // or mode has its own query and cannot inherit it.
    remember(frame.previous)
    collapse(frame.collapsed)
    const detail=result.querySelector<HTMLDetailsElement>('.observedInputs')
    if(detail)detail.open=frame.open
    const link=result.querySelector<HTMLAnchorElement>(labLink)
    if(!link)return
    requestAnimationFrame(()=>requestAnimationFrame(()=>{
      if(!link.isConnected||document.activeElement!==document.body)return
      link.focus({preventScroll:true})
      window.scrollTo({top:frame.y,behavior:'instant'})
      const box=link.getBoundingClientRect()
      if(box.top<0||box.bottom>innerHeight-65)link.scrollIntoView({block:'center'})
    }))
  },[d,frame,original.data])
  function rememberStudy(event:React.MouseEvent){
    if(event.defaultPrevented||event.button!==0||event.metaKey||event.ctrlKey||event.shiftKey||event.altKey)return
    if(!(event.target as Element).closest(labLink))return
    const studyReturn:StudyReturn={batch:queryId(snapshot),query,mode,collapsed,previous,y:scrollY,
      ...currentChart(),
      open:!!panel.current?.querySelector('.observedInputs[open]')}
    history.replaceState({...history.state,studyReturn},'')
  }
  const [exportError,showError]=useState(false)
  const canSave=!unverified&&validFilters&&d&&!d.blocked&&!invalid&&!badBasis&&!missing.length&&group.length>=2&&
    group.length===d.countries.length&&group.every((iso,i)=>d.countries[i]===iso)&&d.periods.length>0&&
    (view==='Indexed'?d.eligible&&!!d.base&&d.bases.includes(d.base)&&d.cells.every(row=>row.some(c=>Number.isFinite(c.indexed))):
      view!=='Common period'||(d.bars.length===group.length&&d.bars.every((b,i)=>
        b.country===group[i]&&b.period===d.bars[0].period&&Number.isFinite(b.value))))
  const common=view==='Common period'?d?.bars[0]?.period:undefined
  function followUp(){
    if(!canSave||!ask||!d)return
    const crop=panel.current?.querySelector<SVGSVGElement>('.cmp-chart svg')?.dataset
    const when=chartDates(common??crop?.from??d.periods[0],common??crop?.to??d.periods.at(-1)!,d.frequency)
    const mean=common?.length===4&&d.frequency==='monthly'
    const basis=mean?tr('Annual mean of 12 observed months per economy'):tr(d.frequency)
    const label=zh&&metric==='tertiary_enrollment'?'高等教育毛入学率':
      zh&&metric==='health_expenditure_pct_gdp'?'医疗卫生支出占 GDP 比重':
      !zh&&metric==='cpi_inflation'?'CPI':tr(metrics[metric].label)
    const index=view==='Indexed'&&d.base?' '+tr('Indexed')+' ('+d.base+' = 100)':''
    if(audit?.intent){
      const words=(zh?['均值','趋势','末年','较高年份数','绝对差距变化']:['Mean','Trend','Final year','More years','Gap change'])[objectives.indexOf(audit.intent)]
      return ask(group.join(zh?'和':' and ')+' '+(dates?span:(audit.sample?.[0]??audit.total.first)+'–'+(audit.sample?.at(-1)??audit.total.last))+' '+label+' '+words)
    }
    ask(names(group)+' '+when+' '+(d.frequency==='annual'?(zh?'年的 ':''):basis+' ')+label+index+(zh?'差多少？':'?'))
  }
  async function exportChart(format:'selected'|'html'|'pdf'){
    if(!d||!canSave)return
    showError(false)
    // Capture the committed chart before the lazy module loads. A later
    // navigation or slider change must not alter this export.
    const node=panel.current?.querySelector<HTMLElement|SVGSVGElement>(
      view==='Common period'?'.cmp-bars':view==='Heatmap'?'table[data-heat]':'.cmp-chart svg')
    if(!node){showError(true);return}
    try{
      const chart=document.implementation.createHTMLDocument().importNode(node,true)
      const options={fact:audit,d,view,metric,window:dates?span:range,from:chart.dataset.from,to:chart.dataset.to,cursor:chart.dataset.period??'',highlight:chart.dataset.highlight??''}
      const {chartRows,freeze}=await import('../charts/Freeze.ts')
      if(format==='selected')download('MacroPulse-'+metric,snapshot,chartRows(options))
      else freeze(options,chart,snapshot,zh,tr,format==='pdf')
    }catch{showError(true)}
  }
  const hasSeries=!(unverified&&settings.omit)&&validFilters&&!!d&&!d.blocked&&d.coverage.some(c=>c.observed>0)
  function save(){
    if(!d||!hasSeries) return
    const field=indexed?'indexed':'value'
    const deltaUnit=indexed?'index_points':d.raw_unit.startsWith('percent')?'percentage_points':d.raw_unit
    const rounding=indexed?'up to 3 decimal places':'2 decimal places, 3 significant digits below 0.01'
    const delta=d.periods.map((_,j)=>{
      const values=d.cells.map(row=>row[j][field])
      if(values.length<2||!values.every((v):v is number=>v!=null))return null
      return deltaValue(Math.max(...values),Math.min(...values))
    })
    const rows=d.countries.flatMap((iso,i)=>d.cells[i].map((c,j)=>[
      iso,metric,d.periods[j],c.value,d.raw_unit,d.frequency,indexed?d.base:null,indexed?c.indexed:null,
      c.state,c.missing_reason,c.source,c.vintage,c.evidence_label,c.quality_grade,
      delta[j],deltaUnit,rounding,
    ]))
    const status=unverified?['audit_status','goal','time_mode','requested','requested_members']:[]
    if(unverified)for(const row of rows)row.push('unverified',settings.intent??'',settings.timeMode??'',dates?span:range,settings.members?.join('|')??'')
    download('comparison-'+metric+'-'+(dates?dates.from+'-'+dates.through:range),snapshot,auditRows([
      ['economy','indicator','period','raw','unit','frequency','base','index','state','missing_reason','source','vintage','evidence','quality',
        'shared_max_minus_min','gap_unit','summary_gap_rounding',...status],...rows,
    ],2,audit))
  }
  const surveyTrend=reading&&survey&&view==='Trend'
  const periodNote=d&&<p className={survey?'cmp-survey-period':undefined}>{tr(indexed?'Index · base = 100':d.unit)} · {survey&&!dates&&range!=='All'
          ?(zh?'各国末次调查往前 '+span:span+' ending at each last survey')
          :<>{survey?(zh?'调查年份':'Survey years'):tr(d.frequency)} · {dates?span:tr(range==='All'?'Full history':range+' from each series’ last observation')}</>}</p>
  const annualAnswer=!unverified&&!finding&&d&&!d.blocked&&validFilters&&!invalid&&!badBasis&&group.length===2&&canCompareYears(metric)&&
        (view==='Trend'||view==='Heatmap')&&<EconomyAnswer snapshot={snapshot} d={d} rolling={!dates&&range!=='All'}
          plan={{...settings,topic:'economies',country:group[0],peer:group[1],metric,period:dates}}/>
  const details=<>
    {!!group.length&&!invalid&&!badBasis&&<div className="cmp-summary" role="status" aria-atomic="true">
      {!d||d.blocked?null:
        missing.length?<span id="cmp-missing">{missing.join(zh?'、':', ')} {zh?'在所选期间没有观测值，仍保留在比较中。':'— no observations in this window. Still selected.'}</span>:
        group.length===1?<span>{covered.length===1?(zh?'该指标仅有一个经济体有数据。':'Only one economy has data for this indicator.'):
          (zh?'再选一个经济体，即可查看同期差距。':'Select a second economy to see the gap.')}</span>:
        unverified||fact?.omit||finding&&'reason' in finding?null:<ComparisonSummary changesOnly={!!finding&&finding.total.n>1} d={d} mode={mode} snapshot={snapshot} dates={dates}/>}
    </div>}
    {dates&&d&&coverage&&<CalendarCoverage d={d} snapshot={snapshot} shared={coverage.count}/>}
  </>
  return <div className="cmp" data-rates={features.A||undefined} data-reading={reading||undefined} data-compact={collapsed&&!dates&&group.length<=4||undefined}>
    <section className="cmp-choice" aria-label={tr("Compare economies")}>
      <div className="cmp-row cmp-head">
        <h3 id="cmp-choose" tabIndex={-1} aria-live="polite" aria-atomic="true">
          {group.length ? (zh?'已选 '+group.length+' 个经济体':group.length+' selected') : (zh?'选择经济体':'Select economies')}
          <small> · {span}</small>
        </h3>
        <button className="cmp-jump" disabled={!d||!!d.blocked} onClick={()=>visitSection(fact?'cmp-finding':'cmp-results')}>
          {zh?'跳到结果':'Results'}<ArrowDown size={15} aria-hidden="true"/>
        </button>
        <button className="cmp-toggle" aria-expanded={!collapsed} aria-controls="cmp-countries"
          aria-label={toggleLabel} onClick={()=>collapse(!collapsed)}>
          <span>{toggleLabel}</span>
          {collapsed&&<strong aria-hidden="true">{zh?'改选':'Edit'}</strong>}<ChevronDown size={16} aria-hidden="true"/>
        </button>
        <div className="cmp-presets" role="group" aria-label={zh?'快速选择':'Quick selections'} hidden={collapsed}>
          {hasPair&&<button data-action="pair" aria-pressed={sameGroup(group,pair)} onClick={e=>setGroup(pair,e.currentTarget)}>
            {tr('US–China')}
          </button>}
          {covered.length>0&&
            <button data-action="all" aria-pressed={allSelected} onClick={e=>setGroup(covered,e.currentTarget)}>
              {covered.length===1?(zh?'选择 '+covered[0]:'Select '+covered[0]):(zh?'全选 '+covered.length:'All '+covered.length)}
            </button>}
          <button data-action="clear" disabled={!group.length} onClick={e=>setGroup([],e.currentTarget)}>
            {zh?'清空选择':'Clear all'}
          </button>
        </div>
      </div>
      <div className="cmp-pills" id="cmp-countries" role="group" hidden={collapsed} aria-label={tr("Compare economies")}>{snapshot.economies.map(e=>
        <button key={e.iso} data-country={e.iso} aria-label={e.iso+' '+tr(e.name)} aria-pressed={group.includes(e.iso)}
          data-empty={!covered.includes(e.iso)||undefined}
          title={tr(e.name)+(covered.includes(e.iso)?'':zh?' · 暂无数据':' · No data')}
          aria-describedby={missing.includes(e.iso)?'cmp-missing':undefined} onClick={event=>setGroup(toggle(group,e.iso),event.currentTarget)}>
          <Flag iso={e.iso}/>{e.iso}
        </button>)}
      </div>
      {!extra&&!original.loading&&finding&&'reason' in finding&&<p role="status">{finding.reason==='empty'?
        (zh?'没有共同观测年，请核对各地覆盖或改选经济体。':'No shared years. Check coverage or change the selection.'):
        (zh?'来源、口径或年值冲突，无法概括。请核对原表或改选指标。':'Incompatible sources or readings. Check the table or change indicators.')}</p>}
      {(!reading||group.length>4)&&!!group.length&&<p className="cmp-names" data-pair={group.length===2}>{names(group)}</p>}
      {previous&&<div className="cmp-restore">
        <span>{zh?'上一组':'Previous'} · {names(previous.group)||(zh?'未选择':'None')} · {span}</span>
        <button type="button" className="cmp-toggle" data-action="undo" onClick={undo}>{zh?'撤销改选':'Undo selection'}</button>
      </div>}
      {!reading&&<>{annualAnswer}{details}</>}
    </section>
    {invalid?<InvalidSelection/>:!group.length ? <p role="status">{tr("Select at least one economy above.")}</p> :
      badBasis||(error&&(base||period||annual))?<p role="alert" className="notice">{zh?'无法使用链接中的基期或共同期，请重设后查看。':'The saved base or period cannot be used.'}
        <button className="secondary" onClick={()=>change(emptyBasis)}>{zh?'重设基期和共同期':'Reset base and period'}</button></p>:
      !d||original.loading ? (error?<p role="alert">{tr(error)}</p>:<Loading kind="chart" label={tr('Loading comparison…')}/>) :
      d.blocked ? <p role="alert" className="notice">{tr(d.blocked)}</p> :
      <section ref={panel} onClick={rememberStudy} className="cmp-result" aria-labelledby={extra?'cmp-finding':'cmp-results'}
        id={extra?'cmp-results':undefined} tabIndex={extra?-1:undefined}
        data-valid={!!canSave} data-view={view} data-frequency={d.frequency} data-from={d.periods[0]} data-to={d.periods.at(-1)}
        data-n={d.coverage.map(c=>c.observed).join(',')} data-period={common}
        data-shared={coverage?.count} data-annual={coverage?.mean}
        data-base={view==='Indexed'?d.base:undefined}>
        {annualPair&&<div className="researchChoices">
          <GoalPicker value={settings.intent} change={revise}/>
          <button className="reverseOrder" onClick={()=>{updateGroup(group.toReversed(),true);change(emptyBasis)}}>
            {zh?'交换顺序':'Swap order'} ⇄</button>
          {shared.length>0&&<button onClick={()=>revise(settings.intent??'mean',true)}>{sharedLabel(zh,count,shared.length)}</button>}
          {settings.timeMode==='calendar'&&<small>{zh?'完整日历年':'Complete calendar years'} · {span}</small>}
          {!dates&&range!=='All'&&<small>{zh?'旧窗口含起点，按当前批次重读。重选可用完整年':'Legacy inclusive dates, current batch. Reselect for full years.'}</small>}
        </div>}
        {unverified&&(settings.omit||settings.ten||stale)?<p role="alert">{zh?'原批次或共同年无法核实，下方仅供核对原表。':'Original batch or shared years unverified. Inspect the raw table below.'}
          <button onClick={()=>revise(settings.intent??'mean')}>{settings.omit?(zh?'恢复原样本':'Restore full sample'):zh?'按本批次重新确认':'Confirm for this batch'}</button></p>:
          unverified&&!empty&&<p role="alert">{zh?'年份、版本或口径不匹配。请重新选择共同年，当前仅可下载未核实的原表。':'Years or definitions differ. Reselect shared years. Only unverified raw data can be downloaded.'}</p>}
        {indexLimit&&<Executive scope={tr(metrics[metric].label)} brief={{
          span,limited:true,title:zh?'所选数据无法建立可比指数':'No comparable index for this selection',
          text:d.eligible?noBase:
            tr("Index unavailable. This is")+(zh?'':' ')+tr(d.reason)+(zh?'。':'.'),
          note:d.cross_currency?'':zh?'可切换到趋势或共同期间，按原始单位查看。':'Use Trend or Common period for original units.',
        }}/>}
        {reading&&<div className="economyAnswer" data-compact="true">
          {fact?<Finding e={fact} snapshot={snapshot} five={five} onOmit={year=>{
            revise('mean',false,year)
            requestAnimationFrame(()=>{
              const control=panel.current?.querySelector<HTMLElement>(year?'.yearTrial select':'.tryYear')
              control?.focus({preventScroll:true})
              const pair=panel.current?.querySelector('.trialPair')
              if(year&&!settings.omit&&pair&&pair.getBoundingClientRect().bottom>innerHeight-60)
                control?.closest('.finding41')?.scrollIntoView({block:'start'})
            })
          }}/>:extra}
        </div>}
        <div className="cmp-row cmp-head">
          <h2 id={extra?'cmp-plot-title':'cmp-results'} tabIndex={-1}>{tr(metrics[metric].label)}{indexed&&d.base&&' · '+tr(stamp(d.base,d.frequency))+' = 100'}</h2>
          <button className="cmp-jump" onClick={event=>returnToSelection(event.detail===0)}>
            {zh?'改选经济体':'Edit selection'}<ArrowUp size={15} aria-hidden="true"/>
          </button>
          <div className="cmp-pills">{modes.map(m=>
            <button key={m} aria-pressed={d.cross_currency?m==='Indexed':mode===m}
              disabled={d.cross_currency&&m!=='Indexed'} onClick={()=>{
                if((settings.omit||settings.ten)&&m!=='Trend'&&m!=='Heatmap')revise('mean')
                choose(m)
              }}>{tr(m)}</button>)}
          </div>
        </div>
        {!surveyTrend&&periodNote}
        {d.cross_currency&&!extra&&<p className="notice">{tr("Each economy uses its own currency. Only relative growth from a shared base is comparable.")}</p>}
        {mode==='Indexed'||d.cross_currency ? indexLimit?null:!d.eligible ? <p>{tr("Index unavailable. This is")}{zh?'':' '}{tr(d.reason)}{zh?'。':'.'}</p> : !d.bases.length ?
            <p>{noBase}</p> :
            <>
              <label>{tr("Common base")} <select value={d.base??''} onChange={e=>change({context,base:e.target.value,period,annual})}>
                {d.bases.map(p=><option key={p} value={p}>{tr(stamp(p,d.frequency))}</option>)}</select></label>
              {!reading&&<small> {tr("Index = 100 × raw value / own base value")}</small>}
              <Lines key={q.toString()+'index'} d={d} snapshot={snapshot} indexed survey={survey} calendar={!!dates}/>
              {reading&&<small> {tr("Index = 100 × raw value / own base value")}</small>}
            </>
        : mode==='Trend' ? <Lines key={query+restored?.n} returnFrame={frame??restored?.chart??(trial?.restore?trial:undefined)} d={d} fact={fact} snapshot={snapshot} indexed={false} survey={survey} calendar={!!dates}/> :
          mode==='Heatmap' ? <>
            <p>{tr("Darker green marks higher raw values on one shared scale. Unshaded cells have no observation in the window.")}</p>
            <Grid d={d} indexed={false} heat omit={fact?.omit}/>
          </> : <>
            {d.frequency==='monthly' && <label><input type="checkbox" checked={annual} onChange={()=>change({context,annual:!annual,base,period:''})}/> {tr("Annual mean of 12 observed months per economy")}</label>}
            {!d.bars.length?(reading?null:<p>{tr("No common")} {tr(annual?'complete year':'period')}</p>):<>
              <label>{tr("Common period")} <select value={d.bars[0].period} onChange={e=>change({context,period:e.target.value,base,annual})}>
                {d.common.slice().reverse().map(p=><option key={p} value={p}>{tr(stamp(p,d.frequency))}</option>)}</select></label>
              <Bars bars={d.bars} styles={d.styles} unit={d.unit} snapshot={snapshot} metric={metric} matrix={d}/>
            </>}
            {d.incomplete.length>0 && <details><summary>{tr("Incomplete years excluded")}</summary>
              {d.incomplete.map(r=><p key={r.country+r.year}>{r.country} · {tr(r.year)} {tr("· missing months")} {tr(r.missing_months.join(', '))}</p>)}
            </details>}
          </>}
        {surveyTrend&&periodNote}
        {surveyTrend&&group.length>2&&<small>{seriesContext(metric,zh,group,d.periods[0],d.periods.at(-1)!)}</small>}
        {reading&&<>{details}{annualAnswer}</>}
        {fact&&<FindingNext key={fact.id} e={fact} snapshot={snapshot} styles={d.styles}/>}
        <div className="instrument">
        {fact?.omit&&<strong>{zh?'保存视图、复制和导出均保留对照条件 · 去掉 ':'Save view, copy and export keep the trial · excluding '}{fact.omit} · n = {fact.total.n}</strong>}
        <div className="mpStrip">
          <b>{snapshot.batch_id.slice(0,12)} · {fact?.omit&&(zh?'原表 · ':'Original · ')}{coverage?.label}</b>
          {fact&&<button onClick={()=>download('annual-'+metric,snapshot,auditTable(d,fact,fact))}>{zh?'逐年复算 CSV':'Annual audit CSV'}</button>}
          {canSave&&<>
            <SaveView batch={snapshot.batch_id} link={()=>{
              const p=new URLSearchParams(location.search)
              writeComparison(p,filter.country,group)
              return comparisonLink(p,filter,snapshot.economies)
            }}/>
            {ask&&group.length===2&&<button onClick={followUp}>{fact?.omit?(zh?'按原样本追问':'Ask about the original sample'):zh?'带条件追问':'Ask about these dates'}</button>}
            <button onClick={()=>exportChart('selected')}>{zh?'当前图 CSV':'Chart CSV'}</button>
            <button onClick={()=>exportChart('html')}>HTML</button>
            <button onClick={()=>exportChart('pdf')}>{zh?'打印 / 存为 PDF':'Print / Save PDF'}</button>
          </>}
        </div>
        {audit&&<small>{zh?'当前图按可见年导出。完整序列、复算和均差保留全窗，× 年仅保留原值。':'Chart CSV uses visible years. Series, audit and means use the full window. × marks excluded raw values.'}</small>}
        {canSave&&ask&&group.length===2&&<small>{zh?'仅部分年度原值支持自动生成比较方案。其他口径仅带入提问。':'Only selected annual levels generate comparison plans. Other settings carry over as text.'}</small>}
        {canSave&&group.length===2&&<ComparisonNotes snapshot={snapshot} d={d} view={view} metric={metric} original={!!fact?.omit}/>}
        {exportError&&<p role="alert">{zh?'当前图导出失败，请重试。':'Could not export the chart. Please retry.'}</p>}
        <small className="cmp-copy">{zh?'链接保留经济体顺序、指标和日期。数据以重开时的批次为准。':
          'Links keep economy order, indicator and dates. Reopening uses the current data batch.'}</small>
        </div>
        <ReadingGaps key={group.join(',')} d={d} mode={mode} snapshot={snapshot} calendar={!!dates}/>
        <Notes notes={d.notes}/>
        <details>
          <summary>{tr("Coverage by economy")}</summary>
          {d.coverage.map(c=><p key={c.country}>{c.country} · {tr(c.observed)} {tr("observed ·")} {tr(c.source_no_data)} {tr("provider gaps ·")} {tr(c.no_record)} {tr("absent records ·")} {tr(c.outside_window)} {tr("outside window")}</p>)}
        </details>
        {d.periods.length>0 && (!d.cross_currency||d.base) && <>
          <div className="cmp-row">
            <h3>{zh?(indexed&&d.base?'指数化数据':'原始数据'):(indexed&&d.base?'Indexed series':'Raw series')} · {coverage?.displayed}</h3>
            <button className="secondary" disabled={!hasSeries} onClick={()=>save()}><Download size={14}/>{tr("Series CSV")}</button>
          </div>
          <Grid d={d} indexed={indexed&&!!d.base} heat={false} omit={fact?.omit}
            highlight={fact?.streak?.start.year??fact?.latest.year}/>
          <small>{tr("CSV includes source, evidence, quality and raw values for every series in this window.")}</small>
        </>}
      </section>}
  </div>
}
