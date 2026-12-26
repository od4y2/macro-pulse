import { researchNumber } from './researchFormat.ts'
import { deltaValue, type CalendarWindow } from '../comparison/comparisonModel.ts'
import type { Matrix } from '../comparison/comparisonTypes.ts'

import { annualRates, evidenceStamp, type Rate } from '../shared/evidence.ts'
import type { Snapshot, Span } from '../shared/model.ts'

type Year={year:string,a:number,b:number,gap:number,distance:number}

// Use the same two observations for both means. A gap in either series
// excludes that year from both denominators and breaks a consecutive run.
export function summarizeYears(years:Year[]){
  const n=years.length
  if(!n)return null
  const average=(key:'a'|'b'|'gap')=>years.reduce((sum,row)=>sum+row[key],0)/n
  const gap=average('gap')
  const scale=years.reduce((s,p)=>s+Math.abs(p.gap),0)
  const higher=years.filter(p=>p.gap>0).length,lower=years.filter(p=>p.gap<0).length
  const first=years[0].year,last=years[n-1].year
  return {n,first,last,a:average('a'),b:average('b'),gap:Math.abs(gap)<=scale*Number.EPSILON?0:gap,
    higher,lower,tied:n-higher-lower}
}

type Window=CalendarWindow|Span
type Columns=Pick<Matrix['cells'][number][number],'value'|'vintage'|'source'|'evidence_label'>[]
export type AnnualMatrix=Pick<Matrix,'countries'|'periods'|'frequency'|'raw_unit'|'blocked'|'cross_currency'|'adjustments'>&{cells:Columns[]}
type Unavailable={reason:'definition'|'conflict'|'empty'|'period'|'invalid'}

function align(d:AnnualMatrix,order:string[],dates?:CalendarWindow,source?:string){
  const [country,peer]=order
  const per100=d.raw_unit==='per_100_people'
  if(d.blocked||d.cross_currency||d.frequency!=='annual'||(!per100&&!d.raw_unit?.startsWith('percent'))||
    country===peer||d.countries.length!==2||d.countries[0]!==country||d.countries[1]!==peer||
    d.cells.length!==2||d.cells.some(r=>r.length!==d.periods.length))return 'definition'
  const byYear=new Map<string,Columns>()
  for(const [i,period] of d.periods.entries()){
    if(!/^\d{4}(?:-01-01)?$/.test(period))return 'period'
    const y=period.slice(0,4)
    if(+y<1801||+y>2200)return 'period'
    const column=d.cells.map(row=>row[i])
    for(const c of column){
      if(c.value===null)continue
      if(!Number.isFinite(c.value))return 'invalid'
      if(source&&c.source!==source)return 'definition'
    }
    const prior=byYear.get(y)
    if(prior?.some((c,j)=>c.value!==column[j].value||c.source!==column[j].source||c.vintage!==column[j].vintage))return 'conflict'
    byYear.set(y,column)
  }
  const years=[...byYear.keys()].sort()
  const first=years[0],lastYear=years.at(-1)
  if(dates&&(first!==dates.from||lastYear!==dates.through))return 'period'
  const rows:Year[]=[]
  const missing:string[]=[]
  const excluded:{year:string,missing:string[]}[]=[]
  const references:{year:string,vintages:(string|null)[]}[]=[]
  for(let y=+first;y<=Number(lastYear);y++){
    const year=String(y),cells=byYear.get(year)
    const a=cells?.[0].value,b=cells?.[1].value
    if(a==null||b==null){
      missing.push(year)
      excluded.push({year,missing:order.filter((_,i)=>cells?.[i].value==null)})
      continue
    }
    const gap=deltaValue(a,b)
    rows.push({year,a,b,gap,distance:Math.abs(gap)})
    references.push({year,vintages:cells!.map(c=>c.vintage)})
  }
  return {rows,missing,excluded,references,per100,first,lastYear}
}

function describe(aligned:Exclude<ReturnType<typeof align>,string>){
  const {rows}=aligned
  const total=summarizeYears(rows)
  const last=rows.at(-1)
  let start=rows.length-1
  if(last?.gap)while(start>0&&Number(rows[start].year)===Number(rows[start-1].year)+1&&
    Math.sign(rows[start-1].gap)===Math.sign(last.gap))start--
  const run=last?.gap&&start<rows.length-1?{first:rows[start].year,last:last.year,gap:last.gap}:null
  // When the lead changes, inspect its most recent uninterrupted run.
  // Otherwise split by observation count. Never search over gaps for a best fit.
  const split=run&&start>=2&&Number(run.first)===Number(rows[start-1].year)+1&&
    rows[start-1].gap*run.gap<0?start:Math.floor(rows.length/2)
  const tail=rows.length>=4?summarizeYears(rows.slice(1)):null
  return {...aligned,total,run,split,tail}
}

export function annualGap(d:Matrix,country:string,peer:string,dates?:CalendarWindow){
  const aligned=align(d,[country,peer],dates)
  return typeof aligned==='string'?null:describe(aligned)
}

// The audit table follows the same distinct, ordered years as the fit. Keep
// available single-country values visible even when the year is excluded.
export function annualTable(d:AnnualMatrix,result:NonNullable<ReturnType<typeof annualGap>>){
  const index=new Map(d.periods.map((period,i)=>[period.slice(0,4),i]))
  const gaps=new Map(result.rows.map(row=>[row.year,row.gap]))
  return [...gaps.keys(),...result.missing].sort().map(year=>{
    const column=index.get(year)
    return {year,gap:gaps.get(year),cells:d.cells.map(row=>column===undefined?null:row[column])}
  })
}

// A run of signed leads and a run of changing distances answer different questions.
function distanceFacts(rows:Year[]){
  const latest=rows.at(-1)!
  const before=rows.at(-2)
  if(!before||+latest.year!==+before.year+1){
    return {latest,move:null,streak:null,headline:'level' as const}
  }
  const a=deltaValue(latest.a,before.a),b=deltaValue(latest.b,before.b)
  const delta=deltaValue(latest.distance,before.distance)
  const cross=before.gap*latest.gap<0
  const together=a!==0&&Math.sign(a)===Math.sign(b)
  let i=rows.length-1
  while(delta!==0&&i>0&&+rows[i].year===+rows[i-1].year+1&&
    Math.sign(rows[i].distance-rows[i-1].distance)===Math.sign(delta))i--
  const streak={steps:rows.length-1-i,start:rows[i]}
  const headline=cross?'cross':delta<0&&together?'together':streak.steps>=2?'run':'change'
  return {latest,move:{before,a,b,delta,cross,together},streak,headline} as const
}

function omitYears(rows:Year[],gap:number,tail:ReturnType<typeof summarizeYears>){
  if(rows.length<3)return null
  const results=rows.map(({year},i)=>{
    const kept=i===0&&tail?tail:summarizeYears(rows.filter((_,j)=>i!==j))!
    return {year,gap:kept.gap}
  })
  const differences=results.map(r=>r.gap)
  const min=Math.min(...differences),max=Math.max(...differences)
  return {results,min,max,crosses:min<0&&max>0,
    flips:results.filter(r=>gap*r.gap<0).map(r=>r.year),
    zeros:results.filter(r=>r.gap===0).map(r=>r.year)}
}

const gapRule='annual-distance/1'
export function rateEvidence(d:AnnualMatrix,order:string[],metric:Rate,batch:Pick<Snapshot,'batch_id'|'revision'|'retrieved'>,window:Window){
  const [code,unit]=annualRates[metric]
  const source='World Bank '+code
  if(d.adjustments&&d.adjustments.length>1)return {reason:'definition'} as Unavailable
  const aligned=align(d,order,typeof window==='string'?undefined:window,source)
  if(typeof aligned==='string'||d.raw_unit!==unit)return {reason:typeof aligned==='string'?aligned:'definition'} as Unavailable
  const summary=describe(aligned)
  if(!summary.total)return {reason:'empty'} as Unavailable
  return {...summary,...distanceFacts(summary.rows),total:summary.total,
    sensitivity:omitYears(summary.rows,summary.total.gap,summary.tail),
    sameRoundedMean:researchNumber(summary.total.a)===researchNumber(summary.total.b),
    adjustment:d.adjustments?.[0]??'unknown',
    synthetic:d.cells.some(row=>row.some(c=>c.evidence_label==='synthetic')),
    primary:typeof window==='string'?{
      from:d.periods.filter((_,i)=>d.cells[0][i].value!=null).sort()[0].slice(0,4),
      through:d.periods.filter((_,i)=>d.cells[0][i].value!=null).sort().at(-1)!.slice(0,4),
    }:window,
    stamp:evidenceStamp(batch),order,metric,window,unit,source,
    frequency:'annual' as const,transform:'level' as const,rule:gapRule,
    id:[gapRule,metric,...order,aligned.first,aligned.lastYear,batch.batch_id].join('/')}
}
export type RateEvidence=Exclude<ReturnType<typeof rateEvidence>,Unavailable>
