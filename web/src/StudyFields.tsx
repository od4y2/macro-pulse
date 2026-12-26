import { EconomyOption } from './Flag.tsx'
import {useEffect, useRef} from 'react'
import {useLanguage} from './Language.tsx'
import type {Snapshot} from './model.ts'

export function Country({snapshot,value,select,allowEmpty=true}:{snapshot:Snapshot,value:string,select:(v:string)=>void,allowEmpty?:boolean}){
  const {tr,zh}=useLanguage()
  return <label>{tr('Economy')}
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
