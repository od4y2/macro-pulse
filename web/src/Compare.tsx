import {calendarWindow,chartColumns,comparisonBasis,comparisonContext,deltaValue,differences,emptyBasis,isSurvey,sameGroup,sharedReading,surveyBridges,surveyGaps,type CalendarWindow} from './comparisonModel.ts'
import {counterpart,rememberGroup,writeComparison} from './exploration.ts'
import { useLanguage } from './Language.tsx'
import { useLayoutEffect, useMemo, useRef, useState, type PointerEvent } from 'react'
import { ArrowDown, ArrowUp, ArrowUpRight, ChevronDown, Download } from 'lucide-react'
import { queryId, dateLabel, metrics, scale, type Filter, type Metric, type Snapshot } from './model.ts'
import { useQuery } from './api.ts'
import { Trend } from './Trend.tsx'
import { Flag, EconomyOption } from './Flag.tsx'
import './compare.css'
import { CountryProfile, ProfileValue } from './CountryProfile.tsx'
import { profileChange, profileValue, type ProfileItem } from './profileModel.ts'
import { useOption } from './route.ts'
import { visitSection } from './StudyFields.tsx'

type Props = {snapshot:Snapshot, filter:Filter, select:(p:Partial<Filter>)=>void}
type Styles = Record<string,{color:string,width:number,dash:string}>
type Datum = {
  value:number|null, vintage:string|null, evidence_label:string|null, quality_grade:string|null,
  missing_reason:string|null, source:string|null
}
type Bar = {country:string,period:string,value:number,vintage:string,evidence_label:string,quality_grade:string}
type Cell = Datum & {indexed:number|null,state:string}
type Profile = {
  annual_values?:Record<string,Partial<Record<Metric,number>>>
  served:number, items:ProfileItem[], bars:Bar[], styles:Styles, warnings:string[],
  history:(Datum & {indicator_id:Metric,period:string,unit:string,frequency:string})[]
}
type Matrix = {
  blocked?:string, styles:Styles, countries:string[], frequency:string, periods:string[], cells:Cell[][],
  coverage:{country:string,observed:number,source_no_data:number,no_record:number,outside_window:number}[],
  unit:string, raw_unit:string, bars:Bar[], common:string[], cross_currency:boolean, notes:string[],
  eligible:boolean, reason:string, bases:string[], base:string|null,
  presets:{key:string,label:string,countries:string[],help:string}[],
  incomplete:{country:string,year:number,missing_months:number[]}[]
}

const fmt = (n:number|null) => n==null ? '—' : n!==0 && Math.abs(n)<.001?String(+n.toPrecision(3)):n.toLocaleString('en-US',{maximumFractionDigits:3})
const short = (n:number) => n.toLocaleString('en-US',{notation:'compact',maximumSignificantDigits:4})
const stamp = (p:string,f:string) => p.length===4 ? p : dateLabel(p,f)
const toggle = (list:string[],id:string) => list.includes(id) ? list.filter(x=>x!==id) : [...list,id]
const fields = (filter:Filter) => ({country:filter.country,metric:filter.metric,range:filter.range})

function download(name:string, snapshot:Snapshot, rows:(string|null|number)[][]){
  const csv = rows.map((r,i)=>[...r,i?snapshot.retrieved:'retrieved_utc',i?snapshot.revision??'unpinned':'revision',i?snapshot.batch_id:'local_batch']
    .map(v=>'"'+(typeof v==='string' && /^[\t\r=+@-]/.test(v)?"'":"")+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n')
  const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}))
  const a=document.createElement('a')
  a.href=url
  a.download=name+'.csv'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(url),1000)
}

function Bars({bars,styles,unit,snapshot}:{bars:Bar[],styles:Styles,unit:string,snapshot:Snapshot}) {
  const {tr,zh}=useLanguage()
  const min=Math.min(0,...bars.map(b=>b.value)), max=Math.max(0,...bars.map(b=>b.value))
  const pos=(n:number)=>100*(n-min)/(max-min||1)
  return <div className="cmp-bars">
    {bars.map(b=><div key={b.country}>
      <span title={b.country}><Flag iso={b.country}/>{tr(snapshot.economies.find(e=>e.iso===b.country)?.name??b.country)}</span>
      <div><i style={{left:pos(0)+'%'}}/><b style={{background:styles[b.country].color,left:pos(Math.min(0,b.value))+'%',width:Math.abs(pos(b.value)-pos(0))+'%'}}/></div>
      <strong title={String(b.value)}>{unit.startsWith('%')?profileValue(b.value,'percent',zh).number+'%':fmt(b.value)}</strong>
    </div>)}
    <small>{tr(unit)} {tr("· Zero marked by a vertical line")}</small>
    <details><summary>{tr("Bar values and evidence")}</summary>
      {bars.map(b=><p key={b.country}>{b.country} · {b.period} · {b.value} {tr(unit)} {tr("· vintage")} {b.vintage} · {tr(b.evidence_label)} · {tr(b.quality_grade)}</p>)}
    </details>
  </div>
}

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
  function select(group:string[]){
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

export function Country({snapshot,filter,select,onCompare}:Props & {onCompare?:(peer:string)=>void}) {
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
  const {data:d,error}=useQuery<Profile>('/api/country?'+q,queryId(snapshot))
  const card=economy?.cards.find(c=>c.indicator_id===metric)
  const focus=d?.items.find(r=>r.indicator_id===metric)
  if(!d) return <p role="status">{tr(error || 'Loading country profile…')}</p>
  const history=d.history.filter(r=>ids.includes(r.indicator_id))
  function exportHistory(){
    download(country+'-indicators-'+range,snapshot,[
      ['economy','indicator','period','value','unit','frequency','source','vintage','evidence','quality','missing_reason'],
      ...history.map(r=>[country,r.indicator_id,r.period,r.value,r.unit,r.frequency,r.source,r.vintage,r.evidence_label,r.quality_grade,r.missing_reason]),
    ])
  }
  return <div className="cmp">
    <div className="cmp-split countryLead">
      <section className="cmp-trend">
        <div className="countryTitle"><h2>{tr(focus?.name)}</h2>
          {card?.latest && <span>{tr(dateLabel(card.latest.period,card.latest.frequency))} · {tr(card.latest.frequency)}</span>}
        </div>
        {card?.latest && focus ? <>
          <div className="countryReading">
            <ProfileValue item={focus}/>
            {focus.change && <div><strong>{profileChange(focus.change.display,zh)}</strong>
              <small>{tr('vs')} {tr(dateLabel(focus.change.prior_period,focus.frequency))}{focus.change.basis==='wave' && (zh?' 调查':' survey')}</small>
            </div>}
          </div>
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
          <select aria-label={tr("Peer economy")} value={peer} onChange={e=>selectGroup([country,e.target.value])}>
            {invalid&&<option disabled value="">{zh?'请选择经济体':'Select an economy'}</option>}
            {peers.map(e=><EconomyOption key={e.iso} iso={e.iso} name={tr(e.name)}/>)}
          </select>
        </div>
        {custom&&<p>{zh?'跨国比较已选 '+group.length+' 个经济体。选择其他对照国将改为两国比较。':
          'Comparison view has '+group.length+' selected. Changing the peer here switches to a pair.'}</p>}
        {invalid?<InvalidSelection/>:d.bars.length ? <>
          <p>{tr(metrics[metric].label)} · {tr(stamp(d.bars[0].period,focus?.frequency??'annual'))}{d.bars[0].period.length===4?tr(' · 12-month mean'):''}</p>
          <Bars bars={d.bars} styles={d.styles} unit={focus?.unit_display??''} snapshot={snapshot}/>
        </> : <p>{tr(d.warnings[0]||'Choose another economy to compare.')}</p>}
        <Notes notes={d.bars.length?d.warnings:d.warnings.slice(1)}/>
        {peer && onCompare && <button className="secondary" onClick={()=>onCompare(peer)}>
          {custom?(zh?'只比较 '+country+' 和 '+peer:'Compare only '+country+' and '+peer):tr("Open comparison")} <ArrowUpRight size={15}/>
        </button>}
      </section>
    </div>
    <CountryProfile annualValues={d.annual_values} items={d.items} served={d.served} economy={economy?.name??country} metric={metric}
      ids={ids} focus={id=>select({metric:id})} toggle={id=>update(toggle(extras,id))}/>
    <section className="countryHistory">
      <div className="cmp-row">
        <h3 id="country-history" tabIndex={-1}>{tr("Indicator history ·")} {tr(range)}</h3>
        <button className="secondary" disabled={!history.length} onClick={exportHistory}><Download size={14}/>{tr("History CSV")}</button>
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

const month=(s:string)=>Number(s.slice(0,4))*12+Number(s.slice(5,7))
function SurveyGap({d,field}:{d:Matrix,field:'value'|'indexed'}){
  const {zh,tr}=useLanguage()
  const gaps=d.cells.map(row=>surveyGaps(row,d.periods,field))
  const years=[...new Set(gaps.flatMap(list=>list.map(g=>g.year)))].sort()
  const [year,setYear]=useState(years[0])
  if(!years.length)return null
  return <div className="cmp-gaps">
    <label>{zh?'查看调查空档':'Inspect a survey gap'} <select value={year} onChange={e=>setYear(Number(e.target.value))}>
      {years.map(y=><option key={y}>{y}</option>)}
    </select></label>
    <div aria-live="polite">{gaps.map((list,i)=>{
      const gap=list.find(g=>g.year===year)
      if(!gap)return null
      const reading=(j:number)=>d.periods[j].slice(0,4)+' · '+fmt(d.cells[i][j][field])+(field==='value'?'%':'')
      return <p key={i}>{tr(d.countries[i])} · {year}{zh?' 无读数，两次实测之间缺 '+gap.missing+' 年':' unavailable, '+gap.missing+' missing year(s) between surveys'}
        {' · '}{reading(gap.previous)} → {reading(gap.next)}</p>
    })}</div>
  </div>
}

function Lines({d,indexed,survey,calendar}:{d:Matrix,indexed:boolean,survey:boolean,calendar:boolean}){
  const {tr,zh}=useLanguage()
  const {periods,countries,cells,styles,frequency}=d
  const key=indexed?'indexed':'value'
  const {columns,initial}=useMemo(()=>chartColumns(d,key,survey,calendar),[d,key,survey,calendar])
  const [cursor,move]=useState(initial)
  const [connected,setConnected]=useOption<boolean>('waveLines',true,v=>typeof v==='boolean')
  const [highlight,emphasize]=useState('')
  const guides=useMemo(()=>survey?cells.map(row=>surveyBridges(row,periods,key)):[],[survey,cells,periods,key])
  const canConnect=guides.some(pairs=>pairs.length>0)
  const chart=useRef<HTMLDivElement>(null)
  const [width,resize]=useState(760)
  useLayoutEffect(()=>{
    if(!chart.current)return
    const observer=new ResizeObserver(([entry])=>resize(Math.max(230,entry.contentRect.width)))
    observer.observe(chart.current)
    return ()=>observer.disconnect()
  },[])
  const values=cells.flatMap(row=>row.flatMap(c=>c[key]==null?[]:[c[key]]))
  if(!values.length) return <p>{tr("No values to plot in this window.")}</p>
  const low=Math.min(...values), high=Math.max(...values)
  const axis=survey?scale(values.map(value=>({value}))):null
  const min=axis&&low>=0?Math.max(0,axis.min):low
  const max=axis&&high<=100?Math.min(100,axis.max):high
  const levels=axis?axis.ticks.filter(t=>min<=t&&t<=max):
    min===max?[min]:Array.from({length:5},(_,i)=>min+i*(max-min)/4)
  const start=columns[0], end=columns.at(-1)!
  const first=month(periods[start]), last=month(periods[end])
  const step=frequency==='annual'?12:frequency==='quarterly'?3:1
  const left=survey?Math.max(44,...levels.map(t=>short(t).length*8+20)):65
  const right=width-(survey?22:37)
  const x=(i:number)=>first===last?(left+right)/2:left+(month(periods[i])-first)*(right-left)/(last-first)
  function inspect(e:PointerEvent<SVGSVGElement>){
    const offset=e.clientX-e.currentTarget.getBoundingClientRect().left
    let candidate=start
    for(const i of columns) if(Math.abs(x(i)-offset)<Math.abs(x(candidate)-offset)) candidate=i
    move(candidate)
  }
  const y=(v:number)=>min===max?143:274-252*(v-min)/(max-min)
  const middle=Math.floor(periods.length/2)
  const ticks=survey?columns:periods.length===1?[0]:x(middle)-left>86 && right-x(middle)>86?[0,middle,end]:[0,end]
  const crowded=survey&&ticks.some((i,n)=>n>0&&x(i)-x(ticks[n-1])<38)
  const showGuide=canConnect&&connected
  const message=showGuide
    ?(zh?'圆点为实测值，虚线间的缺测年份未补值。':'Dots show survey values. Dashes leave gaps unfilled.')
    :(zh?'圆点是实测值，各国调查年份可能不同。':'Dots show observations. Survey years may differ.')
  return <>
    {survey&&<div className="cmp-survey">
      <span id="cmp-survey-note">{message}</span>
      {canConnect&&<label><input type="checkbox" checked={connected} onChange={e=>setConnected(e.target.checked)}/>
        {zh?'连接调查点':'Link dots'}</label>}
    </div>}
    <div className="cmp-series">
      <div className="cmp-chart" ref={chart}>
        <svg viewBox={'0 0 '+width+' '+(crowded?324:310)} aria-describedby={survey?'cmp-survey-note':undefined} onPointerDown={inspect} onPointerMove={inspect} role="img" aria-label={tr("Selected economies over time")}>
          {levels.map(v=><g key={v}>
            <path d={'M'+left+' '+y(v)+'H'+right} stroke="#dfe6eb"/>
            <text x={left-9} y={y(v)+5} textAnchor="end">{tr(short(v))}{survey?'%':''}</text>
          </g>)}
          {ticks.map((i,n)=><text key={i} x={x(i)} y={crowded&&n%2?317:300} textAnchor="middle"
            fontWeight={survey&&cursor===i?750:undefined}>{tr(stamp(periods[i],frequency))}</text>)}
          <path d={'M'+x(cursor)+' 12v266'} stroke="#526577" strokeDasharray="4 4"/>
          {countries.map((iso,j)=>{
            const style=styles[iso], row=cells[j]
            const continuous=(i:number)=>row[i]?.[key]!=null && row[i-1]?.[key]!=null && month(periods[i])-month(periods[i-1])===step
            const line=row.map((c,i)=>c[key]==null?'':(continuous(i)?'L':'M')+x(i)+' '+y(c[key])).join(' ')
            return <g key={iso} data-series={iso} opacity={highlight&&highlight!==iso ? .16 : 1}>
              {showGuide&&guides[j].map(([a,b])=><path key={a} className="cmp-bridge"
                d={'M'+x(a)+' '+y(row[a][key]!)+'L'+x(b)+' '+y(row[b][key]!)}
                stroke={style.color} strokeWidth={highlight===iso?2.5:Math.min(1.9,style.width)}
                strokeDasharray="5 4" fill="none" pointerEvents="none" aria-hidden="true"/>)}
              <path d={line} stroke={style.color} strokeWidth={style.width} strokeDasharray={style.dash==='dash'?'7 4':style.dash==='dot'?'2 3':undefined} fill="none"/>
              {row.map((c,i)=>c[key]!=null && (survey || i===cursor || (!continuous(i) && !continuous(i+1))) &&
                <circle key={i} cx={x(i)} cy={y(c[key])} r={i===cursor?5:survey?4:3} fill={style.color} stroke="white"/>)}
            </g>
          })}
        </svg>
      </div>
      <label className="cmp-inspect">{tr("Inspect")} {tr(stamp(periods[cursor],frequency))}
        <input type="range" min={0} max={columns.length-1} disabled={columns.length===1}
          value={columns.indexOf(cursor)} aria-valuetext={tr(stamp(periods[cursor],frequency))}
          onChange={e=>move(columns[Number(e.target.value)])}/>
      </label>
      <div className="cmp-legend" aria-live="polite">
        {countries.map((iso,j)=>{
          const value=cells[j][cursor][key]
          const text=!indexed&&d.raw_unit.startsWith('percent')&&value!=null
            ?profileValue(value,d.raw_unit,zh).number+'%':fmt(value)
          const item=<span key={iso}><i style={{background:styles[iso].color}}/>{tr(iso)} <b>{text}</b></span>
          return survey&&countries.length>1?<button key={iso} aria-pressed={highlight===iso}
            title={zh?'突出显示该经济体':'Highlight this economy'}
            onClick={()=>emphasize(highlight===iso?'':iso)}>{item}</button>:item
        })}
      </div>
    </div>
    {indexed&&d.base&&<small>{tr(stamp(d.base,d.frequency))} = 100 · {zh?'各国以自身基期为 100，只比较相对变化。':'Each economy starts at 100 in the base period. Compare relative changes only.'}</small>}
    {survey&&canConnect&&<SurveyGap d={d} field={key}/>}
  </>
}

function Grid({d,indexed,heat}:{d:Matrix,indexed:boolean,heat:boolean}){
  const {tr}=useLanguage()
  const key=indexed?'indexed':'value'
  const values=d.cells.flatMap(row=>row.flatMap(c=>c[key]==null?[]:[c[key]]))
  const min=Math.min(...values), max=Math.max(...values)
  return <div className="cmp-scroll" tabIndex={0} role="region" aria-label={tr("Comparison grid")}>
    <table className="cmp-grid">
      <thead><tr><th>{tr("Period")}</th>{d.countries.map(iso=><th key={iso}>{tr(iso)}</th>)}</tr></thead>
      <tbody>{d.periods.map((_,n)=>{
        const i=d.periods.length-1-n
        return <tr key={i}><th>{tr(stamp(d.periods[i],d.frequency))}</th>{d.cells.map((row,j)=>{
          const c=row[i],v=c[key]
          const level=v==null?0:(v-min)/(max-min||1)
          return <td key={j} style={heat && v!=null?{backgroundColor:'hsl(166 52% '+(95-level*68)+'%)',color:level>.82?'white':'#092c27'}:undefined}>
            {tr(v==null?(c.missing_reason || c.state.replaceAll('_',' ')):heat?fmt(v):v)}
          </td>
        })}</tr>
      })}</tbody>
    </table>
  </div>
}

const modes=['Trend','Common period','Indexed','Heatmap'] as const
type Mode=typeof modes[number]

function signedGap(delta:number|null,d:Matrix,indexed:boolean,zh:boolean){
  if(delta==null)return '—'
  const sign=delta>0?'+':''
  if(indexed)return sign+fmt(delta)+(zh?' 点':' pts')
  const {number,suffix}=profileValue(delta,d.raw_unit,zh)
  return sign+number+(d.raw_unit.startsWith('percent')?(zh?' 个百分点':' pp'):suffix)
}

function ReadingGaps({d,mode,snapshot,calendar}:{d:Matrix,mode:Mode,snapshot:Snapshot,calendar:boolean}){
  const {zh,tr}=useLanguage()
  const [reference,setReference]=useState(d.countries[0])
  const name=(iso:string)=>tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)
  const indexed=d.cross_currency||mode==='Indexed'
  if(indexed&&!d.base)return null
  const field=indexed?'indexed':mode==='Common period'?'bars':'value'
  const shared=sharedReading(d,field)
  const amount=(v:number|null)=>{
    if(indexed)return fmt(v)
    const {number,suffix}=profileValue(v,d.raw_unit,zh)
    return number+suffix
  }
  if(d.countries.length===2&&calendar&&d.periods.length>1){
    const [a,b]=d.countries
    return <details className="cmp-yearly" open={d.periods.length<=12}>
      <summary>{zh?'逐年差距':'Annual differences'} · {name(a)} − {name(b)}</summary>
      <div className="cmp-scroll" tabIndex={0}>
        <table><thead><tr><th>{zh?'年份':'Year'}</th><th>{name(a)}</th><th>{name(b)}</th><th>{a} − {b}</th></tr></thead>
          <tbody>{d.periods.map(p=>{
            const [first,second]=differences(d,p,b,indexed?'indexed':'value')
            return <tr key={p}><th>{p.slice(0,4)}</th><td>{amount(first.value)}</td><td>{amount(second.value)}</td><td>{signedGap(first.delta,d,indexed,zh)}</td></tr>
          })}</tbody>
        </table>
      </div>
    </details>
  }
  if(d.countries.length<3)return null
  const period=shared?.period??(field==='bars'?undefined:d.periods.findLast((_,i)=>d.cells.some(row=>row[i][field]!=null)))
  if(!period)return null
  const rows=differences(d,period,reference,field)
  return <div className="cmp-reference">
    <label>{zh?'参照国':'Reference'} <select value={reference} onChange={e=>setReference(e.target.value)}>
      {d.countries.map(id=><EconomyOption key={id} iso={id} name={name(id)}/>)}
    </select> · {shared?(zh?'共同期':'Shared period'):(zh?'无全组共同期，仅对照有值国家':'No shared period. Only paired observations shown')} {tr(stamp(period,d.frequency))}</label>
    <div className="cmp-scroll" tabIndex={0}>
      <table><thead><tr><th>{zh?'经济体':'Economy'}</th><th>{indexed?(zh?'指数':'Index'):tr(d.unit)}</th><th>{zh?'本国':'Economy'} − {name(reference)}</th></tr></thead>
        <tbody>{rows.map(row=><tr key={row.country}><th>{name(row.country)}</th><td>{amount(row.value)}</td>
          <td>{signedGap(row.delta,d,indexed,zh)}</td></tr>)}</tbody></table>
    </div>
  </div>
}

function CalendarCoverage({d,snapshot,indexed=d.cross_currency}:{d:Matrix,snapshot:Snapshot,indexed?:boolean}){
  const {zh,tr}=useLanguage()
  // "common" controls raw-value bars, which are disabled across currencies.
  // Count the displayed index columns, including valid zeroes, independently.
  const shared=indexed?d.periods.filter((_,j)=>d.cells.every(row=>row[j].indexed!=null)).length:d.common.length
  const missing=d.countries.flatMap((iso,i)=>{
    const years=d.periods.filter((_,j)=>d.cells[i][j].value==null).map(p=>p.slice(0,4))
    return years.length?[tr(snapshot.economies.find(e=>e.iso===iso)?.name??iso)+(zh?' 缺 ':' missing ')+years.join(zh?'、':', ')]:[]
  })
  return <p className="cmp-coverage">{zh?d.periods.length+' 个日历年 · '+shared+' 年有共同观测':
    d.periods.length+' calendar years · '+shared+' with shared observations'}
    {missing.length>0&&<> · {missing.join(' · ')}</>}
  </p>
}

function ComparisonSummary({d,mode,snapshot,dates}:{d:Matrix,mode:Mode,snapshot:Snapshot,dates?:CalendarWindow}){
  const {zh,tr}=useLanguage()
  const index=d.cross_currency||mode==='Indexed'
  if(index&&!d.base)return null
  const common=mode==='Common period'&&!index
  const match=sharedReading(d,index?'indexed':common?'bars':'value')
  if(!match)return <span>{zh?'所选经济体没有共同的观测期。试试扩大时间范围或减少选择。':'No shared period. Try a longer range or fewer economies.'}</span>
  const {period,readings}=match
  const high=Math.max(...readings.map(r=>r.value))
  const low=Math.min(...readings.map(r=>r.value))
  const pair=readings.length===2
  const unit=index?'index':d.raw_unit
  const format=(value:number)=>{
    if(index)return fmt(value)
    const {number,suffix}=profileValue(value,unit,zh)
    return number+suffix
  }
  const label=dates&&dates.from===dates.through?(zh?'指定年份':'Requested year'):
    common?(period.length===4?(zh?'年均':'Annual mean'):(zh?'所选期间':'Selected period')):
    index?(zh?'同期指数':'Shared index'):(zh?'最近共同期':'Latest shared period')
  function reading(value:number,ids:string[],prefix?:string){
    const name=tr(snapshot.economies.find(e=>e.iso===ids[0])?.name??ids[0])
    return <span key={ids[0]} className="cmp-value">
      {prefix&&<span>{prefix}</span>}
      <Flag iso={ids[0]}/>{name}{ids.length>1&&(zh?'等 '+ids.length+' 个':' +'+(ids.length-1))}
      <b>{format(value)}</b>
    </span>
  }
  const gap=deltaValue(high,low)
  const higher=readings.find(r=>r.value===high)!,lower=readings.findLast(r=>r.value===low)!
  return <>
    <span className="cmp-date">{label} <b>{tr(stamp(period,d.frequency))}</b></span>
    {pair?readings.map(r=>reading(r.value,[r.country])):
      gap===0?<span>{zh?'全部相同':'All equal'} <b>{format(high)}</b></span>:<>
        {reading(high,readings.filter(r=>r.value===high).map(r=>r.country),zh?'最高':'High')}
        {reading(low,readings.filter(r=>r.value===low).map(r=>r.country),zh?'最低':'Low')}
      </>}
    {(pair||gap>0)&&<details className="cmp-formula">
      <summary title={zh?'查看差额计算':'Show calculation'}>
        <span className="cmp-gap">{zh?'相差':'Gap'} <b>{unit.startsWith('percent')
          ?profileValue(gap,unit,zh).number+(zh?' 个百分点':' pp')
          :index?fmt(gap)+(zh?' 点':' pts'):format(gap)}</b></span>
        <span className="cmp-formula-label">{zh?'查看差额计算':'Show calculation'}</span>
        <ChevronDown size={15} aria-hidden="true"/>
      </summary>
      <p>{tr(stamp(period,d.frequency))} · {higher.country} {high} − {lower.country} {low} = {gap} {index?(zh?'指数点':'index points'):unit.startsWith('percent')?(zh?'个百分点':'pp'):tr(d.unit)}</p>
      <p>{index?(zh?'按指数相减，摘要最多显示三位小数。':'Subtract the indices. The summary shows up to three decimal places.'):
        (zh?'先用原始读数相减，再将差额四舍五入到两位小数。小于 0.01 的非零差额显示三位有效数字。':
          'Subtract the original readings, then round the gap to two decimals. Nonzero gaps below 0.01 use three significant digits.')}</p>
    </details>}
  </>
}

export function Comparison(props:Props){
  const {zh}=useLanguage()
  const {country,metric,range}=props.filter
  const dates=calendarWindow(new URLSearchParams(location.search))
  const frequency=props.snapshot.economies.flatMap(e=>e.cards).find(c=>c.indicator_id===metric&&c.latest)?.latest?.frequency
  if(dates===null)return <p role="alert" className="notice">{zh?'比较年份缺失、重复、越界或冲突。请在上方重新选择时间范围。':'Invalid or conflicting comparison years. Select a time range above.'}</p>
  if(dates&&frequency&&frequency!=='annual')return <p role="alert" className="notice">{zh?'指定日历年只适用于年度指标。请改选年度指标或在上方选择时间范围。':'Calendar years require annual data. Select an annual indicator or a time range above.'}</p>
  return <ComparePanel key={JSON.stringify([country,metric,dates??range,props.snapshot.batch_id])} dates={dates} {...props}/>
}

function ComparePanel({snapshot,filter,dates}:Props&{dates?:CalendarWindow}){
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
  const [previous,remember]=useState<{group:string[],options:typeof options,mode:Mode,focus:HTMLElement,scroll:number}|null>(null)
  const names=(ids:string[])=>ids.map(id=>tr(snapshot.economies.find(e=>e.iso===id)?.name??id)).join(zh?'、':', ')
  function setGroup(list:string[],focus:HTMLElement){
    if(sameGroup(group,list))return
    if(focus.closest('#cmp-countries'))lastCountry.current=focus
    remember(invalid?null:{group,options,mode,focus,scroll:window.scrollY})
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
      previous.focus.focus({preventScroll:true})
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
  const badBasis=!options
  const {data:d,error}=useQuery<Matrix>(group.length&&!badBasis?'/api/comparison?'+q:null,queryId(snapshot))
  const missing=d&&!d.blocked?d.coverage.filter(r=>!r.observed).map(r=>r.country):[]
  const survey=isSurvey(metric)
  const indexed=(mode==='Indexed' && !!d?.base)||!!d?.cross_currency
  function save(){
    if(!d) return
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
    download('comparison-'+metric+'-'+(dates?dates.from+'-'+dates.through:range),snapshot,[
      ['economy','indicator','period','raw','unit','frequency','base','index','state','missing_reason','source','vintage','evidence','quality',
        'shared_max_minus_min','gap_unit','summary_gap_rounding'],...rows,
    ])
  }
  return <div className="cmp" data-compact={collapsed&&!dates&&group.length<=4||undefined}>
    <section className="cmp-choice" aria-label={tr("Compare economies")}>
      <div className="cmp-row cmp-head">
        <h3 id="cmp-choose" tabIndex={-1} aria-live="polite" aria-atomic="true">
          {group.length ? (zh?'已选 '+group.length+' 个经济体':group.length+' selected') : (zh?'选择经济体':'Select economies')}
          <small> · {span}</small>
        </h3>
        <button className="cmp-jump" disabled={!d||!!d.blocked} onClick={()=>visitSection('cmp-results')}>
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
        <button key={e.iso} aria-label={e.iso+' '+tr(e.name)} aria-pressed={group.includes(e.iso)}
          data-empty={!covered.includes(e.iso)||undefined}
          title={tr(e.name)+(covered.includes(e.iso)?'':zh?' · 暂无数据':' · No data')}
          aria-describedby={missing.includes(e.iso)?'cmp-missing':undefined} onClick={event=>setGroup(toggle(group,e.iso),event.currentTarget)}>
          <Flag iso={e.iso}/>{e.iso}
        </button>)}
      </div>
      {!!group.length&&<p className="cmp-names" data-pair={group.length===2}>{names(group)}</p>}
      {previous&&<div className="cmp-restore">
        <span>{zh?'上一组':'Previous'} · {names(previous.group)||(zh?'未选择':'None')} · {span}</span>
        <button type="button" className="cmp-toggle" data-action="undo" onClick={undo}>{zh?'撤销改选':'Undo selection'}</button>
      </div>}
      {!!group.length&&!invalid&&!badBasis&&<div className="cmp-summary" role="status" aria-atomic="true">
        {!d?(error?null:tr('Loading comparison…')):d.blocked?null:
          missing.length?<span id="cmp-missing">{missing.join(zh?'、':', ')} {zh?'在所选期间没有观测值，仍保留在比较中。':'— no observations in this window. Still selected.'}</span>:
          group.length===1?<span>{covered.length===1?(zh?'该指标仅有一个经济体有数据。':'Only one economy has data for this indicator.'):
            (zh?'再选一个经济体，即可查看同期差距。':'Select a second economy to see the gap.')}</span>:
          <ComparisonSummary d={d} mode={mode} snapshot={snapshot} dates={dates}/>}
      </div>}
      {dates&&d&&!d.blocked&&<CalendarCoverage d={d} snapshot={snapshot} indexed={indexed}/>}
    </section>
    {invalid?<InvalidSelection/>:!group.length ? <p role="status">{tr("Select at least one economy above.")}</p> :
      badBasis||(error&&(base||period||annual))?<p role="alert" className="notice">{zh?'无法使用链接中的基期或共同期，请重设后查看。':'The saved base or period cannot be used.'}
        <button className="secondary" onClick={()=>change(emptyBasis)}>{zh?'重设基期和共同期':'Reset base and period'}</button></p>:
      !d ? (error?<p role="alert">{tr(error)}</p>:<div className="cmp-loading" aria-hidden="true"/>) :
      d.blocked ? <p role="alert" className="notice">{tr(d.blocked)}</p> :
      <section className="cmp-result" aria-labelledby="cmp-results">
        <div className="cmp-row cmp-head">
          <h2 id="cmp-results" tabIndex={-1}>{tr(metrics[metric].label)}{indexed&&d.base&&' · '+tr(stamp(d.base,d.frequency))+' = 100'}</h2>
          <button className="cmp-jump" onClick={event=>returnToSelection(event.detail===0)}>
            {zh?'改选经济体':'Edit selection'}<ArrowUp size={15} aria-hidden="true"/>
          </button>
          <div className="cmp-pills">{modes.map(m=>
            <button key={m} aria-pressed={d.cross_currency?m==='Indexed':mode===m}
              disabled={d.cross_currency&&m!=='Indexed'} onClick={()=>choose(m)}>{tr(m)}</button>)}
          </div>
        </div>
        <p className={survey?'cmp-survey-period':undefined}>{tr(indexed?'Index · base = 100':d.unit)} · {survey&&!dates&&range!=='All'
          ?(zh?'各国末次调查往前 '+span:span+' ending at each last survey')
          :<>{survey?(zh?'调查年份':'Survey years'):tr(d.frequency)} · {dates?span:tr(range==='All'?'Full history':range+' from each series’ last observation')}</>}</p>
        {d.cross_currency && <p className="notice">{tr("Each economy uses its own currency. Only relative growth from a shared base is comparable.")}</p>}
        {mode==='Indexed'||d.cross_currency ? !d.eligible ? <p>{tr("Index unavailable. This is")} {tr(d.reason)}.</p> : !d.bases.length ?
            <p>{tr("No common positive base. Try a longer range or remove an economy with missing or zero values.")}</p> :
            <>
              <label>{tr("Common base")} <select value={d.base??''} onChange={e=>change({context,base:e.target.value,period,annual})}>
                {d.bases.map(p=><option key={p} value={p}>{tr(stamp(p,d.frequency))}</option>)}</select></label>
              <small> {tr("Index = 100 × raw value / own base value")}</small>
              <Lines key={q.toString()+'index'} d={d} indexed survey={survey} calendar={!!dates}/>
            </>
        : mode==='Trend' ? <Lines key={q.toString()} d={d} indexed={false} survey={survey} calendar={!!dates}/> :
          mode==='Heatmap' ? <>
            <p>{tr("Darker green marks higher raw values on one shared scale. Unshaded cells have no observation in the window.")}</p>
            <Grid d={d} indexed={false} heat/>
          </> : <>
            {d.frequency==='monthly' && <label><input type="checkbox" checked={annual} onChange={()=>change({context,annual:!annual,base,period:''})}/> {tr("Annual mean of 12 observed months per economy")}</label>}
            {!d.bars.length?<p>{tr("No common")} {tr(annual?'complete year':'period')} {tr("in this selection. Try a longer range or fewer economies.")}</p>:<>
              <label>{tr("Common period")} <select value={d.bars[0].period} onChange={e=>change({context,period:e.target.value,base,annual})}>
                {d.common.slice().reverse().map(p=><option key={p} value={p}>{tr(stamp(p,d.frequency))}</option>)}</select></label>
              <Bars bars={d.bars} styles={d.styles} unit={d.unit} snapshot={snapshot}/>
            </>}
            {d.incomplete.length>0 && <details><summary>{tr("Incomplete years excluded")}</summary>
              {d.incomplete.map(r=><p key={r.country+r.year}>{r.country} · {tr(r.year)} {tr("· missing months")} {tr(r.missing_months.join(', '))}</p>)}
            </details>}
          </>}
        <small className="cmp-copy">{zh?'复制链接会保留所选经济体及顺序、指标和时间范围。重开时按当时的数据批次读取。':
          'Copied links keep the economies in order, indicator and dates. Reopening uses the data batch available then.'}</small>
        <ReadingGaps key={group.join(',')} d={d} mode={mode} snapshot={snapshot} calendar={!!dates}/>
        <Notes notes={d.notes}/>
        <details>
          <summary>{tr("Coverage by economy")}</summary>
          {d.coverage.map(c=><p key={c.country}>{c.country} · {tr(c.observed)} {tr("observed ·")} {tr(c.source_no_data)} {tr("provider gaps ·")} {tr(c.no_record)} {tr("absent records ·")} {tr(c.outside_window)} {tr("outside window")}</p>)}
        </details>
        {d.periods.length>0 && (!d.cross_currency||d.base) && <>
          <div className="cmp-row">
            <h3>{zh?(indexed&&d.base?'指数化数据':'原始数据'):(indexed&&d.base?'Indexed series':'Raw series')} · {d.periods.length} {tr("periods")}</h3>
            <button className="secondary" onClick={save}><Download size={14}/>{tr("Series CSV")}</button>
          </div>
          <Grid d={d} indexed={indexed&&!!d.base} heat={false}/>
          <small>{tr("CSV includes source, evidence, quality and raw values for every series in this window.")}</small>
        </>}
      </section>}
  </div>
}
