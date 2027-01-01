import {completeYears,type AnnualQuestion} from './annualQuestion.ts'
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
export function annualTable(d:AnnualMatrix,result:NonNullable<ReturnType<typeof annualGap>>&AnnualQuestion){
  const index=new Map(d.periods.map((period,i)=>[period.slice(0,4),i]))
  const gaps=new Map(result.rows.map(row=>[row.year,row.gap]))
  return [...gaps.keys(),...result.missing,...(result.omit?[result.omit]:[])].sort().map(year=>{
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
function rateSample(d:AnnualMatrix,order:string[],metric:Rate,batch:Pick<Snapshot,'batch_id'|'revision'|'retrieved'>,window:Window,question:AnnualQuestion){
  const [code,unit]=annualRates[metric]
  const source='World Bank '+code
  if(d.adjustments&&d.adjustments.length>1)return {reason:'definition'} as Unavailable
  const aligned=align(d,order,typeof window==='string'?undefined:window,source)
  if(typeof aligned==='string'||d.raw_unit!==unit)return {reason:typeof aligned==='string'?aligned:'definition'} as Unavailable
  const {intent,timeMode,members,omit,sample,requested,ten}=question
  const years=aligned.rows.map(r=>r.year)
  if(timeMode==='matched'&&members?.join()!==years.join())return {reason:'period'} as Unavailable
  const skipped=omit?aligned.rows.find(r=>r.year===omit):undefined
  if((omit!==undefined||sample!==undefined)&&(!skipped||intent!=='mean'||years.length<3||
    sample?.join()!==years.join()))return {reason:'period'} as Unavailable
  const summary=describe(skipped?{...aligned,rows:aligned.rows.filter(r=>r!==skipped)}:aligned)
  if(!summary.total)return {reason:'empty'} as Unavailable
  return {...summary,intent,timeMode,members,requested,ten,...(skipped?{omit,sample,skipped}:{}),...distanceFacts(summary.rows),total:summary.total,
    sensitivity:skipped?null:omitYears(summary.rows,summary.total.gap,summary.tail),
    sameRoundedMean:researchNumber(summary.total.a)===researchNumber(summary.total.b),
    adjustment:d.adjustments?.[0]??'unknown',
    synthetic:d.cells.some(row=>row.some(c=>c.evidence_label==='synthetic')),
    primary:typeof window==='string'?{
      from:d.periods.filter((_,i)=>d.cells[0][i].value!=null).sort()[0].slice(0,4),
      through:d.periods.filter((_,i)=>d.cells[0][i].value!=null).sort().at(-1)!.slice(0,4),
    }:window,
    stamp:evidenceStamp(batch),order,metric,window,unit,source,
    frequency:'annual' as const,transform:'level' as const,rule:gapRule,
    id:[gapRule,metric,...order,aligned.first,aligned.lastYear,batch.batch_id,...(intent||timeMode?[intent,timeMode,members]:[]),
      ...(ten?['five',ten.timeMode,ten.years]:requested?[requested]:[]),...(omit?['omit',omit,sample]:[])].join('/')}
}
type Sample=Exclude<ReturnType<typeof rateSample>,Unavailable>
export type RateEvidence=Sample & {origin?:Sample}

export function fivePlan(e:RateEvidence,restore=false){
  const period=completeYears(+e.stamp.retrieved.slice(0,4),5)!
  if(restore&&e.ten){
    const {timeMode,period,years}=e.ten
    return {period,timeMode,members:timeMode==='matched'?years:undefined}
  }
  const {timeMode,window}=e
  if(e.intent!=='mean'||e.omit||typeof window==='string'||!period||
    !e.ten&&(timeMode==='matched'?e.rows.length!==10:
      (timeMode!=='calendar'&&timeMode!=='fixed')||+window.through- +window.from!==9))return
  const ten=e.ten??{timeMode:timeMode as NonNullable<AnnualQuestion['ten']>['timeMode'],period:window,
    years:e.rows.map(r=>r.year),batch:e.stamp.batch.slice(0,12)}
  return {period,timeMode:'calendar' as const,requested:5,ten}
}

// Validate both denominators before exposing a trial, including on copied links.
export function validFive(e:RateEvidence){
  const {origin:o,ten:t,window:w}=e
  if(!o||!t||o.ten||'origin' in o||o.omit||e.omit||e.sample||o.sample||e.intent!=='mean'||e.requested!==5||
    !fivePlan(o)||typeof w==='string'||typeof o.window==='string'||o.order.join()!==e.order.join()||
    o.metric!==e.metric||o.source!==e.source||o.stamp.revision!==e.stamp.revision||o.stamp.batch!==e.stamp.batch||o.stamp.retrieved!==e.stamp.retrieved||
    o.adjustment!==e.adjustment||o.synthetic!==e.synthetic||o.stamp.batch.slice(0,12)!==t.batch||
    t.timeMode!==o.timeMode||t.period.from!==o.window.from||t.period.through!==o.window.through||
    t.years.join()!==o.rows.map(r=>r.year).join())return false
  const last=+e.stamp.retrieved.slice(0,4)-1
  if(e.timeMode==='matched'?e.rows.length>5||e.members?.join()!==e.rows.map(r=>r.year).join()||
    t.years.filter(y=>+y<=last).slice(-5).some(y=>!e.members!.includes(y)):
    e.timeMode!=='calendar'||+w.through!==last||+w.from!==last-4)return false
  const seen=new Map(o.rows.map(r=>[r.year,r]))
  return e.rows.every((r,i)=>r.year<o.first||r.year>o.lastYear!||
    seen.get(r.year)?.a===r.a&&seen.get(r.year)?.b===r.b&&
    o.references.find(ref=>ref.year===r.year)?.vintages.join()===e.references[i].vintages.join())&&
    !e.missing.some(y=>seen.has(y))
}

export function rateEvidence(d:AnnualMatrix,order:string[],metric:Rate,batch:Pick<Snapshot,'batch_id'|'revision'|'retrieved'>,
  window:Window,question:AnnualQuestion={},original?:AnnualMatrix|null):RateEvidence|Unavailable{
  const fact=rateSample(d,order,metric,batch,window,question)
  const t=question.ten
  if(!t||'reason' in fact)return fact
  const origin=original&&rateSample(original,order,metric,batch,t.period,
    {intent:'mean',timeMode:t.timeMode,members:t.timeMode==='matched'?t.years:undefined})
  if(!origin||'reason' in origin||!validFive({...fact,origin}))return {reason:'period'}
  return {...fact,origin}
}

export function originalRows(d:RateEvidence){
  return d.skipped?[...d.rows,d.skipped].sort((a,b)=>+a.year- +b.year):d.rows
}

export function originalSummary(e:RateEvidence){
  return e.origin?.total??(e.skipped?summarizeYears(originalRows(e))!:e.total)
}

export type AnnualAudit=Pick<RateEvidence,'order'|'window'|'total'|'rows'|'excluded'|'per100'|'run'|'source'|'origin'> & AnnualQuestion & {rule:string,unit:string}

// Survey ratios have compatible units but are not annual macro releases.
// Keep their data and versions without applying a World Bank rate rule.
export function surveyAudit(d:Matrix,order:string[],window:Window,q:AnnualQuestion):AnnualAudit|undefined{
  const {intent,timeMode,members}=q
  if(!intent||q.omit||q.ten||order.length!==2||(d.adjustments?.length??0)>1)return
  const summary=annualGap(d,order[0],order[1],typeof window==='string'?undefined:window)
  if(!summary?.total||members&&members.join()!==summary.rows.map(r=>r.year).join())return
  return {...summary,total:summary.total,order,window,intent,timeMode,members,
    unit:d.raw_unit,rule:'annual-shared/1',source:[...new Set(d.cells.flat().map(c=>c.source).filter(Boolean))].join(' / ')}
}

export function auditTable(d:AnnualMatrix,result:Parameters<typeof annualTable>[1],audit:AnnualAudit){
  return auditRows([
    ['year',...audit.order,'unit','source','vintage_a','vintage_b'],
    ...annualTable(d,result).map(({year,cells})=>[year,cells[0]?.value??null,cells[1]?.value??null,audit.unit,audit.source,cells[0]?.vintage??null,cells[1]?.vintage??null])
  ],0,audit)
}

// Both exports retain the study denominator even when the visible chart is cropped.
export function auditRows(rows:(string|number|null)[][],period:number,e?:AnnualAudit){
  if(!e)return rows
  const {total,order,intent,window,origin}=e
  const unit=e.per100?'per100':'pp'
  const labels=['goal','time_mode','requested','first_iso','second_iso','matched_years','matched_n','first_mean','second_mean','mean_gap_'+unit,'signed_gap_'+unit,'absolute_gap_'+unit,'excluded_iso','method']
  const shared=[intent??'recent',e.timeMode??(window==='All'?'all':typeof window==='string'?'legacy':'fixed'),
    typeof window==='string'?window:window.from+'–'+window.through,...order,e.rows.map(r=>r.year).join('|'),total.n,total.a,total.b,total.gap]
  labels.push('sample_status','gap_formula','weight','original_shared_years','omitted_year')
  const formula=[order.join(' - '),'1 / matched_n',(e.sample??e.ten?.years??e.rows.map(r=>r.year)).join('|'),e.omit??''] as (string|number)[]
  if(origin){
    labels.push('original_request','original_mean_gap','original_year_first_second_vintages','original_missing')
    formula.push(origin.first+'–'+origin.lastYear,origin.total.gap,
      JSON.stringify(origin.rows.map((r,i)=>[r.year,r.a,r.b,...origin.references[i].vintages])),JSON.stringify(origin.excluded))
  }
  return rows.map((r,i)=>{
    if(!i)return [...r,...labels]
    const year=String(r[period]).slice(0,4),v=e.rows.find(s=>s.year===year)
    return [...r,...shared,v?.gap??null,v?.distance??null,e.excluded.find(s=>s.year===year)?.missing.join('|')??'',e.rule,
      year===e.omit?'omitted_by_user':v?'included':'missing',...formula]
  })
}
