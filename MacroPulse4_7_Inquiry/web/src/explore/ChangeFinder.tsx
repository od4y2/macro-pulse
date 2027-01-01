import { useMemo } from 'react'
import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { changeDirection, dateLabel, monthOf, type Card, type Span } from '../shared/model.ts'
import { periodMoves } from './exploreInterval.ts'
import { displayAmount, type Selection } from './IntervalPanel.tsx'

export function ChangeFinder({card,range,interval,setDates}:Selection&{card:Card,range:Span}){
  const {tr,zh}=useLanguage()
  const moves=useMemo(()=>periodMoves(card,range),[card,range])
  if(!card.latest||interval.reason)return null
  if(!moves.length)return <p className="moveGap">{zh?'没有连续两期的读数。可自行选取起止期，缺口保留。':
    'No consecutive observations. Pick the two dates to compare across gaps.'}</p>
  const {unit,frequency}=card.latest
  const title=frequency==='annual'?(zh?'逐年变化':'Yearly changes'):
    frequency==='monthly'?(zh?'逐月变化':'Monthly changes'):(zh?'逐季变化':'Quarterly changes')
  const date=(s:string)=>tr(dateLabel(s,frequency))
  type Move=typeof moves[number]
  const label=(m:Move)=>date(m.from)+' – '+date(m.to)
  const value=(m:Move)=>{
    const a=displayAmount(m.delta,unit,zh,true)
    return a.number+a.unit
  }
  const active=(m:Move)=>interval.custom&&m.from===interval.start.period&&m.to===interval.end.period
  const selectMove=(m?:Move)=>setDates(m?[m.from,m.to]:null)
  const max=Math.max(...moves.map(m=>Math.abs(m.delta)))||1
  const begin=monthOf(interval.options[0]),span=monthOf(interval.options.at(-1)!)-begin
  const current=moves.findIndex(active)
  const slots=span/(monthOf({period:moves[0].to})-monthOf({period:moves[0].from}))
  function shortcut(up:boolean){
    const best=moves.reduce((a,b)=>(up?b.delta>a.delta:b.delta<a.delta)?b:a)
    if(up?best.delta<=0:best.delta>=0)return null
    const ties=moves.filter(m=>m.delta===best.delta).length
    const Arrow=up?ArrowUpRight:ArrowDownRight
    return <button type="button" data-direction={up?'up':'down'} aria-pressed={active(best)}
      onClick={()=>selectMove(active(best)?undefined:best)}>
      <span><Arrow size={16}/>{up?(zh?'最大升幅':'Largest rise'):(zh?'最大降幅':'Largest fall')}
        {ties>1&&<small>×{ties}</small>}</span>
      <time>{label(best)}</time><b>{value(best)}</b>
    </button>
  }
  return <section className="moves" aria-label={title}>
    <div className="moveList">
      <label><span>{interval.custom&&(zh?'全图 · ':'Full · ')}{title} <small>{date(interval.options[0].period)} – {date(interval.options.at(-1)!.period)}</small></span>
        <select aria-label={title} value={current} data-direction={changeDirection(moves[current]?.delta)} onChange={e=>{
          if(e.target.value==='pick')document.querySelector<HTMLSelectElement>('.dateBounds select')?.focus()
          else selectMove(e.target.value==='reset'?undefined:moves[Number(e.target.value)])
        }}>
          <option value="-1" disabled>{interval.custom?date(interval.start.period)+' – '+date(interval.end.period):
            zh?'选择两期':'Compare dates'}</option>
          <option value="pick">{zh?'自选起止期':'Choose start and end'}</option>
          {interval.custom&&<option value="reset">{zh?'重置区间':'Reset dates'}</option>}
          {moves.map((m,i)=><option key={m.to} value={i} data-direction={changeDirection(m.delta)}>{label(m)}　{value(m)}</option>)}
        </select>
      </label>
      <svg viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 20H100" stroke="currentColor" strokeWidth=".6"/>
        {moves.map(m=>{
          const h=19*Math.abs(m.delta)/max
          return <rect key={m.to} x={100*(monthOf({period:m.from})-begin)/span+12/slots}
            width={76/slots} y={m.delta>0?20-h:20} height={h} data-direction={changeDirection(m.delta)}
            opacity={current>=0&&!active(m) ? .45 : 1}><title>{label(m)+' · '+value(m)}</title></rect>
        })}
      </svg>
    </div>
    {shortcut(true)}{shortcut(false)}
  </section>
}
