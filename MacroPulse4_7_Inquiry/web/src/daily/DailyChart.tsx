import { Crosshair, usePlotWindow } from '../charts/PlotWindow.tsx'
import { useLanguage } from '../shared/Language.tsx'
import type { RecordItem } from './dailyModel.ts'

function bars(e:RecordItem) {
  const v=e.values
  if(e.metric==='wages') {
    return {
      title:'已签工资协议增速', labels:[String(v.year_now)+' 年',String(v.year_next)+' 年'],
      groups:[{name:'平摊一次性支付',values:[v.headline_now,v.headline_next]},
        {name:'按支付时点',values:[v.raw_now,v.raw_next]}],
    }
  }
  if(e.metric==='breadth') {
    return {
      title:'生产资料涨价品种占比',labels:['上期','本期'],
      groups:[{name:'上涨占比',values:[v.previous,v.share]}],
    }
  }
  return null
}
export function DailyChart({item}:{item:RecordItem}) {
  const {tr}=useLanguage()
  const data=bars(item)
  if(data){
    const values=data.groups.flatMap(g=>g.values)
    if(!values.every(n=>Number.isFinite(n)&&n>=0&&n<=100)) return null
    const max=item.metric==='breadth'?100:Math.max(1,Math.ceil(Math.max(...values)))
    return <figure className="dailyChart">
      <figcaption><strong>{tr(data.title)}</strong>
        <span className="keys">{data.labels.map(label=><span key={label}>{tr(label)}</span>)}</span>
      </figcaption>
      {data.groups.map(g=><div key={g.name} className="barPair">
        <span>{tr(g.name)}</span>
        <div>{g.values.map((v,i)=><div className="dailyBar" key={i}>
          <span><i style={{width:(v/max*100)+'%'}}/></span>
          <b aria-label={tr(data.labels[i])+' '+v+'%'}>{v}%</b>
        </div>)}</div>
      </div>)}
    </figure>
  }
  if(item.metric==='sofr'){
    const points=item.trend.slice(-16)
    if(points.length<2||!points.every(v=>Number.isFinite(v)&&v>=0)) return null
    return <DailyTrend key={item.id+item.day} points={points} day={item.day} org={item.org}/>
  }
  return null
}

function DailyTrend({points,day,org}:{points:number[],day:string,org:string}){
  const {tr,zh}=useLanguage()
  const zoom=usePlotWindow(points.length)
  const {lo,hi,cursor}=zoom
  const max=Math.max(1,Math.ceil(Math.max(...points)))
  const x=(i:number)=>3+(i-lo)*334/(hi-lo)
  const y=(v:number)=>68-60*v/max
  const date=(i:number)=>i===points.length-1?day:zh?'倒数第 '+(points.length-i)+' 个有效日':'Trading day −'+(points.length-1-i)
  const reading=date(cursor)+' · '+points[cursor]+' '+tr('基点')
  return <figure className="dailyChart">
    <figcaption><strong>{tr("隔夜融资高价端利差")}</strong>{tr("最新")} {points.at(-1)} {tr("基点")}</figcaption>
    <svg viewBox="0 0 340 73" width="100%" {...zoom.slider(tr("隔夜融资高价端利差"),reading,x)}>
      <path d="M0 68H340" stroke="currentColor" opacity=".25"/>
      <Crosshair x={x(cursor)} y={y(points[cursor])} top={3} bottom={68} left={3} right={337}/>
      <polyline points={points.map((v,i)=>i<lo||i>hi?'':[x(i),y(v)].join(',')).join(' ')}
        stroke="var(--dailyA)" strokeWidth="2.5" strokeLinejoin="round" fill="none"/>
      <circle cx={x(cursor)} cy={y(points[cursor])} r={3} fill="currentColor"/>
    </svg>
    <div aria-live="polite">{tr(org)} · {reading}</div>
    {tr("近")} {points.length} {tr("个有效日 · 纵轴 0 至")} {max} {tr("基点")}
    {zoom.controls(date)}
  </figure>
}
