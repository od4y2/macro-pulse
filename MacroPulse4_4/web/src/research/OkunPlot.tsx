import { useId } from 'react'
import { Crosshair, usePlotWindow } from '../charts/PlotWindow.tsx'
import type { Okun } from './okun.ts'
import { researchNumber } from './researchFormat.ts'

type Row = Okun['rows'][number]
const bounds = {left:82,right:432,top:22,bottom:182}
const ticks = (min:number,max:number) => min===max?[min]:[min,min+(max-min)/2,max]
const position = (value:number,min:number,max:number,from:number,to:number) =>
  min===max?(from+to)/2:from+(value-min)/(max-min)*(to-from)

function describe(row:Row,zh:boolean){
  const {year,g,u,previous,change}=row
  const growth=researchNumber(g,4)+'%'
  const prior=researchNumber(previous,4)+'%'
  const current=researchNumber(u,4)+'%'
  const diff=researchNumber(change,4)
  return zh
    ? `${year} 年实际 GDP 增速 ${growth}。失业率从 ${year-1} 年的 ${prior} 变为 ${year} 年的 ${current}，年度变化 ${diff} 个百分点。`
    : `Real GDP growth in ${year} was ${growth}. Unemployment moved from ${prior} in ${year-1} to ${current} in ${year}, an annual change of ${diff} percentage points.`
}

export function OkunPlot({rows,zh}:{rows:Okun['rows'],zh:boolean}){
  const id=useId()
  const plot=usePlotWindow(rows.length)
  const ws=rows.map(row=>row.g),hs=rows.map(row=>row.change)
  const xMin=Math.min(...ws),xMax=Math.max(...ws),yMin=Math.min(...hs),yMax=Math.max(...hs)
  const {left,right,top,bottom}=bounds
  const x=(v:number)=>position(v,xMin,xMax,left,right)
  const y=(v:number)=>position(v,yMin,yMax,bottom,top)
  const current=rows[plot.cursor]
  const rowId=(year:number)=>id+'-'+year
  const caption=zh?'失业率年度变化（百分点）':'Annual change in unemployment (pp)'
  const title=zh?'同期观测散点图':'Scatter plot of matched annual observations'
  const table=zh?'配对年份原值与变化':'Matched annual input values and changes'
  return <>
    <figure className="okunPlot">
      <figcaption><h4>{title}</h4></figcaption>
      <p className="okunNote">{caption}</p>
      <svg {...plot.slider(title,describe(current,zh),i=>x(rows[i].g),i=>y(rows[i].change))} viewBox="0 0 464 212">
        {ticks(yMin,yMax).map(v=><g key={v}>
          <line x1={left} x2={right} y1={y(v)} y2={y(v)}/>
          <text x={left-7} y={y(v)+4} textAnchor="end">{researchNumber(v)}</text>
        </g>)}
        <line x1={left} x2={right} y1={bottom} y2={bottom}/>
        {ticks(xMin,xMax).map(v=><text key={v} x={x(v)} y={bottom+22} textAnchor="middle">{researchNumber(v)}</text>)}
        <Crosshair x={x(current.g)} y={y(current.change)} {...bounds}/>
        {rows.map(row=><circle key={row.year} cx={x(row.g)} cy={y(row.change)} r={4.5} className="okunDot"/>)}
        <circle cx={x(current.g)} cy={y(current.change)} r={7} className="okunSelectedDot"/>
      </svg>
      <p className="okunAxis okunNote">{zh?'实际 GDP 增速 (%)':'Real GDP growth (%)'}</p>
      <p className="okunNote">{zh?'触碰、悬停或使用方向键查看各年。':'Tap, hover, or use the arrow keys to inspect a year.'}</p>
      <p className="okunPoint" aria-live="polite">{describe(current,zh)}</p>
      <a href={'#'+rowId(current.year)} onClick={event=>{
        event.preventDefault()
        const target=document.getElementById(rowId(current.year))
        target?.focus({preventScroll:true})
        target?.scrollIntoView({block:'center',inline:'nearest'})
      }}>{zh?`核对 ${current.year} 年的数据行`:`Check the ${current.year} data row`}</a>
    </figure>
    <h4 id={id}>{table}</h4>
    <div className="labTable okunTable" tabIndex={0} role="region" aria-labelledby={id}>
      <table>
        <thead><tr>
          <th scope="col">{zh?'年份':'Year'}</th>
          <th scope="col">{zh?'当年实际 GDP 增速 (%)':'Real GDP growth (%)'}</th>
          <th scope="col">{zh?'上年失业率 (%)':'Prior-year unemployment (%)'}</th>
          <th scope="col">{zh?'当年失业率 (%)':'Same-year unemployment (%)'}</th>
          <th scope="col">{zh?'失业率变化（百分点）':'Change in unemployment (pp)'}</th>
          <th scope="col">{zh?'上年实际 GDP 增速 (%)':'Prior-year real GDP growth (%)'}</th>
        </tr></thead>
        <tbody>{rows.map(({year,g,previous,u,change,lag})=><tr key={year} id={rowId(year)} tabIndex={-1}>
          <th scope="row">{year}</th><td>{g}</td><td>{previous}</td><td>{u}</td>
          <td>{researchNumber(change,6)}</td><td>{lag??'—'}</td>
        </tr>)}</tbody>
      </table>
    </div>
  </>
}
