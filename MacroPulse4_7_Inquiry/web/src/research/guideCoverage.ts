import type { Observation } from '../workspace/recovery.ts'
import type { Economy, Point } from '../shared/model.ts'

// A label alone does not identify the US effective rate. Match the monthly
// series before a guide, a pair, or a Daily background link can offer it.
export function fedFundsCard(economy?:Economy) {
  if(economy?.iso!=='USA')return
  const card=economy.cards.find(c=>c.indicator_id==='policy_rate')
  const rate=card?.latest
  if(rate?.frequency==='monthly' && rate.unit==='percent_per_annum' &&
     rate.source.system==='fred' && rate.source.code==='FEDFUNDS')return card
}

export function isFedFundsPoint(point:Point) {
  return point.provider==='fred' && point.code==='FEDFUNDS'
}

// Count distinct annual observations. Monthly series and empty values must
// never inflate the number of years actually observed.
export function annualCoverage(rows:Observation[],from:string,through:string){
  if(!from||!through||!rows.length||!rows.every(row=>row.frequency==='annual'))return
  const years=new Set(rows.filter(row=>row.value!==null).map(row=>row.period.slice(0,4)))
  const total=+through- +from+1
  const missing=Array.from({length:total},(_,i)=>String(+from+i)).filter(year=>!years.has(year))
  return {total,missing,count:total-missing.length}
}
