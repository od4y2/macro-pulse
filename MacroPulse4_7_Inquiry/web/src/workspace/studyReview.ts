import type { CrossProof } from './crossEvidence.ts'
import type { Snapshot } from '../shared/model.ts'
import { request } from '../shared/request.ts'
import { freshStudy, studyPath, validStudy, type StudyData, type StudyProps } from './studyEvidence.ts'

type Reading={wire?:unknown,pending?:boolean}
const batches=new WeakMap<Snapshot,Map<string,Reading>>()
function catalog(s:Snapshot){
  let cache=batches.get(s)
  if(!cache)batches.set(s,cache=new Map())
  return cache
}
const changes=new Set<()=>void>()
let revision=0
export function subscribeStudies(f:()=>void){
  changes.add(f)
  return ()=>{changes.delete(f)}
}
export const currentChecks=()=>revision
function notify(){revision++;changes.forEach(f=>f())}

// Only the public method, period and location leave this browser. A response
// belongs to a single overview object. Never reuse a failed or offline check.
export function checkStudy(d:StudyData|CrossProof,s:Snapshot,force=false){
  if(s.cached||s.warning||globalThis.navigator?.onLine===false)return
  const path='topic' in d?studyPath(d,s):null
  if(!path&&!force)return
  const url=path??overview(d)
  const cache=catalog(s),previous=cache.get(url)
  if((previous?.wire||previous?.pending)&&!force)return
  const run={pending:true}
  cache.set(url,run)
  const finish=(wire?:unknown)=>{
    if(cache.get(url)!==run)return
    cache.set(url,{wire})
    notify()
  }
  request(url,s.batch_id,finish,()=>finish(),'topic' in d&&d.topic==='jobs')
  notify()
}
export function rememberCheck(d:StudyData,p:StudyProps){
  const url=studyPath(d,p.snapshot)
  if(!url)return
  if(p.topic==='jobs'||p.topic==='shares'&&p.shares.rows.length===2){
    catalog(p.snapshot).set(url,{wire:p.topic==='jobs'?p.jobs:p.shares})
    notify()
  }
}
const overview=(d:StudyData|CrossProof)=>'/api/overview?metric='+(!('topic' in d)?'unemployment_rate':d.topic==='rates'?'policy_rate_international':'gdp_real_growth')
export function studyCheck(d:StudyData|CrossProof,s:Snapshot){
  const url='topic' in d?studyPath(d,s):null
  return catalog(s).get(url??overview(d))??(url?undefined:{})
}

export function compareStudy(d:StudyData,s:Snapshot,wire?:unknown){
  const incompatible={kind:'incompatible' as const}
  try{
    const next=freshStudy(d,s,wire)
    if(!next||!validStudy(next)||next.start!==d.start||next.end!==d.end||next.country!==d.country||
      next.swapped!==d.swapped||next.alternate!==d.alternate||next.rows.length!==d.rows.length)return incompatible
    const revised:string[]=[],filled:string[]=[]
    for(const [i,{year,inputs,issue}] of next.rows.entries()){
      const prior=d.rows[i]
      if(!prior.issue&&issue||prior.inputs.some((p,j)=>p&&!inputs[j]))return {kind:'lost' as const}
      if(inputs.some((p,j)=>p&&prior.inputs[j]&&p.evidence_label!==prior.inputs[j]!.evidence_label))return incompatible
      if(inputs.some((p,j)=>p?.value!==prior.inputs[j]?.value)||!!prior.issue!==!!issue){
        revised.push(String(year))
        if(prior.issue||inputs.some((p,j)=>p&&!prior.inputs[j]))filled.push(String(year))
      }
    }
    return {kind:revised.length?'revised' as const:'unchanged' as const,current:{kind:'study' as const,data:next},revised,filled}
  }catch{return incompatible}
}
