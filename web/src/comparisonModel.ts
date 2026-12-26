import {validYear} from './guideRoute.ts'

export type CalendarWindow={from:string,through:string}
// undefined means a legacy rolling range. null always needs correction.
export function calendarWindow(params:URLSearchParams):CalendarWindow|null|undefined {
  if(!params.has('cmp_from')&&!params.has('cmp_through'))return undefined
  const from=params.get('cmp_from')??'',through=params.get('cmp_through')??''
  return params.has('range')||params.has('opt_interval')||
    params.getAll('cmp_from').length!==1||params.getAll('cmp_through').length!==1||
    !validYear(from)||!validYear(through)||from>through?null:{from,through}
}

export const emptyBasis={context:'',annual:false,base:'',period:''}
export function comparisonContext(metric:string,range:string,group:string[],dates?:CalendarWindow){
  return JSON.stringify([metric,dates?[dates.from,dates.through,'annual']:range,group])
}

// Reopening and sharing must use exactly the same selection. Never copy
// unrelated fields from the URL, or silently default a stale/invalid basis.
export function comparisonBasis(value:unknown,expected:string,dates?:CalendarWindow){
  if(!value||typeof value!=='object'||!('context' in value)||!('annual' in value)||!('base' in value)||!('period' in value))return null
  const {context,annual,base,period}=value
  if(typeof annual!=='boolean'||typeof base!=='string'||typeof period!=='string')return null
  if(context===''&&!annual&&!base&&!period)return emptyBasis
  if(context!==expected||dates&&annual)return null
  for(const p of [base,period]){
    if(!p)continue
    if(!/^\d{4}(?:-\d{2}-\d{2})?$/.test(p))return null
    if(dates&&(p.slice(0,4)<dates.from||p.slice(0,4)>dates.through))return null
  }
  return {context,annual,base,period}
}

// Group order is significant for the chart, URL and CSV. Activating an already
// selected set should keep the chosen order and any period or base settings.
export function sameGroup(group: string[], target: string[]) {
  return group.length === target.length && target.every(iso => group.includes(iso))
}

type Point = {value: number | null, indexed: number | null}
type MatrixData = {
  countries: string[]
  periods: string[]
  cells: Point[][]
  bars: {country:string,period:string,value:number}[]
  cross_currency: boolean
}

// In bar mode the user may have selected an earlier period or annual means.
// Otherwise use the last column with a reading for *every* selected economy.
export function sharedReading(d: MatrixData, view: 'bars' | 'indexed' | 'value') {
  if (d.countries.length < 2 || (d.cross_currency && view !== 'indexed')) return null
  if (view === 'bars') {
    if (!d.countries.every(iso => d.bars.some(b => b.country === iso && b.period === d.bars[0]?.period))) return null
    return {period:d.bars[0].period, readings:d.bars}
  }
  for (let i=d.periods.length-1; i>=0; i--) {
    if (d.countries.every((_,j) => d.cells[j][i][view] != null)) {
      return {
        period:d.periods[i],
        readings:d.countries.map((country,j) => ({country,value:d.cells[j][i][view]!})),
      }
    }
  }
  return null
}

// The annual grid includes empty years between Findex survey waves. Keep the
// matrix intact. Chart interaction uses indices into the original columns.
export function isSurvey(metric:string) {
  return metric==='account_ownership_pct'||metric==='digital_payments_made_pct'
}

export function chartColumns(d:MatrixData, key:'value'|'indexed', survey:boolean, calendar=false) {
  const observed=d.periods.flatMap((_,i)=>d.cells.some(row=>row[i][key]!=null)?[i]:[])
  const common=observed.findLast(i=>d.cells.every(row=>row[i][key]!=null))
  const columns=survey?observed:d.periods.map((_,i)=>i)
  return {columns,initial:(survey||calendar?common:undefined)??observed.at(-1)??0}
}

// Connect only real endpoints in each series. These pairs provide visual guides,
// never an inferred observation or a change to the analytical segments.
export function surveyBridges(row: Point[],periods:string[],key:'value'|'indexed') {
  const pairs:[number,number][]=[]
  let prev=-1
  for (let i=0; i<row.length; i++) {
    if (row[i][key]==null) continue
    if (prev>=0 && Number(periods[i].slice(0,4))-Number(periods[prev].slice(0,4))>1) pairs.push([prev,i])
    prev=i
  }
  return pairs
}

// A missing reference or a currency mismatch invalidates the difference,
// even if there are readings for the other economies.
export function deltaValue(a:number,b:number){
  // Preserve the decimal places of the original observations, so a binary
  // subtraction artefact never changes the displayed rounding at a half step.
  const places=(value:number)=>{
    const [coefficient,power]=String(value).split('e')
    return (coefficient.split('.')[1]?.length??0)-Number(power??0)
  }
  return Number((a-b).toFixed(Math.min(100,Math.max(0,places(a),places(b)))))
}

export function differences(d:MatrixData,period:string,reference:string,view:'value'|'indexed'|'bars'){
  if(d.cross_currency&&view!=='indexed')return []
  const col=d.periods.indexOf(period)
  const rows=d.countries.map((country,i)=>({
    country,value:view==='bars'?d.bars.find(b=>b.country===country&&b.period===period)?.value??null:
      d.cells[i][col]?.[view]??null,
  }))
  const ref=rows.find(r=>r.country===reference)?.value
  return rows.map(r=>({...r,delta:r.value==null||ref==null?null:deltaValue(r.value,ref)}))
}

export function surveyGaps(row:Point[],periods:string[],key:'value'|'indexed'){
  return surveyBridges(row,periods,key).flatMap(([a,b])=>{
    const start=Number(periods[a].slice(0,4)),end=Number(periods[b].slice(0,4))
    return Array.from({length:end-start-1},(_,i)=>({year:start+i+1,previous:a,next:b,missing:end-start-1}))
  })
}
