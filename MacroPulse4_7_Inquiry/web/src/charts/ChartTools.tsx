import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { ArrowLeft, ArrowRight, ChartNoAxesCombined, Expand, Maximize, Minimize, SlidersHorizontal, X } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { Trend } from './Trend.tsx'
import { intervalRank } from '../explore/exploreInterval.ts'
import { displayAmount } from '../explore/IntervalPanel.tsx'
import { deltaValue } from '../comparison/comparisonModel.ts'
import type {Selection} from '../explore/IntervalPanel.tsx'
import { chartStatistics, compareObservations, inspectObservation, validPoint } from './chartTools.ts'
import { changeDirection, compactValue, dateLabel, series, suffix, type Card, type Point, type Span } from '../shared/model.ts'

export function InteractiveTrend({card,range,slot,interval,setDates,studyPoints}:Selection&{card:Card,range:Span,slot:HTMLElement|null,studyPoints?:Point[]}) {
  const {tr,zh} = useLanguage()
  const label = (cn:string,en:string)=>zh ? cn : en
  const plotRef = useRef<HTMLDivElement>(null)
  const menu = useRef<HTMLDivElement>(null)
  const menuButton = useRef<HTMLButtonElement>(null)
  const zoomButton = useRef<HTMLButtonElement>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const surface = useRef<HTMLDivElement>(null)
  const menuId = useId()
  const zoomId = useId()
  const [menuOpen,setMenuOpen] = useState(false)
  const [zoomed,setZoomed] = useState(false)
  const [fullscreen,setFullscreen] = useState(false)
  const [fullscreenError,setFullscreenError] = useState(false)
  const [showMean,setShowMean] = useState(false)
  const [showExtrema,setShowExtrema] = useState(false)
  const [comparing,setComparing] = useState(false)
  const [cursor,setCursor] = useState(0)
  const [selected,setSelected] = useState<Point[]>([])
  const [feedback,setFeedback] = useState<'missing'|'same'|'basis'|null>(null)
  useLayoutEffect(()=>{
    if (zoomed && !dialog.current?.open) dialog.current?.showModal()
    else if (!zoomed) zoomButton.current?.focus({preventScroll:true})
  },[zoomed])
  useEffect(()=>{
    if (!menuOpen || zoomed) return
    const closeOutside = (event:PointerEvent)=>{
      if (event.target instanceof Node && !menu.current?.contains(event.target)) setMenuOpen(false)
    }
    document.addEventListener('pointerdown',closeOutside)
    return ()=>document.removeEventListener('pointerdown',closeOutside)
  },[menuOpen,zoomed])
  useEffect(()=>{
    const sync = ()=>setFullscreen(document.fullscreenElement===surface.current && surface.current!==null)
    document.addEventListener('fullscreenchange',sync)
    return ()=>document.removeEventListener('fullscreenchange',sync)
  },[])

  // An applied period supersedes an unfinished pair of clicks.
  useLayoutEffect(()=>{
    if(comparing)stopComparing()
  },[interval.start?.period,interval.end?.period,interval.custom])
  const points = useMemo(()=>series(card,range),[card,range])
  const statistics = interval.stats ?? chartStatistics(card,points)
  const latest = card.latest
  if (!latest) return <Trend card={card} range={range}/>
  const unit = tr(suffix(latest.unit) || latest.unit_display)
  const period = (p:Point)=>tr(dateLabel(p.period,latest.frequency))
  const value = (number:number,display?:string)=>compactValue(number,display)+(suffix(latest.unit) ? unit : ' '+unit)
  const difference = (delta:number)=>{
    const amount=displayAmount(delta,latest.unit,zh,true)
    return amount.number+amount.unit
  }
  const explain = {
    current:label('本期缺测','This period has no observation'),
    absent:label('相邻前期无记录','The preceding period has no record'),
    missing:label('相邻前期缺测','The preceding period has no value'),
    basis:label('缺少可比口径','Comparable series basis unavailable'),
  }
  function readPoint(point:Point) {
    const prior = inspectObservation(card,point)
    const rank=!interval.reason&&intervalRank(interval.points,point)
    const ranking=rank?' · '+(rank.tied?label('并列','Joint '):'')+label('区间第 ','Rank ')+rank.position+'/'+statistics.count:''
    const current = period(point)+' · '+(validPoint(point) ? value(point.value,point.display) : tr('No value'))+ranking
    if (!prior.prior) return {current,previous:explain[prior.reason],change:null}
    const previous = label('前值 ','Previous ')+value(prior.prior.value,prior.record?.prior_value_display ?? prior.prior.display)+' · '+period(prior.prior)
    const change = prior.record ? tr(prior.record.change_display.replace(/^-/,'−')) : difference(deltaValue(point.value!,prior.prior.value))
    return {current,previous,change:label('变化 ','Change ')+change,direction:prior.record?.direction??changeDirection(prior.delta)}
  }
  function clearSelection() {
    setSelected([])
    setFeedback(null)
  }
  function stopComparing() {
    clearSelection()
    setComparing(false)
  }
  function escapeMode() {
    if (comparing) {
      stopComparing()
      return true
    }
    if (!zoomed && menuOpen) {
      setMenuOpen(false)
      menuButton.current?.focus()
      return true
    }
    return false
  }
  function beginComparing() {
    let last = points.findLastIndex(validPoint)
    if (last<0) last=0
    setMenuOpen(false)
    setCursor(last)
    clearSelection()
    setComparing(true)
    plotRef.current?.focus({preventScroll:true})
  }
  function choose(index:number) {
    const point = points[index]
    if (!validPoint(point)) {
      setFeedback('missing')
      return
    }
    setCursor(index)
    if (selected.length!==1) {
      setSelected([point])
      setFeedback(null)
      return
    }
    const result = compareObservations(card, points, selected[0],point)
    if (result.reason) {
      setFeedback(result.reason)
      return
    }
    setSelected([result.start,result.end])
    setFeedback(null)
  }
  const comparison = selected.length===2 ? compareObservations(card,points,selected[0],selected[1]) : null
  const comparisonMessages = {
    missing:label('该期缺测，请选择有效观测','Choose a period with an observation'),
    same:label('两点同一期，请另选一期','Choose a different period'),
    basis:label('两期缺少可比口径','These periods lack a comparable basis'),
  }
  const selectionText = selected.length===0 ? label('选择起点','Choose a start')
    : selected.length===1 ? label('已选起点 ','Start ')+period(selected[0])+' · '+label('选择另一点','Choose another point')
    : label('已选两期','Two periods selected')
  const constant = statistics.min && statistics.min.point.value===statistics.max.point.value
  const extremeText = (entry:NonNullable<typeof statistics.min>)=>value(entry.point.value)+' · '+period(entry.point)
    +(entry.count>1 ? ' · '+label(`${entry.count} 次，标最早一期`,`${entry.count} occurrences, earliest marked`) : '')
  const statisticsPanel = (showMean || showExtrema) && <div className="chartStats" aria-live="polite">
    {statistics.reason==='basis' ? explain.basis : <>
      <span>{label(`${statistics.count} 个有效观测 · ${statistics.gaps} 期缺测`,`${statistics.count} valid · ${statistics.gaps} missing periods`)}</span>
      {statistics.reason==='sample' ? <span>{label('至少需要两个有效观测','At least two observations are required')}</span> : <>
        {constant ? <span className="chartStatExtreme">{showMean && showExtrema ? label('均值、最低与最高 ','Mean, low and high ')
          : showMean ? label('均值 ','Mean ') : label('最低与最高 ','Low and high ')}{extremeText(statistics.min)}</span> : <>
          {showMean && <span className="chartStatMean">{label('算术平均 ','Arithmetic mean ')}{value(statistics.mean)}</span>}
          {showExtrema && <>
            <span className="chartStatExtreme">{label('最低 ','Low ')}{extremeText(statistics.min)}</span>
            <span className="chartStatExtreme">{label('最高 ','High ')}{extremeText(statistics.max)}</span>
          </>}
        </>}
      </>}
    </>}
  </div>
  const comparisonPanel = comparing && <div className="chartCompare" onKeyDown={e=>{
    if (e.key!=='Escape') return
    e.preventDefault()
    e.stopPropagation()
    stopComparing()
    if (!zoomed) menuButton.current?.focus({preventScroll:true})
    else surface.current?.querySelector('button')?.focus({preventScroll:true})
  }}>
    <div className="chartSelection" role="status">
      {feedback ? comparisonMessages[feedback] : comparison && !comparison.reason ? <>
        <span>{label('起点 ','Start ')}{period(comparison.start)} · {value(comparison.start.value,comparison.start.display)}</span>
        <span>{label('终点 ','End ')}{period(comparison.end)} · {value(comparison.end.value,comparison.end.display)}</span>
        <strong data-direction={changeDirection(comparison.delta)}>{label('终点减起点 ','End minus start ')}{difference(deltaValue(comparison.end.value,comparison.start.value))}</strong>
        {comparison.gaps>0 && <span>{label(`跨 ${comparison.gaps} 期缺测，为区间差`,`Interval difference across ${comparison.gaps} missing periods`)}</span>}
      </> : selectionText}
    </div>
    <div className="chartCompareActions">
      <button type="button" aria-label={label('上一期','Previous period')} disabled={cursor<=0} onClick={()=>setCursor(cursor-1)}><ArrowLeft size={14}/></button>
      <button type="button" aria-label={label('下一期','Next period')} disabled={cursor>=points.length-1} onClick={()=>setCursor(cursor+1)}><ArrowRight size={14}/></button>
      <button type="button" onClick={()=>choose(cursor)}>{label('选本期','Select period')}</button>
      {comparison&&!comparison.reason&&<button type="button" className="useDates" onClick={()=>{
        setDates([comparison.start.period,comparison.end.period])
        stopComparing()
        if(zoomed)closeZoom()
        requestAnimationFrame(()=>{
          const target=document.getElementById('interval-heading')
          target?.focus({preventScroll:true})
          target?.scrollIntoView({block:'nearest'})
        })
      }}>{label('应用到区间分析','Apply to period analysis')}</button>}
      {selected.length===2 && <button type="button" onClick={()=>{ const start=points.indexOf(selected[0]);setCursor(start);setSelected([selected[0]]);setFeedback(null) }}>{label('重选终点','Reselect end')}</button>}
      <button type="button" disabled={!selected.length && !feedback} onClick={clearSelection}>{label('清空','Clear')}</button>
      <button type="button" onClick={()=>{stopComparing();if(!zoomed)menuButton.current?.focus()}}>{label('退出比较','End comparison')}</button>
    </div>
  </div>
  const plot = <Trend card={card} range={range} plotRef={plotRef} tools={{
    studyPoints,
    describe:(point)=>{
      const {current,previous,change} = readPoint(point)
      return [current,previous,change].filter(Boolean).join(' · ')
    },
    tip:(point)=>{
      const {current,previous,change,direction} = readPoint(point)
      return <><strong>{current}</strong><span>{previous}</span>{change && <span data-direction={direction}>{change}</span>}</>
    },
    comparison:comparing ? {cursor,move:setCursor,choose} : undefined,
    bounds:interval.custom&&!comparing?[interval.start,interval.end]:undefined,
    direction:changeDirection(comparing?comparison?.delta:interval.custom?interval.delta:null),
    mean:showMean ? statistics.mean : undefined,
    extrema:showExtrema && statistics.min ? (constant ? [statistics.min.point] : [statistics.min.point,statistics.max.point]) : [],
    selected,
    onEscape:escapeMode,
  }}/>
  function closeZoom() {
    if (document.fullscreenElement && document.fullscreenElement===surface.current) void document.exitFullscreen().catch(()=>{})
    dialog.current?.close()
    setFullscreen(false)
    setFullscreenError(false)
    setZoomed(false)
  }
  async function toggleFullscreen() {
    try {
      if (fullscreen) await document.exitFullscreen()
      else await surface.current?.requestFullscreen()
      setFullscreenError(false)
    } catch {
      setFullscreenError(true)
    }
  }
  const entry = <div className="chartToolEntry" ref={menu} onBlur={e=>{
    if(!zoomed && e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setMenuOpen(false)
  }} onKeyDown={e=>{
    if (e.key==='Escape' && menuOpen && !zoomed) {
      e.stopPropagation()
      setMenuOpen(false)
      menuButton.current?.focus()
    }
  }}>
    <button type="button" className="chartToolTrigger" ref={menuButton} aria-controls={menuOpen&&!zoomed?menuId:undefined} aria-expanded={menuOpen&&!zoomed}
      aria-label={label('图表工具','Chart tools')} title={label('图表工具','Chart tools')} onClick={()=>setMenuOpen(!menuOpen)}>
      <SlidersHorizontal size={14} aria-hidden="true"/><span>{label('工具','Tools')}</span>
    </button>
    {menuOpen && !zoomed && <div className="chartToolPanel" id={menuId} aria-label={label('图表工具','Chart tools')} role="group">
      <button type="button" ref={zoomButton} aria-haspopup="dialog" onClick={()=>setZoomed(true)}><Expand size={15} aria-hidden="true"/>{label('放大图表','Expand chart')}</button>
      <button type="button" aria-pressed={showMean} disabled={statistics.reason==='basis'} onClick={()=>setShowMean(!showMean)}>{label('区间均值','Range mean')}</button>
      <button type="button" aria-pressed={showExtrema} disabled={statistics.reason==='basis'} onClick={()=>setShowExtrema(!showExtrema)}>{label('区间极值','Range extrema')}</button>
      {statistics.reason==='basis' && <small>{explain.basis}</small>}
      <button type="button" aria-pressed={comparing} disabled={statistics.reason==='basis'||!points.some(validPoint)} onClick={()=>{
        if (comparing) stopComparing()
        else beginComparing()
      }}><ChartNoAxesCombined size={15} aria-hidden="true"/>{label('两点比较','Compare two points')}</button>
    </div>}
  </div>
  return <>
    {slot && createPortal(<>
      {statistics.min&&!comparing&&<button type="button" className="pickRange" onClick={beginComparing}>
        <ChartNoAxesCombined size={14}/>{label('图上选两期','Pick dates')}
      </button>}
      {entry}
    </>,slot)}
    {!zoomed && <>{plot}{statisticsPanel}{comparisonPanel}</>}
    {zoomed && <>
      <div className="plot chartZoomPlaceholder" aria-hidden="true"/>
      <dialog className="chartZoomDialog" ref={dialog} aria-labelledby={zoomId} onCancel={e=>{
        e.preventDefault()
        if (document.fullscreenElement && document.fullscreenElement===surface.current) void document.exitFullscreen().catch(()=>{})
        else if (!escapeMode()) closeZoom()
      }}>
        <div className="chartZoomSurface" ref={surface}>
          <div className="chartZoomBar">
            <div><h2 id={zoomId}>{tr(card.title)}</h2><small>{tr(range)} · {unit}</small></div>
            <div className="chartZoomActions">
              <button type="button" onClick={toggleFullscreen}>
                {fullscreen ? <Minimize size={16} aria-hidden="true"/> : <Maximize size={16} aria-hidden="true"/>}
                {fullscreen ? label('退出全屏','Exit full screen') : label('全屏','Full screen')}
              </button>
              <button type="button" onClick={closeZoom}><X size={16} aria-hidden="true"/>{label('关闭','Close')}</button>
            </div>
          </div>
          {fullscreenError && <span className="chartFullscreenStatus" role="status">{label('全屏不可用，继续在页内查看','Full screen unavailable. Expanded view is open.')}</span>}
          {plot}{statisticsPanel}{comparisonPanel}
        </div>
      </dialog>
    </>}
  </>
}
