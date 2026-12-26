import type { Snapshot } from '../shared/model.ts'
import { localFrozen } from '../shared/runtime.ts'
import type { JobsData } from './JobsReading.tsx'

export type JobsWindow=JobsData & {adjacent?:JobsData[]}

const measures=['unemployment_rate','youth_unemployment_rate']
function validPair(row:JobsData){
  if(!Array.isArray(row.inputs)||row.inputs.length!==4||!Array.isArray(row.gaps)||row.gaps.length!==2||
    !row.gaps.every(Number.isFinite)||![row.changes?.headline,row.changes?.youth,row.changes?.gap].every(Number.isFinite))return false
  return row.inputs.every((v,i)=>v?.country_iso3===row.country&&v.period===row.year-1+i%2+'-01-01'&&
    v.indicator_id===measures[i<2?0:1]&&!!v.source?.code&&Number.isFinite(v.value)&&v.value>=0&&v.value<=100)
}

// A legitimate gap has issue records and no derived pair. A malformed 200
// must follow the normal read-error path instead of reaching the figure.
export function matchesJobs(row:JobsData,snapshot:Snapshot,country:string,year:number){
  if(row.method!=='labor-v1'||row.country!==country||row.year!==year||
    row.batch_id!==snapshot.batch_id||!Array.isArray(row.issues))return false
  if(!row.issues.length)return validPair(row)
  return row.inputs==null&&row.issues.every(i=>measures.includes(i?.indicator_id)&&typeof i.period==='string')&&
    (row.available_inputs==null||Array.isArray(row.available_inputs)&&row.available_inputs.every(v=>
      v?.country_iso3===country&&measures.includes(v.indicator_id)&&typeof v.period==='string'&&!!v.source?.code&&Number.isFinite(v.value)))
}

// The last response is a hint, never a substitute for confirming the user's
// new selection. Only complete, matching four-cell results can be drawn early.
export function adjacentPair(last:JobsWindow|null,snapshot:Snapshot,country:string,year:number){
  const matches=(r:JobsData)=>r?.method==='labor-v1'&&r.country===country&&
    r.batch_id===snapshot.batch_id&&r.revision===snapshot.revision&&r.retrieved===snapshot.retrieved
  if(!localFrozen(snapshot)||!last||!matches(last)||Math.abs(last.year-year)!==1||!Array.isArray(last.adjacent))return null
  const row=last.adjacent.find(d=>d?.year===year)
  return row&&matches(row)&&row.issues?.length===0&&validPair(row)?row:null
}
