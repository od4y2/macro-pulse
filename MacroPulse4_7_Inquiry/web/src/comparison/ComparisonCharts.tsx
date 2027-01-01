import { features } from '../shared/features.ts'
import { chartColumns, surveyBridges, surveyGaps } from './comparisonModel.ts'
import { useLanguage } from '../shared/Language.tsx'
import { useLayoutEffect, useMemo, useRef, useState } from 'react'
import { provider, scale, type Metric, type Snapshot } from '../shared/model.ts'
import { Crosshair, usePlotWindow, type ReturnFrame } from '../charts/PlotWindow.tsx'
import { Flag } from '../shared/Flag.tsx'
import { profileValue } from './profileModel.ts'
import { useOption } from '../shared/route.ts'
import { type Styles, type Bar, type Matrix } from './comparisonTypes.ts'
import { originalRows, originalSummary, type RateEvidence } from '../research/annualGap.ts'
import { researchNumber } from '../research/researchFormat.ts'
import { fmt, stamp } from './comparisonFormat.ts'

const short = new Intl.NumberFormat('en-US',{notation:'compact',maximumSignificantDigits:4}).format
export function Bars({bars,styles,unit,snapshot,metric,matrix}:{
  bars:Bar[],styles:Styles,unit:string,snapshot:Snapshot,metric:Metric,matrix?:Matrix
}) {
  const {tr,zh}=useLanguage()
  // Attribute the selected bar, or the months entering its annual mean. A
  // historical reading need not have the source of the latest visible card.
  function sources(bar:Bar){
    const includes=(period:string)=>bar.period.length===4?period.startsWith(bar.period+'-'):bar.period===period
    const row=matrix?.cells[matrix.countries.indexOf(bar.country)]
    const labels=matrix&&row?row.flatMap((c,i)=>c.value!=null&&c.source&&includes(matrix.periods[i])?[c.source]:[]):
      snapshot.economies.find(e=>e.iso===bar.country)?.cards.find(c=>c.indicator_id===metric)?.points
        .flatMap(p=>p.value!=null&&includes(p.period)?[provider(p.provider)+' '+p.code]:[])??[]
    return [...new Set(labels)].map(s=>tr(s)).join(' · ')
  }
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
      {metric==='youth_unemployment_rate'&&<p>{zh?'分母为 15–24 岁劳动力。':'Rates cover the labor force aged 15–24.'}</p>}
      {bars.map(b=><p key={b.country}>{b.country} · {b.period} · {b.value} {tr(unit)} · {sources(b)||tr('—')} {tr("· vintage")} {b.vintage} · {tr(b.evidence_label)} · {tr(b.quality_grade)}</p>)}
    </details>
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

// A cursor move changes point markers and readings, never the sample,
// scale or line segments. Keep gaps explicit even at a window boundary.
function lineLayout(d:Matrix,key:'value'|'indexed',start:number,end:number,width:number,survey:boolean,fact:boolean,skip:number){
  const {cells,periods,frequency}=d
  const values=cells.flatMap(row=>row.flatMap(c=>c[key]==null?[]:[c[key]]))
  if(!values.length)return null
  const low=Math.min(...values), high=Math.max(...values)
  const axis=survey||fact?scale(values.map(value=>({value}))):null
  const min=axis&&low>=0?Math.max(0,axis.min):fact&&axis?axis.min:low
  const max=survey&&axis&&high<=100?Math.min(100,axis.max):fact&&axis?axis.max:high
  const levels=axis?axis.ticks.filter(t=>min<=t&&t<=max):
    min===max?[min]:Array.from({length:5},(_,i)=>min+i*(max-min)/4)
  const visible=(i:number)=>i>=start&&i<=end
  const first=month(periods[start]), last=month(periods[end])
  const step=frequency==='annual'?12:frequency==='quarterly'?3:1
  const compact=features.A&&width<490
  const bottom=compact&&fact?164:compact?194:274
  const left=survey||compact?Math.max(fact?52:40,...levels.map(t=>short(t).length*8+20)):65
  const ends=fact&&end!==skip&&start<end&&width-left>224&&cells.every(row=>row[end][key]!=null)
    ?cells.map(row=>row[end][key]!):null
  const right=width-(ends?78:survey||compact?22:37)
  const x=(i:number)=>first===last?(left+right)/2:left+(month(periods[i])-first)*(right-left)/(last-first)
  const y=(v:number)=>min===max?bottom/2:bottom-(bottom-22)*(v-min)/(max-min)
  // Labels identify plotted endpoints, never the previous non-missing value.
  // The cursor has its own legend. Keep close or tied rates apart on screen.
  const labelY=ends?.map(y)
  if(labelY&&Math.abs(labelY[0]-labelY[1])<38){
    const mid=Math.min(bottom-20,Math.max(35,(labelY[0]+labelY[1])/2))
    const upper=labelY[0]<=labelY[1]?0:1
    labelY[upper]=mid-19
    labelY[1-upper]=mid+19
  }
  const paths=cells.map(row=>{
    const continuous=(i:number)=>i!==skip&&i-1!==skip&&i>start && i<=end && row[i]?.[key]!=null && row[i-1]?.[key]!=null && month(periods[i])-month(periods[i-1])===step
    const dots:number[]=[]
    let n=0
    const line=row.map((c,i)=>{
      if(!visible(i)||c[key]==null||i===skip)return ''
      n++
      const joined=continuous(i)
      if(survey||!joined&&!continuous(i+1))dots.push(i)
      return (joined?'L':'M')+x(i)+' '+y(c[key])
    }).join(' ')
    return {line,dots,n}
  })
  return {levels,left,right,bottom,visible,x,y,ends,labelY,paths}
}

function Difference({e,d,x,bottom,left,right,start,end,cursor,edge}:{e:RateEvidence,d:Matrix,x:(i:number)=>number,
  bottom:number,left:number,right:number,start:number,end:number,cursor:number,edge:number}){
  const {zh}=useLanguage()
  const all=originalRows(e)
  const original=originalSummary(e).gap
  const {order,total,omit}=e
  const trial=omit||e.origin
  const max=Math.max(Math.abs(original),...all.map(r=>r.distance))||1
  const y=(v:number)=>bottom+114-49*v/max
  const width=Math.min(28,Math.max(1,(right-left)/Math.max(1,end-start)*.58))
  const signed=(n:number)=>(n>0?'+':'')+researchNumber(n,3)
  const gap=(i:number)=>all.find(r=>r.year===d.periods[i].slice(0,4))
  const selected=gap(cursor)
  return <g className="signedGap">
    <text x={3} y={bottom+49} fontWeight="650">{order.join(' − ')} · {zh?'百分点':'pp'}</text>
    <text x={edge-4} textAnchor="end" y={bottom+49}>{selected?(selected.year===omit?'× ':'')+selected.year+'  '+signed(selected.gap):'—'}</text>
    {[max,0,-max].map(v=><text key={v} x={left-7} y={y(v)+4} textAnchor="end">{v?short(v):0}</text>)}
    {d.periods.map((_,i)=>{
      if(i<start||i>end)return
      const r=gap(i)
      if(!r)return
      const color=d.styles[order[Number(r.gap<0)]].color
      if(r.year===omit)return <path key={i} data-gap-excluded={omit} d="M-5 -5L5 5M5 -5L-5 5" stroke={color}
        strokeWidth={3} transform={'translate('+x(i)+' '+y(r.gap)+')'}/>
      return <rect key={i} data-gap={r.gap} x={x(i)-width/2} y={Math.min(y(0),y(r.gap))} fill={color}
        width={width} height={Math.max(1,Math.abs(y(0)-y(r.gap)))} opacity={i===cursor?1:.72}/>
    })}
    <path d={'M'+left+' '+y(0)+'H'+right} stroke="currentColor"/>
    {(trial?[original,total.gap]:[original]).map((v,i)=><g key={i}>
      <path d={'M'+left+' '+y(v)+'H'+right} stroke="currentColor" strokeDasharray={i?'2 3':'9 4'} strokeWidth="1"/>
      <text x={3} y={bottom+185+i*17}>{i?(zh?'··· 对照均差 ':'··· Trial mean '):(zh?'— — 原均差 ':'— — Original mean ')}{signed(v)}</text>
    </g>)}
  </g>
}

export function Lines({d,indexed,survey,calendar,fact,snapshot,returnFrame}:{
  d:Matrix,indexed:boolean,survey:boolean,calendar:boolean,fact?:RateEvidence,snapshot?:Snapshot,returnFrame?:ReturnFrame
}){
  const {tr,zh}=useLanguage()
  const {periods,countries,cells,styles,frequency}=d
  const pairLayout=features.A&&countries.length===2&&!survey
  const key=indexed?'indexed':'value'
  const {columns,initial}=useMemo(()=>chartColumns(d,key,survey,calendar||features.A),[d,key,survey,calendar])
  const zoom=usePlotWindow(columns.length,columns.indexOf(initial),()=>columns.map(i=>periods[i]),returnFrame)
  const cursor=columns[zoom.cursor]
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
  const start=columns[zoom.lo], end=columns[zoom.hi],rate=!!fact
  const skip=fact?.omit?periods.findIndex(p=>p.slice(0,4)===fact.omit):-1
  const layout=useMemo(()=>lineLayout(d,key,start,end,width,survey,rate,skip),[d,key,start,end,width,survey,rate,skip])
  if(!layout)return <p>{tr("No values to plot in this window.")}</p>
  const {levels,left,right,bottom,visible,x,y,ends,labelY,paths}=layout
  const distinguish=!survey&&countries.length===2&&countries.every(iso=>styles[iso].dash==='solid')
  const selected=tr(stamp(periods[cursor],frequency))
  const pair=fact?.rows.find(row=>row.year===periods[cursor].slice(0,4))
  const name=(iso:string)=>tr(snapshot?.economies.find(e=>e.iso===iso)?.name??iso)
  const focus=cells[highlight?countries.indexOf(highlight):0][cursor][key]
  const readout=[selected,...countries.map((iso,i)=>iso+' '+fmt(cells[i][cursor][key])),
    tr(indexed?'Index · base = 100':d.unit),fact&&(pair?countries.join(' − ')+' = '+pair.gap+' pp':cursor===skip?(zh?'对照剔除年':'Excluded from trial'):'—')].filter(Boolean).join(' · ')
  const middle=Math.floor((start+end)/2)
  const everyYear=features.A&&frequency==='annual'&&zoom.hi>zoom.lo&&(right-left)/(zoom.hi-zoom.lo)>53
  const ticks=survey||everyYear?columns.slice(zoom.lo,zoom.hi+1):start===end?[start]:
    x(middle)-left>86&&right-x(middle)>86?[start,middle,end]:[start,end]
  const crowded=survey&&ticks.some((i,n)=>n>0&&x(i)-x(ticks[n-1])<38)
  const showGuide=canConnect&&connected
  const message=showGuide
    ?(zh?'圆点为实测值，虚线间的缺测年份未补值。':'Dots show survey values. Dashes leave gaps unfilled.')
    :(zh?'圆点是实测值，各国调查年份可能不同。':'Dots show observations. Survey years may differ.')
  const explanation=survey&&<div className="cmp-survey">
      <span id="cmp-survey-note">{message}</span>
      {canConnect&&<label><input type="checkbox" checked={connected} onChange={e=>setConnected(e.target.checked)}/>
        {zh?'连接调查点':'Link dots'}</label>}
    </div>
  return <>
    {!features.A&&explanation}
    <div className="cmp-series" data-survey={survey&&features.A||undefined} data-pair={pairLayout||undefined}>
      <div className="cmp-chart" ref={chart}>
        <svg data-from={zoom.zoomed?periods[start]:undefined} data-to={zoom.zoomed?periods[end]:undefined}
          data-n={zoom.zoomed?paths.map(p=>p.n).join(','):undefined}
          data-period={periods[cursor]} data-highlight={highlight} viewBox={'0 0 '+width+' '+(fact?bottom+(fact.origin||fact.omit?210:194):crowded?324:bottom+36)} aria-describedby={survey?'cmp-survey-note':undefined} {...zoom.slider(tr('Selected economies over time'),readout,i=>x(columns[i]))}>
          {fact&&<Difference e={fact} d={d} edge={width} {...{x,bottom,left,right,start,end,cursor}}/>}
          {levels.map(v=><g key={v}>
            <path d={'M'+left+' '+y(v)+'H'+right} stroke={fact&&v===0?"currentColor":"#dfe6eb"} opacity={fact&&v===0 ? .38 : 1}/>
            <text x={left-9} y={y(v)+5} textAnchor="end">{tr(short(v))}{survey||fact?'%':''}</text>
          </g>)}
          {ticks.map((i,n)=><text key={i} x={x(i)} y={crowded&&n%2?317:bottom+26} textAnchor="middle"
            fontWeight={(survey||fact)&&cursor===i?750:undefined}>{tr(stamp(periods[i],frequency))}</text>)}
          <Crosshair x={x(cursor)} y={fact||focus==null?null:y(focus)} top={12} bottom={bottom+4} left={left} right={right}/>
          {countries.map((iso,j)=>{
            const style=styles[iso], row=cells[j]
            const {line,dots}=paths[j]
            const markers=cursor!==skip&&row[cursor][key]!=null&&!dots.includes(cursor)?[...dots,cursor]:dots
            return <g key={iso} data-series={iso} opacity={highlight&&highlight!==iso ? .16 : 1}>
              {showGuide&&guides[j].map(([a,b])=>visible(a)&&visible(b)&&<path key={a} className="cmp-bridge"
                d={'M'+x(a)+' '+y(row[a][key]!)+'L'+x(b)+' '+y(row[b][key]!)}
                stroke={style.color} strokeWidth={highlight===iso?2.5:Math.min(1.9,style.width)}
                strokeDasharray="5 4" fill="none" pointerEvents="none" aria-hidden="true"/>)}
              <path d={line} stroke={style.color} strokeWidth={fact?2.6:style.width} strokeDasharray={style.dash==='dash'||distinguish&&j===1?'7 4':style.dash==='dot'?'2 3':undefined} fill="none"/>
              {markers.map(i=>
                <circle key={i} cx={x(i)} cy={y(row[i][key]!)} r={i===cursor?(fact?6:5):survey?4:3} fill={style.color} stroke="white"/>)}
              {visible(skip)&&<g data-omit={fact?.omit} transform={'translate('+x(skip)+' '+y(row[skip][key]!)+')'}>
                <path d="M-5 -5L5 5M-5 5L5 -5" stroke={style.color} strokeWidth="2.5"/>
              </g>}
            </g>
          })}
          {ends&&labelY&&countries.map((iso,j)=>{
            const value=researchNumber(ends[j],3)+'%'
            const showValue=cursor===end&&value.length<=8
            return <g className="seriesEnd" key={iso} aria-hidden="true" pointerEvents="none">
              <path d={'M'+(right+6)+' '+y(ends[j])+'L'+(right+15)+' '+labelY[j]} fill="none" stroke={styles[iso].color} strokeWidth="1.75"/>
              <text x={right+19} y={labelY[j]+(showValue?-2:4)}>{iso}
                {showValue&&<tspan x={right+19} dy="15">{value}</tspan>}
              </text>
            </g>
          })}
        </svg>
      </div>
      {fact?.omit&&<small>× {fact.omit}{zh?' 年两国原值，仅在对照均值中剔除。':' raw values, excluded from both trial means.'}</small>}
      <label className="cmp-inspect">{tr("Inspect")} {selected}
        <input type="range" min={zoom.lo} max={zoom.hi} disabled={columns.length===1}
          value={zoom.cursor} aria-valuetext={selected}
          onChange={e=>zoom.move(Number(e.target.value))}/>
      </label>
      <div className="cmp-legend" aria-live="polite" aria-atomic="true">
        {pairLayout&&<time dateTime={periods[cursor]}>{selected}{zh&&frequency==='annual'?' 年':''}</time>}
        {countries.map((iso,j)=>{
          const value=cells[j][cursor][key]
          const swatch=<i style={{background:styles[iso].color,...(distinguish&&j===1?
            {maskImage:'linear-gradient(90deg, black 39%, transparent 39% 61%, black 61%)'}:{})}}/>
          if(fact)return <span key={iso}>
            {swatch}{iso}{' '}<small>{name(iso)}</small>
            <b>{value==null?'—':researchNumber(value,3)+'%'}</b>
          </span>
          const text=!indexed&&d.raw_unit.startsWith('percent')&&value!=null
            ?profileValue(value,d.raw_unit,zh).number+'%':fmt(value)
          const item=<span key={iso}>{swatch}{tr(iso)} {pairLayout&&<small>{name(iso)}</small>}<b>{text}</b></span>
          return survey&&countries.length>1?<button key={iso} aria-pressed={highlight===iso}
            title={zh?'突出显示该经济体':'Highlight this economy'}
            onClick={()=>emphasize(highlight===iso?'':iso)}>{item}</button>:item
        })}
        {fact&&<div className="cursorGap">
          {pair?<>{pair.gap===0?(zh?'两国持平':'Equal rates'):
            name(countries[pair.gap>0?0:1])+(zh?'高于':' above ')+name(countries[pair.gap>0?1:0])}
            <div><b>{researchNumber(pair.distance,3)}</b>{zh?' 个百分点':' pp'}</div></>:
            cursor===skip?(zh?'对照剔除年':'Excluded from trial'):(zh?'当年缺少共同读数':'No matched values this year')}
        </div>}
      </div>
      <details className="observedInputs">
        <summary>{zh?'核对光标原值与来源':'Values and sources at cursor'} · {periods[cursor]}</summary>
        {countries.map((iso,i)=>{
          const c=cells[i][cursor]
          return <p key={iso}>{iso} · {c.value??'—'} {tr(d.unit)} · {c.source??'—'} · {tr('Vintage')} {c.vintage??'—'} · {tr(c.missing_reason??c.state)} · {c.quality_grade??'—'}</p>
        })}
      </details>
    </div>
    {features.A&&explanation}
    {zoom.controls(i=>tr(stamp(periods[columns[i]],frequency)),(a,b)=>
      cells.every((row,j)=>!d.coverage[j].observed||row.slice(columns[a],columns[b]+1).some(c=>c[key]!=null)))}
    <small>{tr(indexed?'Index · base = 100':d.unit)} · {[...new Set(cells.map(row=>row[cursor].source).filter(Boolean))].map(v=>tr(v)).join(' · ')||tr('No value')}</small>
    {indexed&&d.base&&<small>{tr(stamp(d.base,d.frequency))} = 100 · {zh?'各国以自身基期为 100，只比较相对变化。':'Each economy starts at 100 in the base period. Compare relative changes only.'}</small>}
    {survey&&canConnect&&<SurveyGap d={d} field={key}/>}
  </>
}

export function Grid({d,indexed,heat,highlight,omit}:{omit?:string,highlight?:string,d:Matrix,indexed:boolean,heat:boolean}){
  const {tr,zh}=useLanguage()
  const key=indexed?'indexed':'value'
  const values=d.cells.flatMap(row=>row.flatMap(c=>c[key]==null?[]:[c[key]]))
  const min=Math.min(...values), max=Math.max(...values)
  return <div className="cmp-scroll" tabIndex={0} role="region" aria-label={tr("Comparison grid")}>
    <table className="cmp-grid" data-heat={heat||undefined}>
      <thead><tr><th>{tr("Period")}</th>{d.countries.map(iso=><th key={iso}>{tr(iso)}</th>)}</tr></thead>
      <tbody>{d.periods.map((_,n)=>{
        const i=d.periods.length-1-n
        const omitted=d.periods[i].slice(0,4)===omit
        return <tr key={i} data-omit={omitted||undefined} data-finding={!omitted&&!!highlight&&d.periods[i].slice(0,4)>=highlight&&d.cells.every(row=>row[i].value!=null)||undefined}><th>{tr(stamp(d.periods[i],d.frequency))}{omitted&&(zh?' × 对照剔除':' × excluded')}</th>{d.cells.map((row,j)=>{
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
