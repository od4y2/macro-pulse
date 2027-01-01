import { lazy, Suspense, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, readingDirection, type Card, type Snapshot, type Economy, type Point, type Metric } from '../shared/model.ts'
import type { Matched } from '../research/paired/pairReading.ts'
import type { Matrix, Mode } from '../comparison/comparisonTypes.ts'

const Notebook=lazy(()=>import('../workspace/Notebook.tsx').then(m=>({default:m.Notebook})))
type Props={snapshot:Snapshot,rows:Matched[],context:string,title:string,sources:string[][]}

function OpenNotes(props:Props){
  const {zh}=useLanguage()
  const [open,set]=useState(false)
  return open?<Suspense fallback={<p role="status">{zh?'读取本地研究工具…':'Loading local tools…'}</p>}>
    <Notebook {...props} batch={props.snapshot.batch_id} key={props.context} expanded/>
  </Suspense>:<button className="secondary viewNotes" onClick={()=>set(true)}>{zh?'打开研究笔记':'Open research notes'} ↗</button>
}

export function chartDates(from:string,to:string,frequency:string){
  if(frequency==='annual'){
    from=from.slice(0,4)
    to=to.slice(0,4)
  }
  return from===to?from:from+'–'+to
}

export function ChartDesk({snapshot,economy,card,points,ask,other,choose}:{
  other?:Metric,choose:(m:Metric)=>void,
  snapshot:Snapshot,economy:Economy,card:Card,points:Point[],ask:(q:string)=>void
}){
  const {zh,tr}=useLanguage()
  const samples=points.filter((p):p is Point&{value:number}=>p.value!==null)
  if(!samples.length||!card.latest)return null
  const key=card.indicator_id,name=tr(metrics[key].label)
  const left=samples[0],right=samples.at(-1)!
  const hi=samples.reduce((a,b)=>b.value>a.value?b:a),lo=samples.reduce((a,b)=>b.value<a.value?b:a)
  const ys=economy.cards.filter(c=>c!==card&&c.latest?.frequency===card.latest!.frequency&&c.latest.period>=left.period)
  const second=ys.find(c=>c.indicator_id===other)??ys.find(c=>c.indicator_id===(key==='cpi_inflation'?'unemployment_rate':'cpi_inflation'))??ys[0]
  const y=new Map(second?.points.map(p=>[p.period,p]))
  const rows=samples.flatMap(p=>{
    const v=y.get(p.period)?.value
    return v==null?[]:[{country_iso3:economy.iso,x_period:p.period,y_period:p.period,x_value:p.value,y_value:v}]
  })
  const span=left.period+' – '+right.period
  const frequency=card.latest.frequency
  const dates=chartDates(left.period,right.period,frequency)+(frequency==='annual'?'':' '+tr(frequency))
  const title=tr(economy.name)+' · '+name+' ('+tr(card.latest.unit_display)+')'
  return <section className="chartDesk">
    <div className="workHead"><strong>{zh?'图表研究':'Chart research'}</strong><small>{title} · {span} · n={samples.length} / {points.length}</small></div>
    <div className="statLedger">
      {([[zh?'起点':'First',left],[zh?'低点':'Low',lo],[zh?'高点':'High',hi],[zh?'末点':'Last',right]] as const).map(([label,p])=>
        <div key={label}><small>{label} · {p.period}</small><b data-direction={readingDirection(key,p.value)}>{p.value}</b></div>)}
    </div>
    <div className="workActions">
      <button className="secondary" onClick={()=>ask(tr(economy.name)+' '+dates+' '+name)}>{zh?'带条件追问':'Ask about this chart'} ↗</button>
      {frequency!=='annual'&&<small>{zh?'非年度区间仅带入提问，请手动核对日期。':'Check dates manually for non-annual questions.'}</small>}
      {second&&<label>{zh?'同期配对':'Pair with'} <select value={second.indicator_id} onChange={e=>choose(e.target.value as Metric)}>
        {ys.map(c=><option key={c.indicator_id} value={c.indicator_id}>{tr(c.title)}</option>)}
      </select></label>}
      <small>{card.latest.source.code} · {snapshot.batch_id.slice(0,12)}</small>
    </div>
    {second?.latest&&!second.points.length&&<small>{zh?'同期原值未载入，可在「提问与分析」核对。':'Matched values not loaded. Check them in Ask & analyze.'}</small>}
    {second?.latest&&!!second.points.length&&<OpenNotes snapshot={snapshot} rows={rows}
      title={title+' / '+tr(second.title)+' ('+tr(second.latest.unit_display)+')'}
      context={JSON.stringify([economy.iso,key,second.indicator_id,left.period,right.period])}
      sources={[card,second].map(c=>[c.latest!.source.system,c.latest!.source.code])}/>}
  </section>
}

export function ComparisonNotes({snapshot,d,view,metric,original}:{snapshot:Snapshot,d:Matrix,view:Mode,metric:Metric,original?:boolean}){
  const {zh,tr}=useLanguage()
  const [a,b]=d.countries,field=view==='Indexed'?'indexed':'value'
  const rows=d.periods.flatMap((period,i)=>{
    const x=d.cells[0][i][field],y=d.cells[1][i][field]
    return x==null||y==null?[]:[{country_iso3:a+'/'+b,x_period:period,y_period:period,x_value:x,y_value:y}]
  })
  const name=tr(metrics[metric].label)
  const unit=field==='indexed'?d.base+' = 100':tr(d.unit)
  return <section className="chartDesk">
    <div className="workHead"><strong>{original?(zh?'原样本笔记 · 含剔除年':'Original sample notes · includes omitted year'):zh?'同期研究':'Matched observations'}</strong>
      <small>{a} / {b} · {name} · {unit} · {d.periods[0]} – {d.periods.at(-1)} · n={rows.length}</small></div>
    {view==='Common period'&&<p>{zh?'笔记按原频率配对整个区间的数据。':'Notes match the full window at the original frequency.'}</p>}
    <OpenNotes snapshot={snapshot} rows={rows} title={name+' · X '+a+' / Y '+b+' · '+unit}
      context={JSON.stringify([a,b,metric,field,field==='indexed'?d.base:null,d.periods[0],d.periods.at(-1)])}
      sources={d.cells.map(r=>[...new Set(r.map(c=>c.source).filter((s):s is string=>!!s))])}/>
  </section>
}
