import { goalNames,objectives,type Objective } from './annualQuestion.ts'
import { useLanguage } from '../shared/Language.tsx'

export function GoalPicker({value,change}:{value?:Objective,change:(v:Objective)=>void}){
  const {zh}=useLanguage()
  return <label className="goalPicker">{zh?'比较目标':'Compare by'}
    <select value={value??''} onChange={e=>change(e.currentTarget.value as Objective)}>
      {!value&&<option value="" disabled>{zh?'最近动态':'Latest developments'}</option>}
      {goalNames(zh).map((text,i)=><option key={text} value={objectives[i]}>{text}</option>)}
    </select>
  </label>
}
