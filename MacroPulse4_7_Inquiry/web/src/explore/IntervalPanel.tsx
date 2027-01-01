import { ArrowRight, ChartSpline, RotateCcw } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { changeDirection, dateLabel, metrics, readingDirection, type Card, type Economy, type Metric } from '../shared/model.ts'
import { orderedCards } from './metricIndex.ts'
import { originalValue, profileValue } from '../comparison/profileModel.ts'
import type { Dates, Interval } from './exploreInterval.ts'
import { comparisonHref } from '../research/studyLinks.ts'
import { validYear } from '../research/guideRoute.ts'

export function displayAmount(n:number,unit:string,zh:boolean,change=false){
  const v=profileValue(change?Math.abs(n):n,unit,zh)
  const sign=change?(n>0?'+':n<0?'−':''):''
  const suffix=v.suffix==='%'&&change?(zh?'个百分点':'pp'):v.suffix
  return {number:sign+v.number,unit:suffix==='%'?suffix:' '+suffix}
}

function calculation(start:number,end:number,delta:number,unit:string,zh:boolean){
  const displayed=(n:number)=>Number(profileValue(n,unit,zh).number.replaceAll(',',''))
  const pct=unit.startsWith('percent')
  if(!pct&&unit!=='per_100_people')return
  const shown=displayed(end)-displayed(start)
  if(Math.abs(shown-displayed(delta))<1e-10&&!(delta&&shown===0))return
  const format=(n:number)=>((Math.abs(n)<1e6&&Number(n.toFixed(3))===n)?n.toFixed(3):originalValue(n)).replace('-','−')
  const endpoint=(n:number)=>format(n)+(pct?'%':'')
  const base=endpoint(start)
  return endpoint(end)+' − '+(start<0?'('+base+')':base)+' = '+format(delta)+' '+(pct?(zh?'个百分点':'pp'):profileValue(delta,unit,zh).suffix)
}

export const companion:Partial<Record<Metric,Metric>>={
  unemployment_rate:'cpi_inflation',cpi_inflation:'unemployment_rate',gdp_real_growth:'unemployment_rate',
  youth_unemployment_rate:'unemployment_rate',neet_rate:'youth_unemployment_rate',
  internet_users_pct:'account_ownership_pct',account_ownership_pct:'internet_users_pct',
  digital_payments_made_pct:'account_ownership_pct',mobile_subscriptions_per100:'internet_users_pct',
  policy_rate:'cpi_inflation',policy_rate_international:'cpi_inflation',
}

type PairChoice={other?:Metric,choose:(m:Metric)=>void}
function PairLink({economy,card,dates,other,choose}:PairChoice&{economy:Economy,card:Card,dates:Dates}){
  const {tr,zh}=useLanguage()
  const [start,end]=dates.map(d=>d.slice(0,4))
  const choices=orderedCards(economy.cards).filter(c=>c.indicator_id!==card.indicator_id&&
    c.latest?.frequency==='annual'&&c.latest.period.slice(0,4)>=start)
  const preferred=companion[card.indicator_id]
  const y=choices.find(c=>c.indicator_id===other)??choices.find(c=>c.indicator_id===preferred)??choices[0]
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
      <select id="pair-with" value={y.indicator_id} onChange={e=>choose(e.target.value as Metric)}>
        {choices.map(c=><option key={c.indicator_id} value={c.indicator_id}>{tr(metrics[c.indicator_id].label)}</option>)}
      </select>
      <a href={href}><ChartSpline size={15}/>{zh?'分析这段数据':'Analyze period'}<ArrowRight size={14}/></a>
    </div>
    <small className="pairCount" role="status">{known?
      (zh?'两个指标共同有值 '+matched+' 年':'Both recorded in '+matched+' years')+
      (missing.length?(zh?' · 缺少 ':' · Missing ')+missing.slice(0,4).join(' / ')+(missing.length>4?'…':''):'')+
      (matched<3?(zh?'。少于 3 组，无法可靠判断相关性，请扩大区间。':'. Fewer than three pairs. Widen the period to assess correlation.'):''):
      (zh?'打开分析后核对共同年份。':'Open the analysis to check shared years.')}
      {mixed&&(zh?'按 '+start+'–'+end+' 整年取均值，请在分析前确认。':'Confirm the annual means for full years '+start+'–'+end+' before analysis.')}
    </small>
  </div>
}

export type Selection={interval:Interval,setDates:(dates:Dates|null)=>void}

export function IntervalPanel({card,economy,interval:s,setDates,other,choose}:PairChoice&Selection&{card:Card,economy:Economy}){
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
    return <b data-direction={readingDirection(card.indicator_id,v)}>{a.number+a.unit}</b>
  }
  const date=(period:string)=>tr(dateLabel(period,l.frequency))
  const change=displayAmount(s.delta,l.unit,zh,true)
  const formula=calculation(start.value,end.value,s.delta,l.unit,zh)
  const {up,down,flat,run}=s.moves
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
      {format(p.value)}
    </label>
  }
  function extreme(e:typeof min,low:boolean){
    return <span>{low?(zh?'最低':'Low'):(zh?'最高':'High')} · {date(e.point.period)}
      {e.count>1&&(zh?' 等 '+e.count+' 期':' +'+(e.count-1))}
      {format(e.point.value)}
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
      <span>{date(start.period)} – {date(end.period)} {zh?'变化':'change'}</span><strong data-direction={changeDirection(s.delta)}>{change.number}<small>{change.unit}</small></strong>
      {formula&&<small className="rawDelta">{formula}</small>}
    </div>
    <div className="rangeContext">
      <div className="moveSummary">
        <span>{zh?up+down+flat+' 次变化':up+down+flat+' moves'}</span>
        <b data-direction="up">{zh?'升 ':'Up '}{up}</b>
        <b data-direction="down">{zh?'降 ':'Down '}{down}</b>
        <b data-direction="unchanged">{zh?'持平 ':'Flat '}{flat}</b>
        {Math.abs(run)>1&&<span>{zh?'连续'+(run>0?'上升':'下降')+Math.abs(run)+'期':Math.abs(run)+' consecutive '+(run>0?'rises':'falls')}</span>}
      </div>
      <div className="between"><strong>{zh?'终值在区间中的位置':'End value in range'}</strong>
        <b>{zh?(s.tied?'并列':'')+'第 '+s.position+' 高 / '+count+' 期':(s.tied?'Joint ':'')+'#'+s.position+' of '+count}</b>
      </div>
      {offset>0&&<div className="historyScale" aria-hidden="true"><i style={{left:place(end.value)+'%'}}/></div>}
      <div className="historyExtremes">{extreme(min,true)}<span>{zh?'均值':'Mean'}{format(mean)}</span>{extreme(max,false)}</div>
      {s.stats.gaps>0&&<small>{zh?'区间内 '+count+' 期有值，另有 '+s.stats.gaps+' 期无值，未补算。':
        count+' observations, '+s.stats.gaps+' missing periods. No interpolation.'}</small>}
    </div>
    <PairLink other={other} choose={choose} card={card} economy={economy} dates={[start.period,end.period]}/>
  </section>
}
