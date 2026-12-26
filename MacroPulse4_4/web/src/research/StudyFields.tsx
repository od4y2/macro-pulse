import { EconomyOption } from '../shared/Flag.tsx'
import { useEffect, useRef } from 'react'
import { useLanguage } from '../shared/Language.tsx'
import type { Snapshot } from '../shared/model.ts'

export function pairWindowHint(plan:Record<string,string>,zh:boolean){
  if(plan.mode==='cross_section')return ''
  const prior=Number(plan.lag)>0||[plan.tx,plan.ty].some(t=>t==='pp_change'||t==='yoy')
  return prior?
    (zh?'按变换后的 Y 日期筛选。差分、同比或滞后可使用起点前的观测，缺少基期时不补齐。':
      'Dates apply to transformed Y. Changes and lags can use earlier observations. Missing bases stay missing.'):
    (zh?'按 Y 日期筛选，留空使用所有可用期间。':'Filter by Y dates. Leave blank for all available periods.')
}

export function Country({snapshot,value,select,allowEmpty=true,label}:{snapshot:Snapshot,value:string,select:(v:string)=>void,allowEmpty?:boolean,label?:string}){
  const {tr,zh}=useLanguage()
  return <label>{label??tr('Economy')}
    <select required value={value} onChange={e=>select(e.target.value)}>
      {allowEmpty&&<option value="">{zh?'请选择经济体':'Choose an economy'}</option>}
      {snapshot.economies.map(e=><EconomyOption key={e.iso} iso={e.iso} name={tr(e.name)} withCode/>)}
    </select>
  </label>
}

export function useRevealResult(ready:boolean,block:ScrollLogicalPosition='nearest'){
  const ref=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    if(ready)ref.current?.scrollIntoView({block})
  },[ready,block])
  return ref
}

// Move keyboard focus along with the viewport, without changing the study URL.
export function visitSection(id:string){
  const target=document.getElementById(id)
  target?.focus({preventScroll:true})
  if(id==='study-next'&&target?.closest('.studyFront')&&window.innerWidth>900)window.scrollTo(0,0)
  else target?.scrollIntoView({block:'start'})
}
