import { useLanguage } from './Language.tsx'
import { useLayoutEffect, useRef, useState, type PointerEvent } from 'react'
import { ArrowUpRight, Download } from 'lucide-react'
import { queryId, dateLabel, metrics, type Filter, type Metric, type Snapshot } from './model.ts'
import { useQuery } from './api.ts'
import { Trend } from './Trend.tsx'
import { Flag } from './Overview.tsx'
import './compare.css'
import { CountryProfile, ProfileValue } from './CountryProfile.tsx'
import { profileChange, profileValue, type ProfileItem } from './profileModel.ts'
import { useOption } from './route.ts'

type Props = {snapshot:Snapshot, filter:Filter, select:(p:Partial<Filter>)=>void}
type Styles = Record<string,{color:string,width:number,dash:string}>
type Datum = {
  value:number|null, vintage:string|null, evidence_label:string|null, quality_grade:string|null,
  missing_reason:string|null, source:string|null
}
type Bar = {country:string,period:string,value:number,vintage:string,evidence_label:string,quality_grade:string}
type Cell = Datum & {indexed:number|null,state:string}
type Profile = {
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

export function Country({snapshot,filter,select,onCompare}:Props & {onCompare?:(peer:string)=>void}) {
  const {tr,zh}=useLanguage()
  const {country,metric,range}=filter
  const peers=snapshot.economies.filter(e=>e.iso!==country)
  const [chosen,setPeer]=useOption<string>('peer',country==='USA'?'CHN':'USA',iso=>peers.some(e=>e.iso===iso))
  const peer=peers.find(e=>e.iso===chosen)?.iso ?? peers[0]?.iso ?? ''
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
          <select aria-label={tr("Peer economy")} value={peer} onChange={e=>setPeer(e.target.value)}>{peers.map(e=><option key={e.iso} value={e.iso}>{tr(e.name)}</option>)}</select>
        </div>
        {d.bars.length ? <>
          <p>{tr(metrics[metric].label)} · {tr(stamp(d.bars[0].period,focus?.frequency??'annual'))}{d.bars[0].period.length===4?tr(' · 12-month mean'):''}</p>
          <Bars bars={d.bars} styles={d.styles} unit={focus?.unit_display??''} snapshot={snapshot}/>
        </> : <p>{tr(d.warnings[0]||'Choose another economy to compare.')}</p>}
        <Notes notes={d.bars.length?d.warnings:d.warnings.slice(1)}/>
        {peer && onCompare && <button className="secondary" onClick={()=>onCompare(peer)}>{tr("Open comparison")} <ArrowUpRight size={15}/></button>}
      </section>
    </div>
    <CountryProfile items={d.items} served={d.served} economy={economy?.name??country} metric={metric}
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
function Lines({d,indexed}:{d:Matrix,indexed:boolean}){
  const {tr}=useLanguage()
  const {periods,countries,cells,styles,frequency}=d
  const [cursor,move]=useState(periods.length-1)
  const chart=useRef<HTMLDivElement>(null)
  const [width,resize]=useState(760)
  useLayoutEffect(()=>{
    if(!chart.current)return
    const observer=new ResizeObserver(([entry])=>resize(Math.max(230,entry.contentRect.width)))
    observer.observe(chart.current)
    return ()=>observer.disconnect()
  },[])
  const key=indexed?'indexed':'value'
  const values=cells.flatMap(row=>row.flatMap(c=>c[key]==null?[]:[c[key]]))
  if(!values.length) return <p>{tr("No values to plot in this window.")}</p>
  const min=Math.min(...values), max=Math.max(...values)
  const first=month(periods[0]), last=month(periods.at(-1)!)
  const step=frequency==='annual'?12:frequency==='quarterly'?3:1
  const left=65, right=width-37
  const x=(i:number)=>first===last?(left+right)/2:left+(month(periods[i])-first)*(right-left)/(last-first)
  function inspect(e:PointerEvent<SVGSVGElement>){
    const offset=e.clientX-e.currentTarget.getBoundingClientRect().left
    let candidate=0
    for(let i=1;i<periods.length;i++) if(Math.abs(x(i)-offset)<Math.abs(x(candidate)-offset)) candidate=i
    move(candidate)
  }
  const y=(v:number)=>min===max?143:274-252*(v-min)/(max-min)
  const middle=Math.floor(periods.length/2)
  const ticks=periods.length===1?[0]:x(middle)-left>86 && right-x(middle)>86?[0,middle,periods.length-1]:[0,periods.length-1]
  return <>
    <div className="cmp-chart" ref={chart}>
      <svg viewBox={'0 0 '+width+' 310'} onPointerDown={inspect} onPointerMove={inspect} role="img" aria-label={tr("Selected economies over time")}>
        {(min===max?[min]:Array.from({length:5},(_,i)=>min+i*(max-min)/4)).map(v=><g key={v}>
          <path d={'M'+left+' '+y(v)+'H'+right} stroke="#dfe6eb"/>
          <text x={56} y={y(v)+5} textAnchor="end">{tr(short(v))}</text>
        </g>)}
        {ticks.map(i=><text key={i} x={x(i)} y={300} textAnchor="middle">{tr(stamp(periods[i],frequency))}</text>)}
        <path d={'M'+x(cursor)+' 12v266'} stroke="#526577" strokeDasharray="4 4"/>
        {countries.map((iso,j)=>{
          const style=styles[iso], row=cells[j]
          const continuous=(i:number)=>row[i]?.[key]!=null && row[i-1]?.[key]!=null && month(periods[i])-month(periods[i-1])===step
          const line=row.map((c,i)=>c[key]==null?'':(continuous(i)?'L':'M')+x(i)+' '+y(c[key])).join(' ')
          return <g key={iso}>
            <path d={line} stroke={style.color} strokeWidth={style.width} strokeDasharray={style.dash==='dash'?'7 4':style.dash==='dot'?'2 3':undefined} fill="none"/>
            {row.map((c,i)=>c[key]!=null && (i===cursor || (!continuous(i) && !continuous(i+1))) &&
              <circle key={i} cx={x(i)} cy={y(c[key])} r={i===cursor?5:3} fill={style.color} stroke="white"/>)}
          </g>
        })}
      </svg>
    </div>
    <label className="cmp-inspect">{tr("Inspect")} {tr(stamp(periods[cursor],frequency))}
      <input type="range" min={0} max={periods.length-1} value={cursor} aria-valuetext={tr(periods[cursor])} onChange={e=>move(Number(e.target.value))}/>
    </label>
    <div className="cmp-legend" aria-live="polite">
      {countries.map((iso,j)=><span key={iso}><i style={{background:styles[iso].color}}/>{tr(iso)} <b>{fmt(cells[j][cursor][key])}</b></span>)}
    </div>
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

export function Comparison(props:Props & {peer?:string}){
  const {country}=props.filter
  return <ComparePanel key={country+(props.peer??'')+props.snapshot.batch_id} {...props}/>
}

function ComparePanel({snapshot,filter,peer}:Props & {peer?:string}){
  const {tr}=useLanguage()
  const {country,metric,range}=filter
  const others=snapshot.economies.filter(e=>e.iso!==country)
  const fallbackGroup=[country,...(peer&&others.some(e=>e.iso===peer)?[peer]:others.filter(e=>e.cards.some(c=>c.indicator_id===metric&&c.latest)).slice(0,2).map(e=>e.iso))]
  const [group,updateGroup]=useOption<string[]>('group',fallbackGroup,a=>Array.isArray(a) && new Set(a).size===a.length && a.every(k=>snapshot.economies.some(e=>e.iso===k)))
  const [mode,choose]=useOption<Mode>('mode','Trend',m=>modes.includes(m))
  const initial={context:'',annual:false,base:'',period:''}
  const [options,change]=useOption('basis',initial,o=>o && typeof o.context==='string' && typeof o.annual==='boolean' &&
    [o.base,o.period].every(s=>typeof s==='string' && /^(?:\d{4}(?:-\d{2}-\d{2})?)?$/.test(s)))
  function setGroup(list:string[]){updateGroup(list);change(initial)}
  const context=JSON.stringify([metric,range,group])
  const {annual,base,period}=options.context===context?options:{annual:false,base:'',period:''}
  const q=new URLSearchParams({...fields(filter),countries:group.join(','),annual:annual?'1':'0',base,period})
  if(!base) q.delete('base')
  if(!period) q.delete('period')
  const {data:d,error}=useQuery<Matrix>(group.length?'/api/comparison?'+q:null,queryId(snapshot))
  const indexed=(mode==='Indexed' && !!d?.base)||!!d?.cross_currency
  function save(){
    if(!d) return
    const rows=d.countries.flatMap((iso,i)=>d.cells[i].map((c,j)=>[
      iso,metric,d.periods[j],c.value,d.raw_unit,d.frequency,indexed?d.base:null,indexed?c.indexed:null,
      c.state,c.missing_reason,c.source,c.vintage,c.evidence_label,c.quality_grade,
    ]))
    download('comparison-'+metric+'-'+range,snapshot,[
      ['economy','indicator','period','raw','unit','frequency','base','index','state','missing_reason','source','vintage','evidence','quality'],...rows,
    ])
  }
  return <div className="cmp">
    <section>
      <div className="cmp-row">
        <h3>{tr("Compare economies")}</h3>
        <div className="cmp-presets">
          {d?.presets.map(p=><button key={p.key} title={tr(p.help)} onClick={()=>setGroup(p.countries)}>{tr(p.key==='default'?'First covered':p.label)}</button>)}
          <button onClick={()=>setGroup([country])}>{tr("Focus only")}</button>
        </div>
      </div>
      <div className="cmp-pills">{snapshot.economies.map(e=>
        <button key={e.iso} aria-label={tr(e.name)} aria-pressed={group.includes(e.iso)} onClick={()=>setGroup(toggle(group,e.iso))}>
          <Flag iso={e.iso}/>{e.iso}
        </button>)}
      </div>
    </section>
    {!group.length ? <p role="status">{tr("Select at least one economy above.")}</p> :
      !d ? <p role="status">{tr(error||'Loading comparison…')}</p> :
      d.blocked ? <p role="alert" className="notice">{tr(d.blocked)}</p> :
      <section>
        <div className="cmp-row">
          <h2>{tr(metrics[metric].label)}</h2>
          <div className="cmp-pills">{modes.map(m=>
            <button key={m} aria-pressed={d.cross_currency?m==='Indexed':mode===m}
              disabled={d.cross_currency&&m!=='Indexed'} onClick={()=>choose(m)}>{tr(m)}</button>)}
          </div>
        </div>
        <p>{tr(indexed?'Index · base = 100':d.unit)} · {tr(d.frequency)} · {tr(range==='All'?'Full history':range+' from each series’ last observation')}</p>
        {d.cross_currency && <p className="notice">{tr("Each economy uses its own currency. Only relative growth from a shared base is comparable.")}</p>}
        {d.coverage.filter(r=>!r.observed).map(r=><p key={r.country} className="notice">{r.country} {tr("has no observed value for this selection.")}</p>)}
        {mode==='Indexed'||d.cross_currency ? !d.eligible ? <p>{tr("Index unavailable. This is")} {tr(d.reason)}.</p> : !d.bases.length ?
            <p>{tr("No common positive base. Try a longer range or remove an economy with missing or zero values.")}</p> :
            <>
              <label>{tr("Common base")} <select value={d.base??''} onChange={e=>change({context,base:e.target.value,period,annual})}>
                {d.bases.map(p=><option key={p} value={p}>{tr(stamp(p,d.frequency))}</option>)}</select></label>
              <small> {tr("Index = 100 × raw value / own base value")}</small>
              <Lines key={q.toString()+'index'} d={d} indexed/>
            </>
        : mode==='Trend' ? <Lines key={q.toString()} d={d} indexed={false}/> :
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
        <Notes notes={d.notes}/>
        <details>
          <summary>{tr("Coverage by economy")}</summary>
          {d.coverage.map(c=><p key={c.country}>{c.country} · {tr(c.observed)} {tr("observed ·")} {tr(c.source_no_data)} {tr("provider gaps ·")} {tr(c.no_record)} {tr("absent records ·")} {tr(c.outside_window)} {tr("outside window")}</p>)}
        </details>
        {d.periods.length>0 && (!d.cross_currency||d.base) && <>
          <div className="cmp-row">
            <h3>{tr(indexed&&d.base?'Indexed':'Raw')} {tr("series ·")} {d.periods.length} {tr("periods")}</h3>
            <button className="secondary" onClick={save}><Download size={14}/>{tr("Series CSV")}</button>
          </div>
          <Grid d={d} indexed={indexed&&!!d.base} heat={false}/>
          <small>{tr("CSV includes source, evidence, quality and raw values for every series in this window.")}</small>
        </>}
      </section>}
  </div>
}
