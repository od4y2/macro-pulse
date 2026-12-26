import { Crosshair, usePlotWindow } from '../charts/PlotWindow.tsx'
import { axisLabel, canFit, type Matched } from './paired/pairReading.ts'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, dateLabel } from '../shared/model.ts'
import { researchNumber } from './researchFormat.ts'
import { type Row, type Pair, type Study } from './researchTypes.ts'
import { format } from './StudyDisplay.tsx'

export function Scatter({study:d,examples=[],editorial=false}:{study:Study,examples?:Matched[],editorial?:boolean}){
  const {tr,zh}=useLanguage()
  const plot=usePlotWindow(d.points.length)
  if(!d.points.length)return <p>{tr("No matching pairs. Check the dates, lag, frequencies and exclusions below.")}</p>
  const xs=d.points.map(p=>p.x_value), ys=d.points.map(p=>p.y_value)
  const line=canFit(d.points)?d.line:null
  line?.forEach(([x,y])=>{xs.push(x);ys.push(y)})
  const xmin=Math.min(...xs), xmax=Math.max(...xs), ymin=Math.min(...ys), ymax=Math.max(...ys)
  const px=(x:number)=>xmax===xmin?354:90+530*(x-xmin)/(xmax-xmin)
  const py=(y:number)=>ymax===ymin?150:266-232*(y-ymin)/(ymax-ymin)
  const labelX=axisLabel(d.request,'x',tr(metrics[d.request.x_indicator].label))+' · '+tr(d.axes[0])
  const labelY=axisLabel(d.request,'y',tr(metrics[d.request.y_indicator].label))+' · '+tr(d.axes[1])
  const current=d.points[plot.cursor]
  const describe=(p:Pair)=>p.country_iso3+' · X '+p.x_period+' = '+researchNumber(p.x_value)+' '+tr(d.axes[0])+' · '+(p.y_country_iso3?p.y_country_iso3+' · ':'')+'Y '+p.y_period+' = '+researchNumber(p.y_value)+' '+tr(d.axes[1])
  const highlighted=d.request.mode==='cross_section'?examples[0]?.country_iso3:
    examples.filter((_,i)=>i===0||i===examples.length-1).map(p=>tr(dateLabel(p.y_period,d.frequency))).join('–')
  const point=editorial?examples.reduce<Matched|undefined>((best,p)=>!best||p.y_value>best.y_value?p:best,undefined):undefined
  const tag=point&&(d.request.mode==='cross_section'?point.country_iso3:tr(dateLabel(point.y_period,d.frequency)))
  return <div className="labPlot">
    {editorial?<div className="figureCaption">
      <strong>{tr(labelY)}</strong><span>{zh?'实际观测':'Observations'}</span>
      {line&&<span>{zh?'拟合线':'OLS fit'}</span>}
    </div>:<p>Y · {tr(labelY)}</p>}
    <svg {...plot.slider(tr(labelY+' against '+labelX+'. Exact values in Matched pairs.'),describe(current),
      i=>px(d.points[i].x_value),i=>py(d.points[i].y_value))} viewBox="0 0 668 310">
      {[0,.25,.5,.75,1].map(t=>{
        const x=xmin+t*(xmax-xmin), y=ymin+t*(ymax-ymin)
        return <g key={t}>
          {(t===0 || ymin!==ymax) && <><line x1={81} x2={630} y1={py(y)} y2={py(y)} stroke="#365563"/>
          <text x={74} y={py(y)+5} textAnchor="end">{researchNumber(y)}</text></>}
          {(t===0 || xmin!==xmax) && <text x={px(x)} y={294} textAnchor="middle">{researchNumber(x)}</text>}
        </g>
      })}
      {line && <line x1={px(line[0][0])} y1={py(line[0][1])} x2={px(line[1][0])} y2={py(line[1][1])} stroke="#ffb873" strokeWidth={2.3}/>}
      <Crosshair x={px(current.x_value)} y={py(current.y_value)} left={81} right={630} top={34} bottom={266}/>
      {d.points.map((p,i)=><circle key={i} cx={px(p.x_value)} cy={py(p.y_value)} r={i===plot.cursor?7:5} fill="#56e6bd" fillOpacity={.78}>
        <title>{describe(p)}</title>
      </circle>)}
      {examples.map(p=><ellipse key={p.country_iso3+p.y_period} className="pairHighlight" cx={px(p.x_value)} cy={py(p.y_value)}
        rx={10} ry={10} fill="none" stroke="white" strokeWidth={2} pointerEvents="none"/>)}
      {point&&<g className="pointNote" transform={'translate('+px(point.x_value)+','+py(point.y_value)+')'} pointerEvents="none">
        <path d={(px(point.x_value)>358?'M-13 0 l-24 -15 h-19':'M13 0 l24 -15 h19')} fill="none"/>
        <text x={px(point.x_value)>358?-62:62} y={-11} textAnchor={px(point.x_value)>358?'end':'start'}>{tag} · {researchNumber(point.y_value)}{d.axes[1].startsWith('%')?'%':''}</text>
      </g>}
    </svg>
    <p>{!editorial&&'X · '}{tr(labelX)}</p>
    <p aria-live="polite">{zh?'当前选中':'Selected'} · {describe(current)}</p>
    {!editorial&&<small>{d.points.length} {tr("matched pairs")}{tr(line?' · Orange line shows the descriptive OLS fit':'')}
      {highlighted&&<> · {zh?'白圈标出 ':examples.length===1?'White ring marks ':'White rings mark '}{highlighted}{zh&&d.frequency==='annual'&&d.request.mode==='time_series'?' 年':''}</>}
    </small>}
  </div>
}

export function CalendarPlot({label,rows,field}:{label:string,rows:Row[],field:string}){
  const {tr}=useLanguage()
  const points=rows.flatMap(r=>{
    const raw=r[field]
    if(typeof raw!=='number')return []
    const stamp=String(r.period??r.end)
    const month=Number(stamp.slice(0,4))*12+Number(stamp.slice(5,7)||1)
    const lo=typeof r.ci_low==='number'?r.ci_low:raw
    const hi=typeof r.ci_high==='number'?r.ci_high:raw
    return [{month,stamp,raw,lo,hi}]
  })
  const zoom=usePlotWindow(points.length)
  if(!points.length)return null
  const start=points[zoom.lo],end=points[zoom.hi],current=points[zoom.cursor]
  const number=field==='slope'||field==='residual'?researchNumber:format
  const floor=Math.min(0,...points.map(p=>p.lo)), ceil=Math.max(0,...points.map(p=>p.hi))
  const py=(v:number)=>floor===ceil?85:154-136*(v-floor)/(ceil-floor)
  const px=(m:number)=>start.month===end.month?375:90+550*(m-start.month)/(end.month-start.month)
  const reading=current.stamp+' · '+number(current.raw)+
    (current.lo===current.hi?'':' · 95% ['+number(current.lo)+', '+number(current.hi)+']')
  return <div className="labCalendar">
    <p>{tr(label)}</p>
    <svg viewBox="0 0 674 196" {...zoom.slider(tr(label),reading,i=>px(points[i].month))}>
      {[...new Set([floor,ceil,0])].map(v=><g key={v}>
        <text x={79} y={py(v)+4} textAnchor="end">{number(v)}</text>
        <line x1={84} x2={646} y1={py(v)} y2={py(v)} stroke={v===0?'#8498a5':'#d2dce2'}/>
      </g>)}
      <Crosshair x={px(current.month)} y={py(current.raw)} top={18} bottom={154} left={84} right={646}/>
      {points.slice(zoom.lo,zoom.hi+1).map(p=><g key={p.stamp}>
        <title>{p.stamp} · {number(p.raw)}</title>
        {p.lo!==p.hi && <line x1={px(p.month)} x2={px(p.month)} y1={py(p.lo)} y2={py(p.hi)} stroke="#7ca6cc" strokeWidth={2}/>}
        {(field==='delta'||field==='residual') && <line x1={px(p.month)} x2={px(p.month)} y1={py(0)} y2={py(p.raw)} stroke="#447486"/>}
        <circle cx={px(p.month)} cy={py(p.raw)} r={points.length>100?2:4} fill="#08755d"/>
      </g>)}
      <text x={88} y={182}>{start.stamp}</text>
      {start!==end && <text x={642} y={182} textAnchor="end">{end.stamp}</text>}
    </svg>
    <div aria-live="polite">{reading}</div>
    {zoom.controls(i=>points[i].stamp)}
  </div>
}
