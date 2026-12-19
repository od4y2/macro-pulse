import { useLanguage } from './Language.tsx'
import { useState, type CSSProperties } from 'react'
import { ArrowDownRight, ArrowRight, ArrowUpRight, Banknote, ChartNoAxesCombined, ChevronRight, Info, Minus, ShoppingBasket, Table2, UsersRound } from 'lucide-react'
import { dateLabel, suffix, compactValue, metrics, peers, provider, windows, type Card, type Economy, type Metric, type Span } from './model.ts'
import { InteractiveTrend } from './ChartTools.tsx'
import { Trend } from './Trend.tsx'
import br from 'flag-icons/flags/4x3/br.svg'
import cn from 'flag-icons/flags/4x3/cn.svg'
import de from 'flag-icons/flags/4x3/de.svg'
import gb from 'flag-icons/flags/4x3/gb.svg'
import ind from 'flag-icons/flags/4x3/in.svg'
import jp from 'flag-icons/flags/4x3/jp.svg'
import kr from 'flag-icons/flags/4x3/kr.svg'
import mx from 'flag-icons/flags/4x3/mx.svg'
import us from 'flag-icons/flags/4x3/us.svg'
import za from 'flag-icons/flags/4x3/za.svg'

const flags:Record<string,string> = {BRA:br,CHN:cn,DEU:de,GBR:gb,IND:ind,JPN:jp,KOR:kr,MEX:mx,USA:us,ZAF:za}
export function Flag({iso}:{iso:string}) {
  return flags[iso] && <img className="flag" src={flags[iso]} alt=""/>
}

const symbols = {gdp_real_growth:ChartNoAxesCombined,cpi_inflation:ShoppingBasket,unemployment_rate:UsersRound,policy_rate:Banknote}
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

export function Lead({card,range,setRange,showData,showSource}:SeriesActions & {
  range:Span, setRange:(s:Span)=>void
}) {
  const {tr,zh}=useLanguage()
  const [toolSlot,setToolSlot]=useState<HTMLDivElement|null>(null)
  const {latest:l,change:c,indicator_id:key} = card
  if (!l) return <section className="lead"><h2>{tr("Observations unavailable")}</h2><p>{tr(card.unavailable_reason)}</p></section>
  const title = c && Object.hasOwn(headline,key) ? headline[key as keyof typeof headline][c.direction==='up'?0:c.direction==='down'?1:2] : card.title
  return <section className="lead" style={{'--accent':metrics[key].accent} as CSSProperties} aria-label={tr(card.title)}>
    <div className="between leadTop">
      <div className="period"><span/>{tr(dateLabel(l.period,l.frequency))}<b>·</b>{tr(l.frequency)}</div>
      <div className="interval" role="group" aria-label={tr("Time range")}>{windows.map(w=>
        <button key={w} aria-pressed={range===w} onClick={()=>setRange(w)}>{tr(w)}</button>)}</div>
      <div className="chartSlot" ref={setToolSlot}/>
    </div>
    <h2>{tr(title)}</h2>
    <div className={'reading'+(!suffix(l.unit)?' measured':'')}>
      <strong>{compactValue(l.value,l.value_display)}<span>{tr(suffix(l.unit) || ' '+l.unit_display)}</span></strong>
      {c && <div className="delta"><Change card={card}/><span>{zh?'前值 ':'from '}{compactValue(Number(c.prior_value_display),c.prior_value_display)}{tr(suffix(l.unit))}{zh?' · ':' in '}{tr(dateLabel(c.prior_period,l.frequency))}</span></div>}
    </div>
    {!c && <div className="reason">{tr(card.change_reason ?? 'No comparable previous period')}</div>}
    <InteractiveTrend key={range} slot={toolSlot} card={card} range={range}/>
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
      <Trend card={card} range={range} small/>
    </div> : <p>{tr(card.unavailable_reason ?? 'No observations')}</p>}
  </button>
}

export function Across({economies,economy,card,range,select}:{
  economies:Economy[], economy:Economy, card:Card, range:Span, select:(iso:string)=>void
}) {
  const {tr}=useLanguage()
  const [ascending,sort] = useState(false)
  if(!card.latest) return null
  const l = card.latest
  const rows = peers(economies,card).sort((a,b)=>ascending?a.value-b.value:b.value-a.value)
  const low = Math.min(...rows.map(row=>row.value),0), high = Math.max(...rows.map(row=>row.value),0)
  const extent = high-low || 1
  const metric = metrics[card.indicator_id]
  const label = dateLabel(l.period,l.frequency)
  return <section className="comparison" aria-label={tr("Across economies")}>
    <div className="between sectionHeading">
      <div><h2>{tr("Across economies")}</h2><p>{tr(card.title)} · {tr(label)} · {tr(l.unit_display)}</p></div>
      {rows.length>1 && <button className="sort" title={tr(ascending?"Sort highest first":"Sort lowest first")} onClick={()=>sort(!ascending)}>
        {tr(ascending?'Lowest first':'Highest first')} <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" style={{transform:ascending?'scaleY(-1)':''}}><path d="M2 4h12M2 8h8M2 12h4"/></svg>
      </button>}
    </div>
    {rows.length<2 ? <p className="alone">{tr(l.unit==='constant_local_currency'?'National currencies differ. Use the indexed comparison for relative growth.':'No other economy has a comparable observation for '+label+' in this snapshot.')}</p> :
    <div className="gridTable" style={{'--ink':metric.ink,'--tint':metric.tint} as CSSProperties}>
      <div className="row columns"><span>{tr("Economy")}</span><span aria-live="polite">{tr("Value")} <span className="direction">{ascending?"↑":"↓"}</span></span><span>{tr("Change")}</span><span>{tr(range==='All'?'Full':range)} {tr("trend")}</span></div>
      {rows.map(({economy:e,value,display,card:item})=>
        <button className="row" key={e.iso} aria-current={economy.iso===e.iso} onClick={()=>select(e.iso)}>
          <span className="rowName"><Flag iso={e.iso}/>{tr(e.name)}</span>
          <span className="rowValue"><span className="bar"><i style={{left:(Math.min(0,value)-low)/extent*100+'%',width:Math.abs(value)/extent*100+'%'}}/></span>{tr(display)}{tr(suffix(l.unit))}</span>
          <Change card={item}/><Trend card={item} range={range} small/><ArrowRight size={15}/>
        </button>)}
      <p className="explain">{tr("Values are matched by period, frequency and unit. Change uses consecutive periods. Rate differences are in percentage points. Select an economy to open its latest reading.")}</p>
    </div>}
  </section>
}
