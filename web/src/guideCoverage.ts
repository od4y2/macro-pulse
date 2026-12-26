import type {Observation} from './recovery.ts'

// Count distinct annual observations. Monthly series and empty values must
// never inflate the number of years actually observed.
export function annualCoverage(rows:Observation[],from:string,through:string){
  if(!from||!through||!rows.length||!rows.every(row=>row.frequency==='annual'))return
  const years=new Set(rows.filter(row=>row.value!==null).map(row=>row.period.slice(0,4)))
  const total=+through- +from+1
  const missing=Array.from({length:total},(_,i)=>String(+from+i)).filter(year=>!years.has(year))
  return {total,missing,count:total-missing.length}
}
