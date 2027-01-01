import type { ChangeEventHandler } from 'react'
import { ChevronDown } from 'lucide-react'
import { useLanguage } from '../shared/Language.tsx'
import { Flag, EconomyOption } from '../shared/Flag.tsx'
import { metricOrder, orderedCards } from '../explore/metricIndex.ts'
import { metrics, type Economy } from '../shared/model.ts'

type Choice={value:string,label:string}
export function useMeasureChoices(economy?:Economy):Choice[]{
  const {tr}=useLanguage()
  const available=orderedCards(economy?.cards??[]).filter(c=>c.latest).map(c=>c.indicator_id)
  // Keep the full catalogue selectable for cross-country setups and restored links.
  return [...new Set([...available,...metricOrder])].map(value=>({
    value,label:tr(metrics[value].label)+(economy&&!available.includes(value)?' · '+tr('No data'):''),
  }))
}
function options(choices:Choice[]){
  return choices.map(({value,label})=><option value={value} key={value}>{label}</option>)
}
export function MeasureOptions({economy}:{economy?:Economy}){
  return options(useMeasureChoices(economy))
}

// The native picker covers the row. Its visible value can wrap without a tooltip.
export function PlanChoice({id,label,value,choices,onChange,flag}:{
  id:string,label:string,value:string,choices:Choice[],onChange:ChangeEventHandler<HTMLSelectElement>,flag?:string
}){
  return <label className="lineField">
    <span>{label}</span>
    <b aria-hidden="true">{flag&&<Flag iso={flag}/>}{choices.find(c=>c.value===value)?.label??'—'}</b>
    <ChevronDown size={14} aria-hidden="true"/>
    <select id={id} value={value} onChange={onChange}>
      {flag?choices.map(c=><EconomyOption key={c.value} iso={c.value} name={c.label}/>):options(choices)}
    </select>
  </label>
}
