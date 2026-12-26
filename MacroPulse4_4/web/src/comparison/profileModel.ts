import { suffix, type Direction, type Metric } from '../shared/model.ts'

export type ProfileItem = {
  indicator_id:Metric, name:string, section:string, source:string|null, latest_value:number|null,
  latest_period:string|null, status:string, reason:string|null, frequency:string, unit:string, unit_display:string,
  change:{display:string, prior_period:string,basis:string,direction:Direction}|null, change_reason:string|null,
  survey_note:string|null, coverage:{observed:number,source_no_data:number,no_record:number,
    first_observed:string|null,last_observed:string|null},
  limits:string,comparability:string
}

const fixed = new Intl.NumberFormat('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})
const raw = new Intl.NumberFormat('en-US',{maximumSignificantDigits:17})
export const originalValue = (n:number|null)=>n===null?'—':raw.format(n)

// Only the reading is scaled. The source value, frequency, CSV and change basis stay intact.
export function profileValue(n:number|null,unit:string,zh:boolean) {
  if(n===null)return {number:'—',suffix:''}
  const amount=(value:number,label:string)=>({
    number:value!==0 && Math.abs(value)<.01 ? String(+value.toPrecision(3)) : fixed.format(value),
    suffix:label,
  })
  if(suffix(unit))return amount(n,'%')
  if(unit==='billions_chained_2017_usd_saar'){
    return Math.abs(n)>=1000 ? amount(n/1000,zh?'万亿美元':'tn USD') : amount(n,zh?'十亿美元':'bn USD')
  }
  if(unit==='constant_local_currency'){
    if(Math.abs(n)>=1e12)return amount(n/1e12,zh?'万亿本币':'tn LCU')
    if(zh && Math.abs(n)>=1e8)return amount(n/1e8,'亿本币')
    if(!zh && Math.abs(n)>=1e9)return amount(n/1e9,'bn LCU')
    if(Math.abs(n)>=1e6)return amount(n/1e6,zh?'百万本币':'mn LCU')
    return amount(n,zh?'本币':'LCU')
  }
  if(unit==='per_100_people')return amount(n,zh?'份 / 百人':'per 100')
  return amount(n,unit)
}

// Use the server's signed display, including the difference between pp and %.
export function profileChange(display:string,zh:boolean){
  const match=display.trim().match(/^([+−-]?<?[\d.,]+)\s*(pp|%)$/)
  if(!match)return display
  const [,n,u]=match
  return n.replace(/^-/,'−')+(u==='%'?'%':zh?' 个百分点':' pp')
}
