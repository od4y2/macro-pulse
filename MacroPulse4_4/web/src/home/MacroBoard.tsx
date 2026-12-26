import { localFrozen, snapshotLabel } from '../shared/runtime.ts'
import { useSupplement } from '../app/useSupplement.ts'
import { boardComparison, boardRows, measures, sorts } from './boardModel.ts'
import { ReferenceSeries } from '../explore/ReferenceSeries.tsx'
import { displayAmount } from '../explore/IntervalPanel.tsx'
import { memo, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { Change } from '../explore/Overview.tsx'
import { Flag } from '../shared/Flag.tsx'
import { changeDirection, monthOf, queryId, segments, dateLabel, metrics, readingDirection, series, suffix, windows, type Card, type Economy, type Snapshot } from '../shared/model.ts'

type Props={snapshot:Snapshot,country:string}
const quote=(v:NonNullable<Card['latest']>)=>(v.value_display??String(v.value))+suffix(v.unit)

function Spark({card,range='10Y',delta}:{card:Card,range?:typeof windows[number],delta?:number|null}){
  const points=series(card,range)
  const ys=points.flatMap(p=>p.value===null?[]:[p.value])
  if(ys.length<2)return null
  const min=Math.min(...ys),max=Math.max(...ys),span=max-min
  const start=monthOf(points[0]),spanX=monthOf(points.at(-1)!)-start||1
  const x=(p:typeof points[number])=>2+(monthOf(p)-start)*76/spanX
  const y=(v:number)=>max===min?12:22-20*(v-min)/span
  const last=points.findLast(p=>p.value!==null)!
  return <svg className="marketSpark" data-direction={changeDirection(delta)??card.change?.direction} aria-hidden="true" viewBox="0 0 80 24">
    {segments(points,card.latest!.frequency).map(group=>group.length===1?
      <circle fill="currentColor" key={group[0].period} cx={x(group[0])} cy={y(group[0].value)} r="1.5"/>:
      <path key={group[0].period} fill="none" stroke="currentColor" strokeWidth="1.45" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke"
        d={'M'+group.map(p=>x(p)+','+y(p.value)).join(' L')}/>)}
    <circle cx={x(last)} cy={y(last.value!)} r="2" fill="currentColor"/>
  </svg>
}

// The separate employment request does not change the catalogue readings.
// Redraw the tape and country list on new inputs, language or local selection.
export const Markets=memo(function Markets({snapshot,country}:{snapshot:Snapshot,country:Economy}){
  const {zh,tr}=useLanguage()
  return <section className="markets" aria-label={zh?'宏观总览':'Macro overview'}>
    <div className="marketTitle">
      <h2><Flag iso={country.iso}/>{tr(country.name)} <small>{country.iso}</small></h2>
      <small>{zh?'各指标最近观测':'Latest readings'}</small>
      {!localFrozen(snapshot)&&<small>{tr(snapshotLabel(snapshot))} · {snapshot.retrieved.slice(0,10)}</small>}
    </div>
    <div className="tape">
      <a className="marketLink" href="#macro-board" onClick={e=>{e.preventDefault();const el=document.getElementById('macro-board');el?.focus({preventScroll:true});el?.scrollIntoView({block:'center'})}}>
        <span>{country.iso} ↓</span><span>{zh?'最近观测':'Latest'}</span>
      </a>
      {measures.map((metric,i)=>{
        const c=country.cards.find(c=>c.indicator_id===metric),v=c?.latest
        if(!v||!c)return null
        const name=tr(metrics[metric].label),date=tr(dateLabel(v.period,v.frequency))
        const cpi=metric==='cpi_inflation'
        const change=cpi&&c.change&&v.frequency==='annual'&&
          Number(v.period.slice(0,4))===Number(c.change.prior_period.slice(0,4))+1?c.change:null
        const relative=change?(zh?'涨幅较上年':'vs '+change.prior_period.slice(0,4)):''
        const reading=quote(v)
        const value=cpi&&v.value>0&&!reading.startsWith('+')?'+'+reading:reading
        return <a className="quote" id={"ticker-"+metric} key={metric} href={'?page=overview&country='+country.iso+'&metric='+metric+'&range=10Y'}
          title={country.iso+' · '+name+' · '+date+' · '+v.source.code}
          aria-label={[tr(country.name),name,value,date,relative,c.change&&tr(c.change.change_display),v.source.code].filter(Boolean).join(' · ')}>
          <span>{(zh?['GDP 增速','CPI 涨幅','失业率','政策利率']:['GDP','CPI','Jobless','Policy rate'])[i]} <time>{date}</time></span>
          <b data-direction={readingDirection(metric,v.value)}>{value}</b>
          {change?<span className="change inflationMove" data-direction={change.direction}>
            <span>{relative}</span><span>{tr(change.change_display.replace(/^-/,'−'))}</span>
          </span>:<Change card={c}/>}
          <Spark card={c}/>
        </a>
      })}
    </div>
  </section>
})

export const MacroBoard=memo(function MacroBoard({snapshot,country}:Props){
  const {zh,tr}=useLanguage()
  const {economies}=snapshot
  const [metric,pick]=useState<typeof measures[number]>(()=>measures.find(m=>m===history.state?.board?.metric)??'cpi_inflation')
  const [range,set]=useState(()=>windows.find(s=>s===history.state?.board?.range)??'10Y')
  const [first,choose]=useState(()=>economies.find(e=>e.iso===history.state?.board?.first)?.iso??country)
  const [sort,sortBy]=useState(()=>sorts.find(s=>s===history.state?.board?.sort)??'default')
  const [date,asOf]=useState<string>(()=>history.state?.board?.date??'')
  function remember(changes:Record<string,string>){
    history.replaceState({...history.state,board:{metric,range,first,sort,date,...changes}},'')
  }
  const need=metric==='policy_rate_international'&&economies.some(e=>e.cards.some(c=>c.indicator_id===metric&&c.latest&&!c.points.length))
  const extra=useSupplement(snapshot,need?metric:null)
  const data=extra.data??snapshot
  const {rows,dates,mixed}=boardRows(data.economies,metric,range,date,sort,tr,zh)
  const count=rows.filter(row=>row.value!=null).length
  const frequency=metric==='policy_rate_international'?'monthly':'annual'
  const period=(s:string)=>tr(dateLabel(s,frequency))
  const base=rows.find(row=>row.economy.iso===first)
  const labels=zh?['默认顺序','经济体名称','数值从高到低','数值从低到高','升幅优先','降幅优先']:
    ['Default order','Name','Highest value','Lowest value','Largest rise','Largest fall']
  const status=extra.loading?(zh?'读取中…':'Loading…'):need&&data===snapshot?(zh?'历史数据不可用':'History unavailable'):
    date?(zh?'同期 · 缺 '+(rows.length-count)+' 个':'Same date · '+(rows.length-count)+' missing'):
    mixed?(zh?'各国最新 · 日期不同':'Latest · dates vary'):(zh?'各国最新':'Latest')
  return <section className="macroBoard" aria-labelledby="macro-board">
    <h2 tabIndex={-1} id="macro-board">{zh?'经济体速览':'Economies'}<small role="status">{status}</small></h2>
    <div className="boardToolbar">
      <select aria-label={zh?'指标':'Measure'} value={metric} onChange={e=>{pick(measures.find(s=>s===e.target.value)!);asOf('');remember({metric:e.target.value,date:''})}}>
        {measures.map(k=><option key={k} value={k}>{tr(metrics[k].label)}</option>)}
      </select>
      <select aria-label={zh?'趋势时段':'Trend window'} value={range} onChange={e=>{set(windows.find(s=>s===e.target.value)!);asOf('');remember({range:e.target.value,date:''})}}>
        {windows.map(s=><option key={s} value={s}>{tr(s)}</option>)}
      </select>
    </div>
    <div className="boardOptions">
      <select aria-label={zh?'比较日期':'Observation date'} value={date} onChange={e=>{asOf(e.target.value);remember({date:e.target.value})}}>
        <option value="">{zh?'各国最新':'Latest by economy'}</option>
        <optgroup label={zh?'同一期':'Same date'}>{(date&&!dates.includes(date)?[date,...dates]:dates).map(d=>
          <option key={d} value={d}>{zh?'同期 · ':'As of '}{period(d)}</option>)}</optgroup>
      </select>
      <select aria-label={zh?'排序':'Sort'} value={sort} onChange={e=>{sortBy(sorts.find(s=>s===e.target.value)!);remember({sort:e.target.value})}}>
        {sorts.map((s,i)=><option key={s} value={s}>{labels[i]}</option>)}
      </select>
    </div>
    <div className="boardBase">
      <label>{zh?'比较基准':'Compare with'} <select value={first} onChange={e=>{choose(e.target.value);remember({first:e.target.value})}}>
        {economies.map(e=><option key={e.iso} value={e.iso}>{tr(e.name)}</option>)}
      </select></label><small>{zh?'较上期 · 各自刻度':'vs prior · own scales'}</small>
    </div>
    <div className="boardRows">
      {rows.map(({economy:e,card:c,delta,outside})=>{
        const v=c?.latest
        const params=new URLSearchParams({page:'overview',country:e.iso,metric,range})
        if(date&&c){
          const from=series(c,range).find(p=>p.value!=null)?.period
          const original=data.economies.find(item=>item.iso===e.iso)?.cards.find(item=>item.indicator_id===metric)
          if(from&&from<date&&original){
            if(!series(original,range).some(p=>p.period===from))params.set('range','All')
            params.set('opt_interval',from+','+date)
          }
        }
        const amount=delta==null?null:displayAmount(delta,'percent',zh,true)
        const label=<span><Flag iso={e.iso}/>{tr(e.name)}</span>
        return <div key={e.iso} className="marketRow">
          {v&&c?<a id={'asset-'+e.iso} href={'?'+params}>
            {label}<time dateTime={v.period}>{period(v.period)}</time>
            <b data-direction={readingDirection(metric,v.value)}>{date?displayAmount(v.value,v.unit,zh).number+'%':quote(v)}</b>
            <Spark card={c} range={range} delta={delta}/>
            {amount&&(!c.change||date)?<span className="change" data-direction={changeDirection(delta)}>{amount.number+amount.unit}</span>:<Change card={c}/>}
          </a>:<span className="boardAbsent">{label} · {zh?'缺测':'Missing'}</span>}
          {first!==e.iso&&v&&(!date||base?.value!=null)?<a id={'cross-'+e.iso} className="matchMarket" aria-label={(zh?'比较 ':'Compare ')+first+' / '+e.iso}
            href={boardComparison(first,e.iso,metric,outside||base?.outside?'All':range,date)}>{zh?'对比':'Pair'}</a>:<small>{e.iso===first?(zh?'基准':'Base'):'—'}</small>}
        </div>
      })}
    </div>
    {date&&((metric==='cpi_inflation'&&date==='2025-01-01')||(metric==='policy_rate_international'&&date>='1999-01-01'))&&
      rows.some(r=>r.economy.iso===(metric==='cpi_inflation'?'USA':'DEU')&&r.value==null)&&
      <ReferenceSeries batch={queryId(snapshot)} country={metric==='cpi_inflation'?'USA':'DEU'} metric={metric} date={date}/>}
    <p>{zh?'点数值查趋势和原表。缺测不补值，排序时列在末尾。':'Open a value for its chart and data. Missing values sort last.'}</p>
    <small>{Array.from(new Set(rows.map(r=>r.card?.latest?.source.code).filter(Boolean))).join(' / ')} · {snapshot.batch_id.slice(0,12)}</small>
  </section>
})
