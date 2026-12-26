import {useState} from 'react'
import {useQuery} from '../shared/api.ts'
import {useLanguage} from '../shared/Language.tsx'
import {JudgmentButton} from './JudgmentCard.tsx'
import {label} from './judgment.ts'
import {dailyHref,type Issue} from '../daily/dailyModel.ts'
import {curveReplay,curveRows,verdicts} from './curveReplay.ts'

function Review({issue}:{issue:Issue}){
  const {zh}=useLanguage()
  const rows=curveRows(issue)
  const [start,from]=useState(rows.at(-1)?.start??'')
  const [end,to]=useState(rows.at(-1)?.day??'')
  const [widen,choose]=useState(true)
  if(rows.length<2)return <p role="status">{zh?'无法比较。原刊缺少可核验的同日长短端数据或版本。':
    'Cannot compare. The edition lacks verified same-day yield pairs or versions.'}</p>
  const reading=curveReplay(issue,start,end,widen)
  const options=rows.map(r=><option key={r.day}>{r.day}</option>)
  return <>
    <p>{zh?'只检验所选命题。方向相符为支持，相反为削弱，利差持平则未改变。个人判断由你决定。':
      'Matching direction supports the selected claim, the opposite weakens it and a flat spread leaves it unchanged. Your judgment stays yours.'}</p>
    <div className="jRow">
      <label>{zh?'起日':'Start'}<select value={start} onChange={e=>from(e.target.value)}>{options}</select></label>
      <label>{zh?'止日':'End'}<select value={end} onChange={e=>to(e.target.value)}>{options}</select></label>
      <label>{zh?'10 年期减 2 年期':'10Y minus 2Y'}<select value={widen?'widen':'narrow'} onChange={e=>choose(e.target.value==='widen')}>
        <option value="widen">{zh?'利差扩大':'Spread widened'}</option><option value="narrow">{zh?'利差收窄':'Spread narrowed'}</option>
      </select></label>
    </div>
    {reading?<div className="jReceipt">
      <div role="status"><b>{label(verdicts[reading.verdict],zh)} · {label(reading.packet.target,zh)}</b>
        <p>{label(reading.packet.facts.K1,zh)}</p></div>
      <div className="curveContributions" role="group" aria-label={zh?'利差变动分解':'Contributions to the spread change'}>
        <strong>{reading.a.day} → {reading.b.day} · {zh?'基点':'bp'}</strong>
        {[reading.long,reading.short].map((value,i)=>{
          const width=50*Math.abs(value)/Math.max(1,Math.abs(reading.long),Math.abs(reading.short))
          return <div className="curvePart" key={i}>
            <span>{i?(zh?'减 2 年期变动':'Minus 2Y change'):(zh?'10 年期变动':'10Y change')}</span>
            <span className="curveAxis" aria-hidden="true"><i style={{left:(value<0?50-width:50)+'%',width:width+'%'}}/></span>
            <b>{value>0?'+':''}{value}</b>
          </div>
        })}
      </div>
      <p>{zh?'利差变动（基点）= 100 ×（10 年期变动 − 2 年期变动），收益率以百分数计。':
        'Spread change (bp) = 100 × (10Y change − 2Y change), using yields in percent.'}</p>
      {[reading.a,reading.b].map((r,i)=><a key={r.id} href={dailyHref(issue.edition,'entry',r.id)}>
        {label(reading.packet.facts['E'+(i+1)],zh)}</a>)}
      <small>{label(reading.packet.use,zh)} {zh?'共同观测日':'Common dates'} · {rows.length}</small>
      <small>{zh?'原刊截止':'Edition cutoff'} · {issue.cutoff}</small>
      <JudgmentButton key={reading.packet.packet_id} packet={reading.packet}/>
    </div>:<p role="status">{zh?'无法比较。请选择早于止日的起日。':'Cannot compare. Select an earlier start date.'}</p>}
  </>
}

export function CurveReplay(){
  const {zh}=useLanguage()
  const [open,toggle]=useState(false)
  const {data,error,loading}=useQuery<Issue>(open?'/api/daily':null,'')
  return <details className="jPanel jCurve" onToggle={e=>toggle(e.currentTarget.open)}>
    <summary>{zh?'历史复盘 · 美国国债利差由哪一端推动？':'Historical review · Which end moved the US Treasury spread?'}</summary>
    {loading?<p role="status">{zh?'读取原刊…':'Reading edition…'}</p>:error?
      <p role="alert">{zh?'无法比较。请检查原刊服务，收起后重新打开。':'Cannot compare. Check the edition service, then close and reopen.'}</p>:
      data&&<Review key={data.edition} issue={data}/>}
  </details>
}
