import { lazy, Suspense, useState } from 'react'
import { type Snapshot } from '../shared/model.ts'
import type { CsvFlow } from './labTabs.ts'

export function Inventory({snapshot,country,zh}:{snapshot:Snapshot,country:string,zh:boolean}){
  const [opened,set]=useState(false)
  return <details className="mpNotes" onToggle={e=>{if(e.currentTarget.open)set(true)}}>
    <summary>{zh?'宏观覆盖与历史截止日':'Coverage and historical cutoff'}</summary>
    {opened&&<Suspense fallback="…"><Coverage country={country} snapshot={snapshot}/></Suspense>}
  </details>
}
const Personal=lazy(()=>import('./Personal.tsx'))
const Coverage=lazy(()=>import('./Personal.tsx').then(m=>({default:m.Coverage})))
export function LocalTools({snapshot,country,zh,flow}:{snapshot:Snapshot,country:string,zh:boolean,flow:CsvFlow}){
  return <Suspense fallback={flow.tab==='ask'&&<p role="status">{zh?'加载中…':'Loading…'}</p>}>
    <Personal snapshot={snapshot} country={country} flow={flow}><Inventory country={country} snapshot={snapshot} zh={zh}/></Personal>
  </Suspense>
}
