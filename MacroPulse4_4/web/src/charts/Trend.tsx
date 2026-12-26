import { plotPointers, type PlotTouch } from './plotPointer.ts'
import { Crosshair, usePlotWindow } from './PlotWindow.tsx'
import { useLanguage } from '../shared/Language.tsx'
import { useId, useLayoutEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from 'react'
import { closest, compactValue, suffix, dateLabel, metrics, monthOf, scale, segments, series, type Card, type Direction, type Point, type Span } from '../shared/model.ts'

function xLabels(points:Point[], width:number, frequency:string) {
  const start = monthOf(points[0]), end = monthOf(points.at(-1)!)
  if (start === end) return [start]
  const count = Math.max(2, Math.floor(width / (frequency === 'annual' ? 49 : 79)))
  const years = (end-start)/12
  const step = [1,2,3,5,10,15,20,25,30,40,50,75,100].find(s => years/s <= count) ?? 100
  const ticks = [start]
  for (let t = start + step*12; t <= end - (end-start)/count * .84; t += step*12) ticks.push(t)
  return [...ticks, end]
}

type TrendTools = {
  describe:(point:Point)=>string
  tip:(point:Point)=>ReactNode
  comparison?:{cursor:number, move:(index:number)=>void, choose:(index:number)=>void}
  bounds?:[Point,Point]
  direction?:Direction
  studyPoints?:Point[]
  mean?:number
  extrema:Point[]
  selected:Point[]
  onEscape:()=>boolean
}

function mainTicks(first:number, last:number, width:number, frequency:string) {
  if (first===last || width<=0) return [first]
  const spacing = frequency==='annual' ? 42 : 70
  const minimum = (last-first)*spacing/width
  const step = [1,3,6,12,24,36,60,120,180,240,360,600,1200]
    .find(step=>step>=minimum && step>=(frequency==='annual'?12:frequency==='quarterly'?3:1))
  const ticks = [first]
  if (step) {
    for (let value=first+step;value<=last-minimum;value+=step) ticks.push(value)
  }
  return [...ticks,last]
}

// Everything fixed during a cursor sweep, including the expensive long
// line and locale date formatting. Overlays remain live at the picked point.
function trendLayout(all:Point[],points:Point[],latest:NonNullable<Card['latest']>,
  w:number,h:number,small:boolean,tools:boolean,cropped:boolean,end?:Point){
  const isAnnual = latest.frequency === 'annual'
  const {min,max,ticks} = scale(all)
  const first = monthOf(points[0]), last = monthOf(points.at(-1)!)
  const historical=(end&&end.period!==latest.period)||(cropped&&monthOf(latest)>last)
  const endIndex=end?points.findIndex(p=>p.period===end.period):points.length-1
  // Allow for signs, decimals and four-digit historical inflation on phones.
  const marker=compactValue(latest.value,latest.value_display)+suffix(latest.unit)
  const tickText=(t:number)=>(tools && Math.abs(t)>0 && Math.abs(t)<.001 ? t.toExponential(1) : compactValue(t,String(t)))+suffix(latest.unit)
  const glyph = w < 360 ? 6.6 : 7.6
  const left = small ? 3 : Math.max(w < 360 ? 34 : 40, ...ticks.map(t => 20+tickText(t).length*glyph))
  const right = w - (small ? 4 : historical?(isAnnual?24:38):Math.max(w < 360 ? 45 : 56, 21+marker.length*glyph))
  const bottom = h - (small ? 2 : 27), top = small ? 3 : 13
  const x = (m:number) => first === last ? (left+right)/2 : left + (m-first)/(last-first)*(right-left)
  const endX=end?x(monthOf(end)):right
  const y = (v:number) => bottom - (v-min)/(max-min)*(bottom-top)
  const tickLabel = (month:number) => {
    const date = new Date(Date.UTC(Math.floor((month-1)/12), (month-1)%12, 1))
    return dateLabel(date.toISOString(),latest.frequency)
  }
  const dates = tools ? mainTicks(first,last,right-left,latest.frequency) : xLabels(points,right-left,latest.frequency)
  const paths=w>12&&h>10?segments(points,latest.frequency).map(group=>{
    const pos=group.map(p=>[x(monthOf(p)),y(p.value)])
    return {period:group[0].period,pos,line:'M'+pos.join(' L')}
  }):[]
  return {first,last,historical,endIndex,marker,left,right,top,bottom,x,y,endX,paths,
    ticks:ticks.map(t=>({v:t,label:tickText(t)})),dates:dates.map(m=>({m,label:tickLabel(m)}))}
}

export function Trend({card, range, small=false, tools, plotRef}: {card:Card, range:Span, small?:boolean, tools?:TrendTools, plotRef?:RefObject<HTMLDivElement|null>}) {
  const {tr,zh}=useLanguage()
  const localBox = useRef<HTMLDivElement>(null)
  const box = plotRef ?? localBox
  const id = useId()
  const [{width:w,height:h},resize] = useState({width:0,height:0})
  const touch=useRef<PlotTouch|null>(null)
  const [active, inspect] = useState<number|null>(null)
  const {latest} = card
  const all = useMemo(()=>series(card,range),[card,range])
  const zoom=usePlotWindow(all.length,all.length-1,small||tools?.bounds?undefined:()=>all.map(p=>p.period))
  // Two-point comparisons and applied dates have independent controls,
  // using absolute indices into the complete analysis window.
  const adjustable=!small&&!tools?.comparison&&!tools?.bounds
  const cropped=adjustable&&zoom.zoomed
  const points=useMemo(()=>cropped?all.slice(zoom.lo,zoom.hi+1):all,[all,cropped,zoom.lo,zoom.hi])
  const hasObservations = Boolean(latest && points.length)
  useLayoutEffect(() => {
    const node = box.current
    if (!node) return
    const observer = new ResizeObserver(([e]) => resize(e.contentRect))
    observer.observe(node)
    return () => observer.disconnect()
  },[box,hasObservations])
  const bounds=tools?.bounds, end=bounds?.[1],interactive=!!tools
  const layout=useMemo(()=>latest&&points.length?trendLayout(all,points,latest,w,h,small,interactive,cropped,end):null,
    [all,points,latest,w,h,small,interactive,cropped,end])
  if (!latest || !layout) return <div className="noData">{tr("No observations")}</div>
  const {first,last,historical,endIndex,marker,left,right,top,bottom,x,y,endX,paths,ticks,dates}=layout
  const startX=bounds?x(monthOf(bounds[0])):left
  const color = metrics[card.indicator_id][small ? 'ink' : 'accent']
  const lastX = x(monthOf(latest)), lastY = y(latest.value)
  const comparison = tools?.comparison
  const index = comparison?.cursor ?? (active===null?null:adjustable?zoom.cursor-zoom.lo:active)
  const picked = index === null ? null : points[index]
  const move = comparison?.move ?? ((i:number)=>{
    inspect(i)
    if(adjustable)zoom.move(zoom.lo+i)
  })
  const pointerIndex = (clientX:number, node:HTMLDivElement) => {
    const fraction = (clientX-node.getBoundingClientRect().left-left)/(right-left)
    return closest(points, first + fraction*(last-first))
  }
  const atX = picked ? x(monthOf(picked)) : 0
  const atY = picked?.value == null ? bottom : y(picked.value)
  const describe = tools?.describe ?? ((p:Point) => tr(dateLabel(p.period,latest.frequency)) + ' · ' +
      (p.value === null ? tr('No value') : compactValue(p.value) + suffix(latest.unit)))
  const showLatest = !small && !picked && !historical
  const radius = small ? 2.6 : 4.5
  return <><div className={small ? 'spark' : tools ? 'plot interactivePlot' : 'plot'} ref={box} aria-hidden={small || undefined}
    data-from={small?undefined:bounds?.[0].period??points[0].period}
    data-to={small?undefined:bounds?.[1].period??points.at(-1)!.period}
    data-n={small?undefined:points.filter(p=>p.value!=null&&(!bounds||p.period>=bounds[0].period&&p.period<=bounds[1].period)).length}
    role={small ? undefined : 'slider'} tabIndex={small ? undefined : 0}
    aria-label={small ? undefined : tr(card.title)+(zh?' · 用方向键查看观测值':' · use arrow keys to inspect observations')}
    aria-valuemin={small ? undefined : 0} aria-valuemax={small ? undefined : points.length-1}
    aria-valuenow={small ? undefined : index ?? endIndex}
    aria-valuetext={tr(small ? undefined : describe(picked ?? points[endIndex]))}
    onKeyDown={small ? undefined : e => {
      if (e.key==='Escape' && (tools?.onEscape() || active!==null)) {
        e.stopPropagation()
        e.preventDefault()
        inspect(null)
      }
      if (comparison && (e.key==='Enter' || e.key===' ')) {
        e.preventDefault()
        comparison.choose(comparison.cursor)
        return
      }
      const i = index ?? endIndex
      const targets:Record<string,number> = {ArrowLeft:i-1,ArrowRight:i+1,ArrowUp:i+1,ArrowDown:i-1,Home:0,End:points.length-1}
      if(!Object.hasOwn(targets,e.key)) return
      e.preventDefault()
      move(Math.max(0, Math.min(points.length-1,targets[e.key])))
    }}
    {...small?{}:plotPointers<HTMLDivElement>(touch,e=>move(pointerIndex(e.clientX,e.currentTarget)),()=>{
      if(adjustable)zoom.move(zoom.cursor)
      if(comparison)comparison.move(comparison.cursor)
      inspect(active)
    })}
    onClick={comparison ? e => {
      if(!touch.current||!e.detail)comparison.choose(pointerIndex(e.clientX,e.currentTarget))
    } : undefined}
    onBlur={()=>inspect(null)}
    onPointerLeave={e=>{if(e.pointerType !== 'touch')inspect(null)}}
    onFocus={e=>{if(!small && e.target.matches(':focus-visible'))inspect(adjustable?zoom.cursor-zoom.lo:endIndex)}}>
    {w > 12 && h > 10 && <svg width={w} height={h} aria-hidden="true">
      <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stopColor={color} stopOpacity={small ? .20 : .32}/>
        <stop offset="100%" stopColor={color} stopOpacity=".015"/>
      </linearGradient></defs>
      {!small && ticks.map(({v:t,label})=><g key={t}>
        <line x1={left} x2={right} y1={y(t)} y2={y(t)} stroke={t===0?'#8295a9':'#405367'}
          strokeOpacity={tools ? (t===0 ? .61 : .53) : (t===0 ? .85 : .73)} strokeDasharray={t===0?'':'3 5'}/>
        <text x={left-9} y={y(t)+4} textAnchor="end">{label}</text>
      </g>)}
      {!small && dates.map(({m,label},i)=>
        <text key={m} x={x(m)} y={h-5} textAnchor={!tools && !i && latest.frequency!=='annual'?'start':'middle'}>{tr(label)}</text>)}
      {tools?.bounds&&<g className="dateBand" data-direction={tools.direction}>
        <rect x={startX} y={top} width={endX-startX} height={bottom-top} fill="currentColor" opacity=".1"/>
        {tools.bounds.map(p=><line key={p.period} x1={x(monthOf(p))} x2={x(monthOf(p))} y1={top} y2={bottom}
          stroke="currentColor" strokeDasharray="4 4" opacity=".78"/>)}
      </g>}
      {paths.map(({period,pos,line})=>{
        return <g key={period}>
          <path d={line+' L'+pos.at(-1)![0]+','+bottom+' L'+pos[0][0]+','+bottom+' Z'} fill={'url(#'+id+')'}/>
          <path d={line} stroke={color} strokeWidth={small ? 1.9 : 2.8} fill="none" strokeLinejoin="round" strokeLinecap="round"/>
          {(pos.length===1 || (!small && points.length<=16)) && pos.map(([a,b],i)=>
            <circle key={i} cx={a} cy={b} r={small ? 2 : 3.5} fill={small?color:'#12283d'} stroke={color} strokeWidth="2"/>)}
        </g>
      })}
      {tools?.bounds&&<g fill="#12283d" opacity=".55">
        <rect x={left-4} y={top-4} width={startX-left+4} height={bottom-top+8}/>
        <rect x={endX} y={top-4} width={right-endX+4} height={bottom-top+8}/>
      </g>}
      {tools?.studyPoints?.map(p=>p.value!==null&&points.includes(p)&&<circle key={p.period} className="jobDot" data-period={p.period}
        cx={x(monthOf(p))} cy={y(p.value)} r="7" fill="none" stroke="#fdd285" strokeWidth="2"/>)}
      {tools?.mean !== undefined && <line className="chartMeanLine" x1={startX} x2={endX} y1={y(tools.mean)} y2={y(tools.mean)}/>}
      {tools?.extrema.map(p=>p.value!==null && points.includes(p) && p.period!==latest.period &&
        <circle className="chartExtremeDot" key={p.period} cx={x(monthOf(p))} cy={y(p.value)} r="6.5"/>)}
      {(tools?.bounds??tools?.selected)?.map(p=>p.value!==null &&
        <circle className="chartSelectedDot" data-direction={tools?.direction} key={p.period} cx={x(monthOf(p))} cy={y(p.value)} r="8"/>)}
      {showLatest && <circle cx={lastX} cy={lastY} r="10" fill={color} opacity=".2"/>}
      {!historical&&(!tools || picked?.period!==latest.period) && <circle cx={lastX} cy={lastY} r={radius} fill={color}/>}
      {showLatest && <text x={lastX+10} y={lastY+4} className="endLabel" style={{fill:color}}>{marker}</text>}
      {picked && <>
        <Crosshair x={atX} y={picked.value==null?null:atY} top={top} bottom={bottom} left={left} right={right}/>
        {picked.value !== null && <circle cx={atX} cy={atY} r="5" fill={color} stroke="white" strokeWidth="2"/>}
      </>}
    </svg>}
    {picked && (tools
      ? <div className="tip chartTip" style={{left:Math.max(Math.min(113,w/2),Math.min(w-Math.min(113,w/2),atX)),
        top:atY>h/2 ? atY-12 : atY+12, transform:atY>h/2 ? 'translate(-50%,-100%)' : undefined}}>{tools.tip(picked)}</div>
      : <div className="tip" style={{left:Math.max(74,Math.min(w-74,atX)),top:atY>56 ? atY-47 : atY+15}}>{tr(describe(picked))}</div>)}
  </div>
  {adjustable&&zoom.controls(i=>tr(dateLabel(all[i].period,latest.frequency)),
    (a,b)=>all.slice(a,b+1).some(p=>p.value!=null),true)}
  </>
}
