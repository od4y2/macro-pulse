import { useLanguage } from './Language.tsx'
import { useState, type CSSProperties } from 'react'
import { ArrowDownRight, ArrowRight, ChartColumn, ArrowUpRight, Banknote, ChartNoAxesCombined, ChevronRight, Info, Minus, ShoppingBasket, Table2, UsersRound } from 'lucide-react'
import { dateLabel, suffix, compactValue, metrics, rankOf, provider, series, windows, type Card, type Economy, type Metric, type Span } from './model.ts'
import {jobWindow} from './chartTools.ts'
import {pointDelta,storyHref} from './storyRoute.ts'
import {intervalPeers,type Interval} from './exploreInterval.ts'
import {displayAmount,type Selection} from './IntervalPanel.tsx'
import { InteractiveTrend } from './ChartTools.tsx'
import { Trend } from './Trend.tsx'
import { Flag } from './Flag.tsx'

const symbols = {gdp_real_growth:ChartNoAxesCombined,cpi_inflation:ShoppingBasket,unemployment_rate:UsersRound,policy_rate:Banknote,policy_rate_international:Banknote}
export function SymbolMark({metric}:{metric:Metric}) {
  const Icon = symbols[metric as keyof typeof symbols] ?? ChartNoAxesCombined
  return <span className="symbol" style={{color:metrics[metric].ink,background:metrics[metric].tint}}><Icon size={17}/></span>
}

export function Change({card}:{card:Card}) {
  const {tr}=useLanguage()
  const change = card.change
  if (!change) return <span className="missing" title={tr(card.change_reason ?? 'No comparable previous period')}>—</span>
  const Arrow = {up:ArrowUpRight,down:ArrowDownRight,unchanged:Minus}[change.direction] ?? Minus
  return <span className="change"><Arrow size={15} strokeWidth={2.4}/>{tr(change.change_display.replace(/^-/,'−'))}</span>
}

const headline = {
  gdp_real_growth: ['Real GDP growth accelerated','Real GDP growth slowed','Real GDP growth held steady'],
  cpi_inflation: ['Inflation rose','Inflation eased','Inflation held steady'],
  unemployment_rate: ['Unemployment rose','Unemployment fell','Unemployment held steady'],
  policy_rate: ['The policy rate rose','The policy rate fell','The policy rate held steady'],
}

type SeriesActions = {card:Card, showData:()=>void, showSource:()=>void}

export function SeriesTools({card,showData,showSource,disabled}:SeriesActions & {disabled?:boolean}) {
  const {tr}=useLanguage()
  return <div className="seriesTools" role="group" aria-label={tr(card.title)}>
    <button disabled={disabled} aria-haspopup="dialog" aria-label={tr("Sources & notes")} onClick={showSource}>
      <Info size={15}/><span>{tr("Sources & notes")}{card.latest && <small>{tr(provider(card.latest.source.system))}{card.freshness==='lagging' && tr(' · Lagging')}</small>}</span>
    </button>
    <button disabled={disabled} aria-haspopup="dialog" onClick={showData}><Table2 size={15}/>{tr("Data table")}</button>
  </div>
}

export function Lead({card,range,setRange,showData,showSource,interval,setDates,studyYear}:SeriesActions & Selection & {
  range:Span, setRange:(s:Span)=>void,studyYear?:number
}) {
  const {tr,zh}=useLanguage()
  const [toolSlot,setToolSlot]=useState<HTMLDivElement|null>(null)
  const {latest:l,change:c,indicator_id:key} = card
  if (!l) return <section className="lead"><h2>{tr("Observations unavailable")}</h2><p>{tr(card.unavailable_reason)}</p></section>
  const title = interval.custom?metrics[key].label:c && Object.hasOwn(headline,key) ? headline[key as keyof typeof headline][c.direction==='up'?0:c.direction==='down'?1:2] : card.title
  const end=interval.custom?interval.end:l
  const change=interval.custom?displayAmount(interval.delta,l.unit,zh,true):null
  const study=studyYear&&key==='unemployment_rate'?studyYear:undefined
  const original=study&&jobWindow(card,study)
  const last=Number(l.period.slice(0,4))
  const current=study&&jobWindow(card,last)
  const shown=original&&original.points.every(p=>series(card,range).includes(p))
  const describe=(delta:number)=>delta===0?(zh?'持平':'unchanged'):
    (delta>0?(zh?'上升 ':'up '):(zh?'下降 ':'down '))+pointDelta(delta)+(zh?' 个百分点':' pp')
  return <section className="lead" style={{'--accent':metrics[key].accent} as CSSProperties} aria-label={tr(card.title)}>
    <div className="between leadTop">
      <div className="period"><span/>{tr(dateLabel(end.period,l.frequency))}<b>·</b>{interval.custom?(zh?'选区终值':'End'):tr(l.frequency)}</div>
      <div className="interval" role="group" aria-label={tr("Time range")}>{windows.map(w=>
        <button key={w} aria-pressed={range===w} onClick={()=>setRange(w)}>{tr(w)}</button>)}</div>
      <div className="chartSlot" ref={setToolSlot}/>
    </div>
    <h2>{tr(title)}</h2>
    <div className={'reading'+(!suffix(l.unit)?' measured':'')}>
      <strong>{compactValue(end.value,interval.custom?interval.end.display:l.value_display)}<span>{tr(suffix(l.unit) || ' '+l.unit_display)}</span></strong>
      {interval.custom&&change?<div className="delta"><span className="change">{change.number+change.unit}</span>
        <span>{zh?'相比 ':'vs '}{tr(dateLabel(interval.start.period,l.frequency))}</span></div>:
        study?<div className="delta"><span>{zh?'最新 ':'Latest '}{last-1}–{last}</span>
          <b>{current?describe(current.delta):(zh?'缺少可比年值':'Comparable values unavailable')}</b></div>:
          c && <div className="delta"><Change card={card}/><span>{zh?'前值 ':'from '}{compactValue(Number(c.prior_value_display),c.prior_value_display)}{tr(suffix(l.unit))}{zh?' · ':' in '}{tr(dateLabel(c.prior_period,l.frequency))}</span></div>}
    </div>
    {!c && !interval.custom && <div className="reason">{tr(card.change_reason ?? 'No comparable previous period')}</div>}
    {study&&<div className="jobWindows">
      <span className={shown?'jobMark':undefined}>{zh?'专题 ':'Study '}{study-1}–{study} · {original?describe(original.delta):
        (zh?'这两年缺少可比年值':'Comparable values unavailable')}</span>
      {original&&!shown&&<button onClick={()=>setRange('All')}>{zh?'查看范围外的专题年份':'Show study years outside this window'}</button>}
      {interval.custom&&<span>{zh?'最新 ':'Latest '}{last-1}–{last} · {current?describe(current.delta):(zh?'缺少可比年值':'Comparable values unavailable')}</span>}
      <a href={storyHref(new URLSearchParams(location.search).get('country')!,study)}>{zh?'回到专题':'Back to study'}</a>
    </div>}
    <InteractiveTrend key={range} slot={toolSlot} card={card} range={range} interval={interval} setDates={setDates}
      studyPoints={original&&shown?original.points:undefined}/>
    {key==='unemployment_rate'&&l.source.system==='world_bank'&&l.source.code==='SL.UEM.TOTL.ZS'&&
      <p className="jobSource">{zh?'世界银行 · ILO 年度模型估计。变化量按原值计算。':'World Bank · Annual ILO model estimates. Changes use unrounded values.'}</p>}
    {interval.custom&&change&&<div className="selectionReading">
      <span>{tr(dateLabel(interval.start.period,l.frequency))} – {tr(dateLabel(end.period,l.frequency))} · {interval.stats.count}{zh?' 期':' points'} · {change.number+change.unit}</span>
      {end.period!==l.period&&<span>{zh?'全图最新值':'Latest'} · {tr(dateLabel(l.period,l.frequency))}　{l.value_display}{tr(suffix(l.unit)||' '+l.unit_display)}</span>}
    </div>}
    <div className="leadFoot">
      <SeriesTools card={card} showData={showData} showSource={showSource}/>
    </div>
  </section>
}

export function Tile({card,range,select}:{card:Card,range:Span,select:()=>void}) {
  const {tr,zh}=useLanguage()
  const {latest:l,indicator_id:key} = card
  return <button className="tile" disabled={!l} onClick={select}
    aria-label={l?(zh?'查看':'Focus ')+tr(card.title):tr(card.title)+(zh?'暂无数据':' unavailable')} style={{'--ink':metrics[key].ink} as CSSProperties}>
    <div className="tileTop"><SymbolMark metric={key}/><h3>{tr(metrics[key].label)}</h3><ChevronRight size={16}/></div>
    {l ? <div className="tileDetail">
      <div><strong>{l.value_display}{tr(suffix(l.unit))}</strong>
        <div className="tileMeta"><Change card={card}/><time dateTime={l.period}>{tr(dateLabel(l.period,l.frequency))}</time></div>
      </div>
      {card.points.length ? <Trend card={card} range={range} small/> :
        <small className="tileSource">{tr(provider(l.source.system))} · {tr(l.frequency)}</small>}
    </div> : <p>{tr(card.unavailable_reason ?? 'No observations')}</p>}
  </button>
}

export function Across({economies,economy,card,interval,select,compare}:{
  economies:Economy[], economy:Economy, card:Card, interval:Interval, select:(iso:string)=>void,compare:()=>void
}) {
  const {tr,zh}=useLanguage()
  const [ascending,sort] = useState(false)
  const [change,rankChange]=useState(false)
  if(!card.latest) return null
  const l = card.latest
  const byChange=change&&!interval.reason
  const rows = intervalPeers(economies,card,interval,byChange).sort((a,b)=>ascending?a.value-b.value:b.value-a.value)
  const rank=rankOf(rows,economy.iso)
  const low = Math.min(...rows.map(row=>row.value),0), high = Math.max(...rows.map(row=>row.value),0)
  const extent = high-low || 1
  const metric = metrics[card.indicator_id]
  const label = dateLabel(interval.end?.period??l.period,l.frequency)
  const from=interval.start&&tr(dateLabel(interval.start.period,l.frequency))
  const level=zh?'期末值':'End value',delta=zh?'区间变化':'Net change'
  function amount(value:number|null,diff:boolean){
    if(value===null)return '—'
    const v=displayAmount(value,l.unit,zh,diff)
    return v.number+v.unit
  }
  const excluded=economies.filter(e=>!rows.some(r=>r.economy.iso===e.iso))
  return <section className="comparison peerTable" id="peer-ranking" tabIndex={-1} aria-label={tr("Across economies")}>
    <div className="between sectionHeading">
      <div><h2>{zh?'同期排名':'Peer ranking'}</h2><p>{tr(card.title)} · {from&&from+' – '}{tr(label)} · {tr(l.unit_display)}</p></div>
      <div className="rankActions">
        {from&&l.unit!=='constant_local_currency'&&<div className="rankMode" role="group" aria-label={zh?'排名依据':'Rank by'}>
          {[level,delta].map((label,i)=><button key={i} aria-pressed={byChange===!!i} onClick={()=>rankChange(!!i)}>{label}</button>)}
        </div>}
        <button className="secondary compareLink" onClick={compare}><ChartColumn size={16}/>{zh?'跨国比较':'Compare'}</button>
        {rows.length>1 && <button className="sort" title={tr(ascending?"Sort highest first":"Sort lowest first")} onClick={()=>sort(!ascending)}>
        {tr(ascending?'Lowest first':'Highest first')} <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" style={{transform:ascending?'scaleY(-1)':''}}><path d="M2 4h12M2 8h8M2 12h4"/></svg>
        </button>}
      </div>
    </div>
    {rank && <p className="rankNote">
      <Flag iso={economy.iso}/>{tr(economy.name)}
      <strong>{zh?(rank.tied?'并列第 ':'第 ')+rank.position+' 位':(rank.tied?'Joint #':'#')+rank.position}</strong>
      {zh?'按'+(byChange?delta:level)+'从高到低，共 '+rows.length+' 个可比经济体':'of '+rows.length+' by '+(byChange?delta:level).toLowerCase()+', highest first'}
    </p>}
    {l.unit!=='constant_local_currency'&&<details className="rankingRules">
      <summary>{zh?'排名规则 · 排除 '+excluded.length+' 个经济体':'Ranking rules · '+excluded.length+' excluded'}</summary>
      <p>{zh?'按未取整数值排名，同值并列，下一名跳过并列人数。切换表格顺序不改名次。':'Rank uses unrounded values. Equal values share a rank and leave gaps. Sorting does not change ranks.'}</p>
      {excluded.map(e=>{
        const points=e.cards.find(c=>c.indicator_id===card.indicator_id)?.points??[]
        const absent=[byChange&&interval.start?.period,interval.end?.period??l.period].filter((d):d is string=>!!d&&!points.some(p=>p.period===d&&p.value!==null))
        return <p key={e.iso}>{tr(e.name)} · {absent.length?(zh?'缺少 ':'Missing ')+absent.map(d=>tr(dateLabel(d,l.frequency))).join(' / '):zh?'两期口径不可比':'Incompatible basis'}</p>
      })}
    </details>}
    {rows.length<2 ? <p className="alone">{byChange?(zh?'没有其他经济体在起止两期都有可比数据。':'No peers have comparable observations at both dates.'):tr(l.unit==='constant_local_currency'?'National currencies differ. Use the indexed comparison for relative growth.':'No other economy has a comparable observation for '+label+' in this snapshot.')}</p> :
    <div className="gridTable" style={{'--ink':metric.ink,'--tint':metric.tint} as CSSProperties}>
      <div className="row columns"><span>{tr("Economy")}</span><span aria-live="polite">{byChange?delta:level} <span className="direction">{ascending?"↑":"↓"}</span></span><span>{byChange?level:delta}</span><span>{tr("trend")}</span></div>
      {rows.map(({economy:e,value,endValue,delta:diff,card:item})=>
        <button className="row" key={e.iso} aria-current={economy.iso===e.iso} onClick={()=>select(e.iso)}>
          <span className="rowName"><Flag iso={e.iso}/>{tr(e.name)}</span>
          <span className="rowValue"><span className="bar"><i style={{left:(Math.min(0,value)-low)/extent*100+'%',width:Math.abs(value)/extent*100+'%'}}/></span>{amount(value,byChange)}</span>
          <span>{amount(byChange?endValue:diff,!byChange)}</span><Trend card={item} range="All" small/><ArrowRight size={15}/>
        </button>)}
      <p className="explain">{zh?'区间变化为终值减起值，缺少任一端点时不计算。选择经济体可查看其最新读数。':'Change is end minus start. Both dates are required. Select an economy to see its latest reading.'}</p>
    </div>}
  </section>
}
