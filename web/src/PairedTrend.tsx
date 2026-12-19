import {useLayoutEffect, useRef, useState} from 'react'
import {useLanguage} from './Language.tsx'
import {compactValue,scale} from './model.ts'
import type {Study} from './Research.tsx'

// Two annual percentage series on one scale. Only matched observations are
// plotted. Position by calendar year and break both lines across missing years.
export function PairedTrend({rows,labels,unit}:{
  rows:Study['points'],labels:string[],unit:string
}){
  const {zh}=useLanguage()
  const box=useRef<HTMLDivElement>(null)
  const [width,resize]=useState(0)
  const [cursor,setCursor]=useState(rows.length-1)
  useLayoutEffect(()=>{
    const observer=new ResizeObserver(([entry])=>resize(entry.contentRect.width))
    observer.observe(box.current!)
    return ()=>observer.disconnect()
  },[])
  const years=rows.map(p=>Number(p.y_period.slice(0,4)))
  const first=years[0],last=years[years.length-1]
  const {min,max,ticks}=scale(rows.flatMap(p=>[{value:p.x_value},{value:p.y_value}]))
  const height=width>550?254:206, bottom=height-27,top=12
  const tick=(value:number)=>compactValue(value,String(+value.toPrecision(5)))
  const left=Math.max(...ticks.map(v=>tick(v).length))*7+15,right=width-19
  const x=(year:number)=>last===first?(left+right)/2:left+(right-left)*(year-first)/(last-first)
  const y=(value:number)=>bottom-(bottom-top)*(value-min)/(max-min)
  const step=Math.max(1,Math.ceil((last-first)/Math.max(1,Math.floor((right-left)/75))))
  const yearLabels=[first]
  for(let t=first+step;t<last && x(last)-x(t)>44;t+=step)yearLabels.push(t)
  if(last>first)yearLabels.push(last)
  function point(clientX:number){
    const target=clientX-box.current!.getBoundingClientRect().left
    setCursor(years.reduce((best,year,i)=>Math.abs(x(year)-target)<Math.abs(x(years[best])-target)?i:best,0))
  }
  const fields=['x_value','y_value'] as const
  return <div className="pairedTrend" ref={box}>
    <div className="pairLegend">
      <select aria-label={zh?'查看共同年份':'Inspect shared year'} value={cursor} onChange={e=>setCursor(+e.target.value)}>
        {years.map((year,i)=><option key={year} value={i}>{year}</option>)}
      </select>
      {fields.map((field,i)=><span key={field} className={i?'y':'x'}>
        {labels[i]} <strong>{compactValue(rows[cursor][field])}{unit}</strong>
      </span>)}
    </div>
    {width>90 && <svg role="slider" aria-label={zh?'同期趋势，按左右键查看各年数值':'Shared years. Use arrow keys to inspect values.'}
      tabIndex={0} aria-valuemin={first} aria-valuemax={last} aria-valuenow={years[cursor]}
      aria-valuetext={[years[cursor],...fields.map((k,i)=>labels[i]+' '+compactValue(rows[cursor][k])+unit)].join(' · ')}
      width="100%" height={height} viewBox={'0 0 '+width+' '+height}
      onPointerDown={e=>point(e.clientX)} onPointerMove={e=>point(e.clientX)}
      onKeyDown={e=>{
        const next:Record<string,number>={ArrowLeft:cursor-1,ArrowRight:cursor+1,Home:0,End:years.length-1}
        if(Object.hasOwn(next,e.key)){e.preventDefault();setCursor(Math.min(years.length-1,Math.max(0,next[e.key])))}
      }}>
      {ticks.map(t=><g key={t}>
        <line x1={left} y1={y(t)} x2={right} y2={y(t)} stroke={t===0?'var(--muted)':'var(--border)'} strokeDasharray={t===0?'':'3 3'}/>
        <text textAnchor="end" x={left-9} y={y(t)+4}>{tick(t)}</text>
      </g>)}
      {yearLabels.map(t=><text key={t} x={x(t)} y={bottom+20} textAnchor="middle">{t}</text>)}
      <line x1={x(years[cursor])} x2={x(years[cursor])} y1={top} y2={bottom} stroke="var(--muted)" strokeDasharray="4 4"/>
      {fields.map((k,i)=><g key={k} className={i?'y':'x'}>
        <path fill="none" stroke="currentColor" strokeWidth={2.4} strokeLinejoin="round" strokeDasharray={i?'7 3':undefined}
          d={rows.map((p,j)=>(years[j]===years[j-1]+1?'L':'M')+x(years[j])+' '+y(p[k])).join(' ')}/>
        {rows.map((p,j)=><circle key={years[j]} cx={x(years[j])} cy={y(p[k])} r={j===cursor?5:2.3}
          fill="currentColor" stroke={j===cursor?'var(--surface)':'none'} strokeWidth={2}/>)}
      </g>)}
    </svg>}
  </div>
}
