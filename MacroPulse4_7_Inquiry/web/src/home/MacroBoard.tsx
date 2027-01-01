import { localFrozen, snapshotLabel } from '../shared/runtime.ts'
import { annualRates, isRate } from '../shared/evidence.ts'
import { inspectObservation } from '../charts/chartTools.ts'
import { useSupplement } from '../app/useSupplement.ts'
import { boardComparison, boardRows, boardScale, measures, sorts } from './boardModel.ts'
import { deltaValue } from '../comparison/comparisonModel.ts'
import { ReferenceSeries } from '../explore/ReferenceSeries.tsx'
import { displayAmount } from '../explore/IntervalPanel.tsx'
import { memo, useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { BackToChart } from './BackToChart.tsx'
import { Change } from '../explore/Overview.tsx'
import { Flag } from '../shared/Flag.tsx'
import { changeDirection, monthOf, queryId, segments, dateLabel, metrics, readingDirection, series, suffix, windows, type Card, type Economy, type Snapshot } from '../shared/model.ts'
import './board.css'

type Props={snapshot:Snapshot,country:string,related?:React.ReactNode,jobs?:boolean}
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
      <small>{zh?'本批最新 · 较上年或上月 · 各自刻度':'Batch latest vs prior year or month · own scales'}</small>
      {<small>{localFrozen(snapshot)?(zh?'读取':'Read'):tr(snapshotLabel(snapshot))} · {snapshot.retrieved.slice(0,10)}</small>}
    </div>
    <div className="tape">
      <a className="marketLink" href="#macro-board" onClick={e=>{e.preventDefault();const el=document.getElementById('macro-board');el?.focus({preventScroll:true});el?.scrollIntoView({block:'start'})}}>
        <span>{tr(country.name)}<br/>{zh?'对比 ↓':'Compare'}</span>
        <span>{zh?<>本批最新<br/>较上期<br/>各自刻度</>:<>Latest<br/>vs prior<br/>own scales</>}</span>
      </a>
      {measures.map((metric,i)=>{
        const c=country.cards.find(c=>c.indicator_id===metric),v=c?.latest
        const name=tr(metrics[metric].label)
        const label=(zh?['实际 GDP 增速','CPI 涨幅','总体失业率','政策利率']:['Real GDP growth','CPI inflation','Unemployment','Policy rate'])[i]
        const [code,unit]=isRate(metric)?annualRates[metric]:['WS_CBPOL','percent_per_annum']
        const points=c?.points.filter(p=>p.period===v?.period)
        const point=points?.length===1?points[0]:null
        const source=i===3?'bis':'world_bank'
        if(!c||!v||!point||point.value!==v.value||point.code!==code||point.provider!==source||
          v.source.code!==code||v.source.system!==source||v.unit!==unit||!point.vintage||point.vintage!==v.vintage||
          v.frequency!==(i===3?'monthly':'annual'))return <span key={i} className="quote">{label} · {zh?'缺测或不可核':'Unavailable'}</span>
        const date=tr(dateLabel(v.period,v.frequency)),prior=inspectObservation(c,point).prior
        const delta=prior?deltaValue(v.value,prior.value):null
        const amount=delta===null?'—':delta===0?(zh?'持平':'Flat'):(delta>0?'+':'−')+
          (Math.abs(delta)<.001?'<0.001':String(+Math.abs(delta).toFixed(3)))+(zh?' 个百分点':' pp')
        const value=v.value.toFixed(i===2?3:2)+'%'
        return <a className="quote" id={"ticker-"+metric} key={metric} href={'?page=overview&country='+country.iso+'&metric='+metric+'&range=10Y'}
          title={[name,v.value+'%',date,code,v.vintage].join(' · ')}
          aria-label={[tr(country.name),name,value,date,prior?(zh?'较 ':'vs ')+tr(dateLabel(prior.period,v.frequency)):null,amount,code,(zh?'来源版本 ':'Vintage ')+v.vintage].filter(Boolean).join(' · ')}>
          <span>{label} <time dateTime={v.period}>{date}</time></span>
          <b data-direction={readingDirection(metric,v.value)}>{value}</b>
          <span className="change" data-direction={changeDirection(delta)}>{amount}</span>
          <Spark card={c}/>
        </a>
      })}
    </div>
  </section>
})

export const MacroBoard=memo(function MacroBoard({snapshot,country,related,jobs}:Props){
  const {zh,tr}=useLanguage()
  const {economies}=snapshot
  const [metric,pick]=useState<typeof measures[number]>(()=>measures.find(m=>m===history.state?.board?.metric)??(jobs?'unemployment_rate':'cpi_inflation'))
  const [range,set]=useState(()=>windows.find(s=>s===history.state?.board?.range)??'10Y')
  const [first,choose]=useState(()=>economies.find(e=>e.iso===history.state?.board?.first)?.iso??country)
  const [sort,sortBy]=useState(()=>sorts.find(s=>s===history.state?.board?.sort)??'default')
  const [date,asOf]=useState<string>(()=>history.state?.board?.date??'')
  function remember(changes:Record<string,string>){
    history.replaceState({...history.state,board:{metric,range,first,sort,date,...changes}},'')
  }
  const need=metric==='policy_rate_international'&&economies.some(e=>e.cards.some(c=>c.indicator_id===metric&&c.latest&&!c.points.length))
  const [attempt,retry]=useState(0)
  const extra=useSupplement(snapshot,need?metric:null,attempt)
  const data=extra.data??snapshot
  const {rows,dates,mixed}=boardRows(data.economies,metric,range,date,sort,tr,zh)
  const {at,base,n,rank}=boardScale(rows,first)
  const frequency=metric==='policy_rate_international'?'monthly':'annual'
  const period=(s:string)=>tr(dateLabel(s,frequency))
  const outsideBase=rows.find(row=>row.economy.iso===first)?.outside
  function pickDate(date:string,order=sort){
    asOf(date)
    sortBy(order)
    remember({date,sort:order})
  }
  const labels=zh?['默认顺序','经济体名称','数值从高到低','数值从低到高','升幅优先','降幅优先']:
    ['Default order','Name','Highest value','Lowest value','Largest rise','Largest fall']
  const status=extra.loading?(zh?'读取中…':'Loading…'):need&&data===snapshot?(zh?'历史数据不可用':'History unavailable'):
    date?(zh?'同期 · 可比 ':'Same date · ')+n+'/'+rows.length:
    mixed?(zh?'各国最新 · 日期不同':'Latest · dates vary'):(zh?'各国最新':'Latest')
  return <section className="macroBoard" aria-labelledby="macro-board">
    {related}
    <h2 tabIndex={-1} id="macro-board">{zh?'经济体速览':'Economies'}<small role="status">{status}</small></h2>
    <div className="boardToolbar">
      <select aria-label={zh?'指标':'Measure'} value={metric} onChange={e=>{pick(measures.find(s=>s===e.target.value)!);asOf('');remember({metric:e.target.value,date:''})}}>
        {measures.map(k=><option key={k} value={k}>{tr(metrics[k].label)}</option>)}
      </select>
      <select aria-label={zh?'趋势时段':'Trend window'} value={range} onChange={e=>{set(windows.find(s=>s===e.target.value)!);remember({range:e.target.value})}}>
        {windows.map(s=><option key={s} value={s}>{tr(s)}</option>)}
      </select>
    </div>
    <div className="boardOptions">
      <select aria-label={zh?'比较日期':'Observation date'} value={date} onChange={e=>pickDate(e.target.value)}>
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
    <div className="boardGuide">
      {need&&!extra.loading&&!extra.data&&<button onClick={()=>retry(n=>n+1)}>{tr('Retry')}</button>}
      <button disabled={!date&&!dates.length} onClick={()=>date?pickDate(''):pickDate(dates[0],sort==='default'?'high':sort)}>
        {date?(zh?'看各国最新':'Latest by economy'):(zh?'看同期排名':'Rank on one date')}{!date&&dates.length?' · '+period(dates[0]):''}
      </button>
      {date?<small>{period(date)} · {n<2?(zh?'不足两地，不排名':'Too few economies to rank'):(zh?'按数值从高到低编号，条形共用零线（%）':'#1 is highest · bars share zero (%)')}
        {base!=null?' · '+(zh?'虚线为':'dashed line = ')+first:' · '+first+(zh?' 缺测，无法对比':' unavailable')}
      </small>:<small>{zh?'各自最新值不能代替同期排名。':'Latest values may cover different periods.'}</small>}
    </div>
    <div className="boardRows">
      {rows.map(({economy:e,card:c,delta,outside,incompatible})=>{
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
        const gap=v&&date&&first!==e.iso&&base!=null?displayAmount(deltaValue(v.value,base),'percent',zh,true):null
        const r=date&&rank(e.iso)
        const label=<span><Flag iso={e.iso}/>{tr(e.name)}</span>
        return <div key={e.iso} className="marketRow">
          {v&&c?<a id={'asset-'+e.iso} href={'?'+params}>
            {label}<time dateTime={v.period}>{period(v.period)}</time>
            <b data-direction={readingDirection(metric,v.value)}>{date?displayAmount(v.value,v.unit,zh).number+'%':quote(v)}</b>
            <Spark card={c} range={range} delta={delta}/>
            {amount&&(!c.change||date)?<span className="change" data-direction={changeDirection(delta)}>{amount.number+amount.unit}</span>:<Change card={c}/>}
            {r&&<div className="boardRank">
              <div><strong>{r.tied&&(zh?'并列 ':'Tie ')}#{r.position}</strong>
                {gap&&<small>{zh?'较 ':'vs '}{first} {gap.number+gap.unit}</small>}</div>
              <div aria-hidden="true">
                <i style={{left:Math.min(at(0),at(v.value))+'%',width:Math.abs(at(v.value)-at(0))+'%'}}/>
                <i style={{left:at(0)+'%'}}/>
                {base!=null&&<i style={{left:at(base)+'%'}}/>}
              </div>
            </div>}
          </a>:<span className="boardAbsent">{label} · {incompatible?(zh?'口径冲突':'Incompatible'):(zh?'缺测':'Missing')}</span>}
          {first!==e.iso&&v&&(!date||base!=null)?<a id={'cross-'+e.iso} className="matchMarket" aria-label={(zh?'比较 ':'Compare ')+first+' / '+e.iso}
            href={boardComparison(first,e.iso,metric,outside||outsideBase?'All':range,date)}>{zh?'对比':'Pair'}</a>:<small>{e.iso===first?(zh?'基准':'Base'):'—'}</small>}
        </div>
      })}
    </div>
    {date&&((metric==='cpi_inflation'&&date==='2025-01-01')||(metric==='policy_rate_international'&&date>='1999-01-01'))&&
      rows.some(r=>r.economy.iso===(metric==='cpi_inflation'?'USA':'DEU')&&r.value==null)&&
      <ReferenceSeries batch={queryId(snapshot)} country={metric==='cpi_inflation'?'USA':'DEU'} metric={metric} date={date}/>}
    {sort!=='default'&&sort!=='name'&&rows.some(row=>(sort==='rise'||sort==='fall'?row.delta:row.value)==null)&&
      <p>{zh?'缺测排在最后。':'Missing readings sort last.'}</p>}
    <small>{Array.from(new Set(rows.map(r=>r.card?.latest?.source.code).filter(Boolean))).join(' / ')} · {snapshot.batch_id.slice(0,12)}</small>
    <BackToChart/>
  </section>
})
