import {useId} from 'react'
import type {Labor, LaborInput} from './judgment.ts'
import {useLanguage} from './Language.tsx'
import './laborFigure.css'

const firstYear=2011
const lastYear=2025
const startX=18
const endX=82

function scale(a:number,b:number) {
  const low=Math.min(a,b), high=Math.max(a,b)
  const span=high-low || Math.max(Math.abs(high)*.08,.02)
  const interval=10**Math.floor(Math.log10(span/2))
  const step=([1,2,2.5,5,10].find(n=>n*interval>=span/2)??10)*interval
  const min=Math.max(0,Math.floor((low-span*.18)/step)*step)
  const max=Math.min(100,Math.ceil((high+span*.18)/step)*step)
  return {min,max,step}
}

function format(value:number,digits:number) {
  if(value!==0 && Math.abs(value)<10**-digits)return value.toPrecision(3)
  return new Intl.NumberFormat('en',{maximumFractionDigits:digits}).format(value)
}

function Band({label,kind,earlier,later,change,zh}:{
  label:string,kind:'headline'|'youth',earlier:LaborInput,later:LaborInput,change:number,zh:boolean
}) {
  const {min,max,step}=scale(earlier.value,later.value)
  const y=(value:number)=>100*(max-value)/(max-min)
  const ends=[{point:earlier,x:startX},{point:later,x:endX}]
  const ticks=[max,(min+max)/2,min]
  const sign=change>0?'+':change<0?'−':''
  const arrow=change>0?'↑':change<0?'↓':'→'
  const delta=sign+format(Math.abs(change),3)
  const decimals=change===0?3:Math.min(6,Math.max(3,Math.ceil(-Math.log10(Math.abs(change)))+1))
  const scaleDecimals=Math.min(6,Math.max(2,Math.ceil(-Math.log10(step))+1))
  const desc=ends.map(({point})=>point.period.slice(0,4)+' '+format(point.value,decimals)+'%').join(' · ')
  return <div className="laborFigureBand" data-series={kind}>
    <div className="laborFigureBandLabel">
      <span className="laborFigureSeries">{label}</span>
      <span className="laborFigureChange"><b aria-hidden="true">{arrow}</b> {delta} <small>{zh?'百分点':'pp'}</small></span>
    </div>
    <div className="laborFigureTrack" role="img" aria-label={desc+' · '+(zh?'刻度':'Scale')+' '+format(min,scaleDecimals)+'–'+format(max,scaleDecimals)+'%'}>
      <div className="laborFigureGraph" aria-hidden="true">
        {ticks.map((value,index)=><div key={index} className="laborFigureTick" style={{top:y(value)+'%'}}>
          <span>{format(value,scaleDecimals)}</span>
        </div>)}
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="laborFigureLine">
          <line x1={startX} y1={y(earlier.value)} x2={endX} y2={y(later.value)} vectorEffect="non-scaling-stroke"/>
        </svg>
        {ends.map(({point,x})=>{
          const position=y(point.value)
          return <span key={x} className="laborFigurePoint" style={{left:x+'%',top:position+'%'}}>
            <span className="laborFigureValue" data-below={position<28}>{format(point.value,decimals)}<small>%</small></span>
          </span>
        })}
      </div>
    </div>
  </div>
}

export function LaborFigure({data,year,choose,loading,partial=false}:{
  data:Labor|null,loading:boolean,year:number,choose?:(year:number)=>void,partial?:boolean
}) {
  const {zh}=useLanguage()
  const inputId=useId()
  const [lastHeadline,thisHeadline,lastYouth,thisYouth]=data?.inputs??[]
  const readable=(point:LaborInput|undefined)=>!!point &&
    typeof point.period==='string' && Number.isFinite(point.value) && point.value>=0 && point.value<=100
  const headlineReady=data&&readable(lastHeadline) && readable(thisHeadline) &&
    lastHeadline.indicator_id==='unemployment_rate' && thisHeadline.indicator_id==='unemployment_rate' &&
    !data.issues.some(issue=>issue.indicator_id==='unemployment_rate')
  const valid=partial?headlineReady:headlineReady && !data.issues.length &&
    data.inputs.length===4 && readable(lastYouth) && readable(thisYouth)
  const from=valid?lastHeadline.period.slice(0,4):String(year-1)
  const to=valid?thisHeadline.period.slice(0,4):String(year)
  return <div className="laborFigureFrame"><figure className="laborFigure">
    <figcaption className="laborFigureCaption">
      <div>
        <span className="laborFigureCaptionLabel">{zh?'观测期':'Observation period'}</span>
        <span className="laborFigureYears">{from} <b aria-hidden="true">→</b> {to}</span>
      </div>
      <span className="laborFigureScaleNote">{zh?'失业率（%）':'Unemployment (%)'}{!partial&&(zh?' · 各自刻度':' · Separate scales')}</span>
    </figcaption>
    {valid&&data?<div className="laborFigureBands">
      <Band label={zh?'总体失业率':'Headline unemployment'} kind="headline" earlier={lastHeadline} later={thisHeadline} change={data.changes.headline} zh={zh}/>
      {partial?<div className="laborFigureBand" data-series="youth">
        <div className="laborFigureBandLabel">
          <span className="laborFigureSeries">{zh?'青年失业率':'Youth unemployment'}</span>
        </div>
        <div className="laborFigureTrack">
          <div className="laborFigureGraph laborFigureReserved">
            <span>{zh?'待读取':'Awaiting reveal'}</span>
          </div>
        </div>
      </div>:<Band label={zh?'青年失业率':'Youth unemployment'} kind="youth" earlier={lastYouth} later={thisYouth} change={data.changes.youth} zh={zh}/>}
    </div>:<p className="laborFigureUnavailable" role="status">{loading?(zh?'正在核对四个年值…':'Checking the four observations…'):zh?'该观测期缺少可比较的读数。':'Comparable readings are unavailable for this period.'}</p>}
    {choose&&<div className="laborFigureControl">
      <div className="laborFigureControlLabel">
        <label htmlFor={inputId}>{zh?'选择结束年份':'Choose end year'}</label>
        <output htmlFor={inputId}>{year-1} <span aria-hidden="true">→</span> {year}</output>
      </div>
      <input className="laborFigureRange" type="range" id={inputId}
        min={firstYear} max={lastYear} step={1} value={year}
        aria-valuetext={zh?year-1+' 至 '+year+' 年':String(year-1)+' to '+year}
        onChange={event=>choose(event.currentTarget.valueAsNumber)}/>
      <div className="laborFigureRangeLabels" aria-hidden="true"><span>{firstYear}</span><span>{lastYear}</span></div>
    </div>}
  </figure></div>
}
