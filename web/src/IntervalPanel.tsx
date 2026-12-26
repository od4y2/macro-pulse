import {useState} from 'react'
import {ArrowRight,FlaskConical,RotateCcw} from 'lucide-react'
import {useLanguage} from './Language.tsx'
import {dateLabel,metrics,type Card,type Economy,type Metric} from './model.ts'
import {orderedCards} from './metricIndex.ts'
import {profileValue} from './profileModel.ts'
import type {Dates,Interval} from './exploreInterval.ts'
import {comparisonHref,validYear} from './studyPlan.ts'

export function displayAmount(n:number,unit:string,zh:boolean,change=false){
  const v=profileValue(change?Math.abs(n):n,unit,zh)
  const sign=change?(n>0?'+':n<0?'−':''):''
  const suffix=v.suffix==='%'&&change?(zh?'个百分点':'pp'):v.suffix
  return {number:sign+v.number,unit:suffix==='%'?suffix:' '+suffix}
}

const companion:Partial<Record<Metric,Metric>>={
  unemployment_rate:'cpi_inflation',cpi_inflation:'unemployment_rate',gdp_real_growth:'unemployment_rate',
  youth_unemployment_rate:'unemployment_rate',neet_rate:'youth_unemployment_rate',
  internet_users_pct:'account_ownership_pct',account_ownership_pct:'internet_users_pct',
  digital_payments_made_pct:'account_ownership_pct',mobile_subscriptions_per100:'internet_users_pct',
  policy_rate:'cpi_inflation',policy_rate_international:'cpi_inflation',
}

function PairLink({economy,card,dates}:{economy:Economy,card:Card,dates:Dates}){
  const {tr,zh}=useLanguage()
  const [start,end]=dates.map(d=>d.slice(0,4))
  const choices=orderedCards(economy.cards).filter(c=>c.indicator_id!==card.indicator_id&&
    c.latest?.frequency==='annual'&&c.latest.period.slice(0,4)>=start)
  const [selected,select]=useState<string>()
  const preferred=companion[card.indicator_id]
  const y=choices.find(c=>c.indicator_id===selected)??choices.find(c=>c.indicator_id===preferred)??choices[0]
  if(!y||!validYear(start)||!validYear(end))return null
  if(start===end)return <small>{zh?'至少选择两个年份，才能带入年度配对。':'Select at least two years to study an annual pair.'}</small>
  const mixed=card.latest?.frequency!=='annual'
  const known=!mixed&&card.points.length>0&&y.points.length>0
  const years=Array.from({length:Number(end)-Number(start)+1},(_,i)=>String(Number(start)+i))
  const valid=(c:Card)=>new Set(c.points.filter(p=>p.value!==null).map(p=>p.period.slice(0,4)))
  const xYears=valid(card),yYears=valid(y)
  const missing=known?years.filter(year=>!xYears.has(year)||!yYears.has(year)):[]
  const matched=years.length-missing.length
  const href=comparisonHref(economy.iso,{x:card.indicator_id,y:y.indicator_id,start,end,annual:mixed?'1':''})
  return <div className="pairExplore">
    <label htmlFor="pair-with">{zh?'搭配另一项指标':'Pair with another indicator'}</label>
    <div>
      <select id="pair-with" value={y.indicator_id} onChange={e=>select(e.target.value)}>
        {choices.map(c=><option key={c.indicator_id} value={c.indicator_id}>{tr(metrics[c.indicator_id].label)}</option>)}
      </select>
      <a href={href}><FlaskConical size={15}/>{zh?'带入研究室':'Open in lab'}<ArrowRight size={14}/></a>
    </div>
    <small className="pairCount" role="status">{known?
      (zh?'两个指标共同有值 '+matched+' 年':'Both recorded in '+matched+' years')+
      (missing.length?(zh?' · 缺少 ':' · Missing ')+missing.slice(0,4).join(' / ')+(missing.length>4?'…':''):'')+
      (matched<3?(zh?'。少于 3 组，无法可靠判断相关性，请扩大区间。':'. Fewer than three pairs. Widen the period to assess correlation.'):''):
      (zh?'可配对年份待研究室核对。':'Check matched years in the lab.')}
      {mixed&&(zh?'按 '+start+'–'+end+' 整年取均值，进入研究室后确认。':'Review annual means for full years '+start+'–'+end+' in the lab.')}
    </small>
  </div>
}

export type Selection={interval:Interval,setDates:(dates:Dates|null)=>void}

export function IntervalPanel({card,economy,interval:s,setDates}:Selection&{card:Card,economy:Economy}){
  const {tr,zh}=useLanguage()
  const l=card.latest
  if(!l)return null
  const title=zh?'区间分析':'Period analysis'
  if(s.reason)return <section className="periodCard"><h2>{title}</h2>
    <p>{s.reason==='sample'?(zh?'此范围内不足两期有效数据，试试更长的时间范围。':'Fewer than two observations. Try a longer range.'):
      (zh?'观测口径不一致，无法比较。':'These observations do not share a comparable basis.')}</p></section>
  const {start,end,options,stats:{min,max,count,mean}}=s
  const format=(v:number)=>{
    const a=displayAmount(v,l.unit,zh)
    return a.number+a.unit
  }
  const date=(period:string)=>tr(dateLabel(period,l.frequency))
  const change=displayAmount(s.delta,l.unit,zh,true)
  const offset=max.point.value-min.point.value
  const place=(value:number)=>offset?100*(value-min.point.value)/offset:50
  const endpoint=(first:boolean)=>{
    const p=first?start:end
    const name=first?(zh?'起点':'Start'):(zh?'终点':'End')
    return <label>
      <span>{name}</span>
      <select value={p.period} aria-label={name} onChange={e=>setDates(first?[e.target.value,end.period]:[start.period,e.target.value])}>
        {options.map(o=><option key={o.period} value={o.period}
          disabled={first?o.period>=end.period:o.period<=start.period}>{date(o.period)}</option>)}
      </select>
      <b>{format(p.value)}</b>
    </label>
  }
  function extreme(e:typeof min,low:boolean){
    return <span>{low?(zh?'最低':'Low'):(zh?'最高':'High')} · {date(e.point.period)}
      {e.count>1&&(zh?' 等 '+e.count+' 期':' +'+(e.count-1))}
      <b>{format(e.point.value)}</b>
    </span>
  }
  return <section className="periodCard" aria-labelledby="interval-heading">
    <div className="between">
      <h2 id="interval-heading" tabIndex={-1}>{title}</h2>
      {s.custom?<button type="button" onClick={()=>setDates(null)}><RotateCcw size={13}/>{zh?'重置区间':'Reset dates'}</button>:
        <small>{zh?count+' 期数据':count+' observations'}</small>}
    </div>
    <div className="dateBounds">{endpoint(true)}<ArrowRight size={16}/>{endpoint(false)}</div>
    <div className="intervalDiff" aria-live="polite">
      <span>{zh?'区间变化':'Net change'}</span><strong>{change.number}<small>{change.unit}</small></strong>
      {l.unit.startsWith('percent')&&Math.abs(+end.value.toFixed(2)- +start.value.toFixed(2)- +s.delta.toFixed(2))>.005&&
        <small>{zh?'按未四舍五入的原始值计算':'Calculated before rounding'}</small>}
    </div>
    <div className="rangeContext">
      <div className="between"><strong>{zh?'终值在区间中的位置':'End value in range'}</strong>
        <b>{zh?(s.tied?'并列':'')+'第 '+s.position+' 高 / '+count+' 期':(s.tied?'Joint ':'')+'#'+s.position+' of '+count}</b>
      </div>
      {offset>0&&<div className="historyScale" aria-hidden="true"><i style={{left:place(end.value)+'%'}}/></div>}
      <div className="historyExtremes">{extreme(min,true)}<span>{zh?'均值':'Mean'}<b>{format(mean)}</b></span>{extreme(max,false)}</div>
      {s.stats.gaps>0&&<small>{zh?'区间内 '+count+' 期有值，另有 '+s.stats.gaps+' 期无值，未补算。':
        count+' observations, '+s.stats.gaps+' missing periods. No interpolation.'}</small>}
    </div>
    <PairLink card={card} economy={economy} dates={[start.period,end.period]}/>
  </section>
}
