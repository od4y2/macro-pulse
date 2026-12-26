import { bilingual } from '../shared/bilingual.ts'
import { features } from '../shared/features.ts'
import { useLanguage } from '../shared/Language.tsx'
import { useState, type CSSProperties } from 'react'
import { ArrowDownRight, ArrowRight, ChartColumn, ArrowUpRight, Banknote, ChartNoAxesCombined, ChevronRight, Info, Minus, ShoppingBasket, Table2, UsersRound } from 'lucide-react'
import { changeDirection, dateLabel, suffix, compactValue, metrics, rankOf, provider, readingDirection, series, windows, type Card, type Economy, type Metric, type Span } from '../shared/model.ts'
import { jobWindow } from '../charts/chartTools.ts'
import { pointDelta, storyHref } from '../home/storyRoute.ts'
import { intervalPeers, type Interval } from './exploreInterval.ts'
import { displayAmount, type Selection } from './IntervalPanel.tsx'
import { InteractiveTrend } from '../charts/ChartTools.tsx'
import { Trend } from '../charts/Trend.tsx'
import { Flag } from '../shared/Flag.tsx'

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
  return <span className="change" data-direction={change.direction}><Arrow size={15} strokeWidth={2.4}/>{tr(change.change_display.replace(/^-/,'−'))}</span>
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
    <button disabled={disabled} aria-haspopup="dialog" aria-label={tr("Sources & notes")} onClick={e=>{e.currentTarget.focus({preventScroll:true});showSource()}}>
      <Info size={15}/><span>{tr("Sources & notes")}{card.latest && <small>{tr(provider(card.latest.source.system))}{card.freshness==='lagging' && tr(' · Lagging')}</small>}</span>
    </button>
    <button disabled={disabled} aria-haspopup="dialog" onClick={e=>{e.currentTarget.focus({preventScroll:true});showData()}}><Table2 size={15}/>{tr("Data table")}</button>
  </div>
}

function readingTitle(card:Card,custom:boolean){
  const {indicator_id:key,change}=card
  if(features.A||custom)return metrics[key].label
  if(!change||!Object.hasOwn(headline,key))return card.title
  const index=change.direction==='up'?0:change.direction==='down'?1:2
  return headline[key as keyof typeof headline][index]
}

export function Lead({card,range,setRange,showData,showSource,interval,setDates,studyYear}:SeriesActions & Selection & {
  range:Span, setRange:(s:Span)=>void,studyYear?:number
}) {
  const {tr,zh}=useLanguage()
  const t=bilingual(zh)
  const [toolSlot,setToolSlot]=useState<HTMLDivElement|null>(null)
  const {latest:l,change:c,indicator_id:key} = card
  if (!l) return <section className="lead"><h2>{tr("Observations unavailable")}</h2><p>{tr(card.unavailable_reason)}</p></section>
  const title=readingTitle(card,interval.custom)
  const end=interval.custom?interval.end:l
  const change=interval.custom?displayAmount(interval.delta,l.unit,zh,true):null
  const study=studyYear&&key==='unemployment_rate'?studyYear:undefined
  const original=study&&jobWindow(card,study)
  const last=Number(l.period.slice(0,4))
  const current=study&&jobWindow(card,last)
  const visible=original?series(card,range):[]
  const shown=original&&original.points.every(p=>visible.includes(p))
  const describe=(delta:number)=><span data-direction={changeDirection(delta)}>{delta===0?t('持平','unchanged'):
    (delta>0?t('上升 ','up '):t('下降 ','down '))+pointDelta(delta)+t(' 个百分点',' pp')}</span>
  const latest=study&&(current?describe(current.delta):t('缺少可比年值','Comparable values unavailable'))
  return <section className="lead" style={{'--accent':metrics[key].accent} as CSSProperties} aria-label={tr(card.title)}>
    <div className="between leadTop">
      <div className="period"><span/>{tr(dateLabel(end.period,l.frequency))}<b>·</b>{interval.custom?t('选区终值','End'):tr(l.frequency)}</div>
      <div className="interval" role="group" aria-label={tr("Time range")}>{windows.map(w=>
        <button key={w} aria-pressed={range===w} onClick={()=>setRange(w)}>{tr(w)}</button>)}</div>
      <div className="chartSlot" ref={setToolSlot}/>
    </div>
    <h2>{tr(title)}</h2>
    <div className={'reading'+(!suffix(l.unit)?' measured':'')}>
      <strong data-direction={readingDirection(key,end.value)}>{compactValue(end.value,interval.custom?interval.end.display:l.value_display)}<span>{tr(suffix(l.unit) || ' '+l.unit_display)}</span></strong>
      {interval.custom&&change?<div className="delta"><span className="change" data-direction={changeDirection(interval.delta)}>{change.number+change.unit}</span>
        <span>{t('相比 ','vs ')}{tr(dateLabel(interval.start.period,l.frequency))}</span></div>:
        study?<div className="delta"><span>{t('最新 ','Latest ')}{last-1}–{last}</span>
          <b>{latest}</b></div>:
          c && <div className="delta"><Change card={card}/><span>{t('较 ','vs ')}{tr(dateLabel(c.prior_period,l.frequency))} · {t('前值 ','prior ')}{compactValue(Number(c.prior_value_display),c.prior_value_display)}{tr(suffix(l.unit))}</span></div>}
    </div>
    {!c && !interval.custom && <div className="reason">{tr(card.change_reason ?? 'No comparable previous period')}</div>}
    {study&&<div className="jobWindows">
      <span className={shown?'jobMark':undefined}>{t('专题 ','Study ')}{study-1}–{study} · {original?describe(original.delta):
        t('这两年缺少可比年值','Comparable values unavailable')}</span>
      {original&&!shown&&<button onClick={()=>setRange('All')}>{t('查看范围外的专题年份','Show study years outside this window')}</button>}
      {interval.custom&&<span>{t('最新 ','Latest ')}{last-1}–{last} · {latest}</span>}
      <a href={storyHref(new URLSearchParams(location.search).get('country')!,study)}>{t('回到专题','Back to study')}</a>
    </div>}
    <InteractiveTrend key={range} slot={toolSlot} card={card} range={range} interval={interval} setDates={setDates}
      studyPoints={original&&shown?original.points:undefined}/>
    {key==='unemployment_rate'&&l.source.system==='world_bank'&&l.source.code==='SL.UEM.TOTL.ZS'&&
      <p className="jobSource">{t('世界银行 · ILO 年度模型估计。变化量按原值计算。','World Bank · Annual ILO model estimates. Changes use unrounded values.')}</p>}
    {interval.custom&&change&&<div className="selectionReading">
      <span>{tr(dateLabel(interval.start.period,l.frequency))} – {tr(dateLabel(end.period,l.frequency))} · {interval.stats.count}{t(' 期',' points')} · <b data-direction={changeDirection(interval.delta)}>{change.number+change.unit}</b></span>
      {end.period!==l.period&&<span>{t('全图最新值','Latest')} · {tr(dateLabel(l.period,l.frequency))}　{l.value_display}{tr(suffix(l.unit)||' '+l.unit_display)}</span>}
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
      <div><strong data-direction={readingDirection(key,l.value)}>{l.value_display}{tr(suffix(l.unit))}</strong>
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
  const t=bilingual(zh)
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
  const level=t('期末值','End value'),delta=t('区间变化','Net change')
  const [primary,secondary]=byChange?[delta,level]:[level,delta]
  function amount(value:number|null,diff:boolean){
    if(value===null)return '—'
    const v=displayAmount(value,l.unit,zh,diff)
    return v.number+v.unit
  }
  const excluded=economies.filter(e=>!rows.some(r=>r.economy.iso===e.iso))
  return <section className="comparison peerTable" id="peer-ranking" tabIndex={-1} aria-label={tr("Across economies")}>
    <div className="between sectionHeading">
      <div><h2>{t('同期排名','Peer ranking')}</h2><p>{tr(card.title)} · {from&&from+' – '}{tr(label)} · {tr(l.unit_display)}</p></div>
      <div className="rankActions">
        {from&&l.unit!=='constant_local_currency'&&<div className="rankMode" role="group" aria-label={t('排名依据','Rank by')}>
          {[level,delta].map((label,i)=><button key={i} aria-pressed={byChange===!!i} onClick={()=>rankChange(!!i)}>{label}</button>)}
        </div>}
        <button className="secondary compareLink" onClick={compare}><ChartColumn size={16}/>{t('跨国比较','Compare')}</button>
        {rows.length>1 && <button className="sort" title={tr(ascending?"Sort highest first":"Sort lowest first")} onClick={()=>sort(!ascending)}>
        {tr(ascending?'Lowest first':'Highest first')} <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" style={{transform:ascending?'scaleY(-1)':''}}><path d="M2 4h12M2 8h8M2 12h4"/></svg>
        </button>}
      </div>
    </div>
    {rank && <p className="rankNote">
      <Flag iso={economy.iso}/>{tr(economy.name)}
      <strong>{(rank.tied?t('并列第 ','Joint #'):t('第 ','#'))+rank.position+t(' 位','')}</strong>
      {zh?'按'+primary+'从高到低，共 '+rows.length+' 个可比经济体':'of '+rows.length+' by '+primary.toLowerCase()+', highest first'}
    </p>}
    {l.unit!=='constant_local_currency'&&<details className="rankingRules">
      <summary>{zh?'排名规则 · 排除 '+excluded.length+' 个经济体':'Ranking rules · '+excluded.length+' excluded'}</summary>
      <p>{t('按未取整数值排名，同值并列，下一名跳过并列人数。切换表格顺序不改名次。','Rank uses unrounded values. Equal values share a rank and leave gaps. Sorting does not change ranks.')}</p>
      {excluded.map(e=>{
        const points=e.cards.find(c=>c.indicator_id===card.indicator_id)?.points??[]
        const absent=[byChange&&interval.start?.period,interval.end?.period??l.period].filter((d):d is string=>!!d&&!points.some(p=>p.period===d&&p.value!==null))
        return <p key={e.iso}>{tr(e.name)} · {absent.length?t('缺少 ','Missing ')+absent.map(d=>tr(dateLabel(d,l.frequency))).join(' / '):t('两期口径不可比','Incompatible basis')}</p>
      })}
    </details>}
    {rows.length<2 ? <p className="alone">{byChange?t('没有其他经济体在起止两期都有可比数据。','No peers have comparable observations at both dates.'):tr(l.unit==='constant_local_currency'?'National currencies differ. Use the indexed comparison for relative growth.':'No other economy has a comparable observation for '+label+' in this snapshot.')}</p> :
    <div className="gridTable" style={{'--ink':metric.ink,'--tint':metric.tint} as CSSProperties}>
      <div className="row columns"><span>{tr("Economy")}</span><span aria-live="polite">{primary} <span className="direction">{ascending?"↑":"↓"}</span></span><span>{secondary}</span><span>{tr("trend")}</span></div>
      {rows.map(({economy:e,value,endValue,delta:diff,card:item})=>
        <button className="row" key={e.iso} aria-current={economy.iso===e.iso} onClick={()=>select(e.iso)}>
          <span className="rowName"><Flag iso={e.iso}/>{tr(e.name)}</span>
          <span className="rowValue" data-direction={byChange?changeDirection(value):readingDirection(card.indicator_id,value)}><span className="bar"><i style={{left:(Math.min(0,value)-low)/extent*100+'%',width:Math.abs(value)/extent*100+'%'}}/></span>{amount(value,byChange)}</span>
          <span data-direction={byChange?readingDirection(card.indicator_id,endValue):changeDirection(diff)}>{amount(byChange?endValue:diff,!byChange)}</span><Trend card={item} range="All" small/><ArrowRight size={15}/>
        </button>)}
      <p className="explain">{t('区间变化为终值减起值，缺少任一端点时不计算。选择经济体可查看其最新读数。','Change is end minus start. Both dates are required. Select an economy to see its latest reading.')}</p>
    </div>}
  </section>
}
