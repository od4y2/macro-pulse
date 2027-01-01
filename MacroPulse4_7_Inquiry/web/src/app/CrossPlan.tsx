import {GoalPicker} from '../research/GoalPicker.tsx'
import {asShared,sharedCount,sharedLabel,latestShared,passQuestion,type Objective} from '../research/annualQuestion.ts'
import { useState } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import { metrics, type Snapshot, type Metric } from '../shared/model.ts'
import { canCompareYears, guideHref, validYear } from '../research/guideRoute.ts'
import { comparisonOffer } from '../research/studyLinks.ts'
import type { Draft } from '../research/studyPlan.ts'

export type Cross=Extract<Draft,{topic:'economies'}>

export function CrossPlan({initial,snapshot,lab=false,question}:{question?:string,initial:Omit<Cross,'metric'>&{metric:Metric|''},snapshot:Snapshot,lab?:boolean}){
  const {tr,zh}=useLanguage()
  const {economies}=snapshot
  const [country,left]=useState(initial.country),[peer,right]=useState(initial.peer)
  const [metric,measure]=useState(initial.metric)
  const [from,begin]=useState(initial.period?.from??''),[through,end]=useState(initial.period?.through??'')
  const asOf=Number(snapshot.retrieved.slice(0,4))
  const card=(iso:string)=>economies.find(e=>e.iso===iso)?.cards.find(c=>c.indicator_id===metric)?.latest
  const x=card(country),y=card(peer)
  const [intent,setGoal]=useState<Objective|undefined>(initial.intent)
  const issue=!country||!peer?(zh?'请选择另一国':'Choose the other economy'):
    !metric?(zh?'要比较哪个年度指标？':'Which annual measure?'):
    !intent?(zh?'请选择比较目标':'Choose the comparison goal'):
    country===peer?(zh?'请选择两个不同经济体':'Choose different economies'):
    !x||!y||x.unit!==y.unit||x.frequency!=='annual'||y.frequency!=='annual'?(zh?'需要口径一致的年度数据':'Choose matching annual series'):
    (from||through)&&(!validYear(from)||Number(from)>asOf||through&&(!validYear(through)||through<from||Number(through)>asOf))?
      (zh?'请核对起止年和批次年份':'Check dates against batch year'):''
  const [match,chooseMatch]=useState(initial.timeMode==='matched')
  const same=(country===initial.country&&peer===initial.peer||peer===initial.country&&country===initial.peer)&&metric===initial.metric&&from===initial.period?.from&&through===initial.period?.through
  const count=sharedCount(initial,{from,through})
  const members=same&&initial.members?initial.members:latestShared(snapshot,[country,peer],metric,count)
  const matched=match&&members.length>0
  const continuation=same&&intent===initial.intent?initial.ten:undefined
  const plan:Cross={topic:'economies',country,peer,metric:metric as Metric,
    ...(matched?asShared({intent,ten:continuation},members,count):from?{intent,timeMode:from===initial.period?.from&&through===initial.period.through&&initial.timeMode==='calendar'?'calendar':'fixed'}:{intent}),
    ...(!matched&&continuation&&initial.timeMode==='calendar'?{ten:continuation,requested:5}:{}),
    period:matched?{from:members[0],through:members.at(-1)}:from?{from,through:through||String(asOf)}:undefined}
  const options=economies.map(e=><option key={e.iso} value={e.iso}>{tr(e.name)}</option>)
  const choose=<option disabled value="">{zh?'请选择':'Choose'}</option>
  return <section className="cmdPlan" aria-label={zh?'核对比较条件':'Review comparison'}>
    <strong>{zh?'比较方案 · 待确认':'Comparison · Review settings'}</strong>
    <div>
      <label>{zh?'经济体':'Economy'}<select value={country} onChange={e=>left(e.target.value)}>{!country&&choose}{options}</select></label>
      <label>{zh?'对照':'Peer'}<select value={peer} onChange={e=>right(e.target.value)}>{!peer&&choose}{options}</select></label>
      <label>{zh?'年度指标':'Annual measure'}<select value={metric} onChange={e=>measure(e.target.value as Metric)}>
        {!metric&&choose}{Object.keys(metrics).filter(k=>lab?canCompareYears(k):k===metric||economies.some(e=>e.cards.some(c=>c.indicator_id===k&&c.latest?.frequency==='annual'))).map(k=>
          <option key={k} value={k}>{tr(metrics[k as Metric].label)}</option>)}
      </select></label>
      <label>{zh?'起年':'From'}<input type="number" value={from} onChange={e=>{chooseMatch(false);begin(e.target.value)}} placeholder={zh?'全部':'All'}/></label>
      <label>{zh?'末年':'Through'}<input type="number" value={through} onChange={e=>{chooseMatch(false);end(e.target.value)}} placeholder={String(asOf)}/></label>
    </div>
    <div><GoalPicker value={intent} change={setGoal}/>
      <button type="button" style={{width:'auto',alignSelf:'end'}} onClick={()=>{left(peer);right(country)}}>{zh?'交换顺序':'Swap order'} ⇄</button></div>
    {plan.ten&&<strong>{zh?'五年对照 · 可恢复原十年':'Five-year trial · original ten years retained'}</strong>}
    {intent==='mean'&&<small>{zh?'只取两国都有数据的年份，各年等权。':'Equal weights for years with both readings.'}</small>}
    {!!members.length&&<label><input type="checkbox" checked={matched} onChange={e=>chooseMatch(e.currentTarget.checked)}/>
      {sharedLabel(zh,count,members.length)}{matched&&' · '+members.join(', ')}</label>}
    {issue?<span role="alert">{issue}</span>:<>
      <small>{[...new Set([x?.source.code,y?.source.code])].join(' / ')} · {tr(x!.unit_display)} · {zh?'仅比较共同期':'Shared periods only'}</small>
      <div>
        {canCompareYears(metric)&&<a href={guideHref(plan)} onClick={()=>passQuestion(guideHref(plan),question)}>{zh?'确认并研究':'Confirm and analyze'} →</a>}
        {!lab&&<a className="runPlan" onClick={()=>passQuestion(comparisonOffer(plan,asOf).href,question)} href={comparisonOffer(plan,asOf).href}>{zh?'打开跨国比较图':'Open comparison chart'} ↗</a>}
      </div>
    </>}
  </section>
}
