export const weeklyKey='macropulse.weekly.v1'
export const measures=['delta','growth','inflation','lag_growth'] as const
export type Measure=typeof measures[number]
export type FactorRow=Record<Measure,number>&{year:number}
export type FactorRun={
  schema:'mp-factors-1',id:string,country:string,start:number,end:number,batch_id:string,rows:FactorRow[]
}
export const reasons=['source_revision','coverage_change','rechecked_values'] as const
export type Reason=typeof reasons[number]
export const tasks=['verification','writing','correction','maintenance'] as const
export type Task=typeof tasks[number]
export type Minutes=Record<Task,number>
export const emptyMinutes:Minutes={verification:0,writing:0,correction:0,maintenance:0}
export type WeeklyDraft={
  key:string,run:FactorRun,basis:FactorRun|null,priorKey:string|null,
  createdAt:string,approvedAt:string|null,reason:Reason|null,minutes:Minutes
}
export type Edit={year:number,measure:Measure,before:number,after:number}
export type Diff={added:number[],removed:number[],changed:Edit[]}

const object=(value:unknown):value is Record<string,unknown>=>typeof value==='object' && value!==null
const year=(value:unknown):value is number=>typeof value==='number' && Number.isInteger(value) && value>=1800 && value<=2200
const text=(value:unknown):value is string=>typeof value==='string' && value.trim().length>0
const number=(value:unknown):value is number=>typeof value==='number' && Number.isFinite(value)

export function factorRun(value:unknown):FactorRun|null {
  if(!object(value) || value.schema!=='mp-factors-1' || !text(value.id) || !text(value.batch_id) ||
    !text(value.country) || !/^[A-Z]{3}$/.test(value.country) || !year(value.start) ||
    !year(value.end) || value.start>value.end || !Array.isArray(value.rows) || !value.rows.length) return null
  const {start,end,country,id,batch_id}=value
  const rows:FactorRow[]=[]
  for(const row of value.rows){
    if(!object(row) || !year(row.year) || row.year<start || row.year>end ||
      !number(row.delta) || !number(row.growth) || !number(row.inflation) || !number(row.lag_growth))return null
    rows.push({year:row.year,delta:row.delta,growth:row.growth,inflation:row.inflation,lag_growth:row.lag_growth})
  }
  rows.sort((a,b)=>a.year-b.year)
  if(rows.some((row,index)=>row.year===rows[index-1]?.year))return null
  return {schema:'mp-factors-1',id,country,start,end,batch_id,rows}
}

export const sameScope=(a:FactorRun,b:FactorRun)=>a.country===b.country && a.start===b.start && a.end===b.end
export function evidenceDiff(run:FactorRun,previous:FactorRun|null):Diff {
  const before=new Map(previous?.rows.map(row=>[row.year,row]))
  const after=new Map(run.rows.map(row=>[row.year,row]))
  const added=[],changed:Edit[]=[]
  for(const row of run.rows){
    const old=before.get(row.year)
    if(!old){added.push(row.year);continue}
    for(const measure of measures)if(old[measure]!==row[measure]){
      changed.push({year:row.year,measure,before:old[measure],after:row[measure]})
    }
  }
  return {added,changed,removed:[...before.keys()].filter(y=>!after.has(y))}
}
const changed=(diff:Diff)=>diff.added.length+diff.removed.length+diff.changed.length>0
const timestamp=(value:unknown):value is string=>text(value) && Number.isFinite(Date.parse(value))
const minute=(value:unknown):value is number=>number(value) && Number.isInteger(value) && value>=0 && value<=10080
const reasonIs=(value:unknown):value is Reason=>reasons.some(reason=>reason===value)
const validMinutes=(value:unknown):value is Minutes=>object(value) && tasks.every(task=>minute(value[task]))

export function readWeekly(raw:string|null):WeeklyDraft[]{
  try{
    const values:unknown=JSON.parse(raw??'[]')
    if(!Array.isArray(values))return []
    const ledger:WeeklyDraft[]=[]
    for(const value of values){
      if(!object(value) || !text(value.key) || !/^weekly-[0-9]+$/.test(value.key) ||
        ledger.some(item=>item.key===value.key) || !timestamp(value.createdAt) ||
        (value.approvedAt!==null && (!timestamp(value.approvedAt) || value.approvedAt<value.createdAt)) ||
        !validMinutes(value.minutes) || (value.priorKey!==null && !text(value.priorKey)) ||
        (value.reason!==null && !reasonIs(value.reason)))continue
      const run=factorRun(value.run),basis=factorRun(value.basis)
      if(!run || (value.basis!==null && !basis) || (basis && !sameScope(run,basis)) ||
        (value.approvedAt && basis && !value.reason) || !changed(evidenceDiff(run,basis)))continue
      const minutes=value.minutes
      ledger.push({key:value.key,run,basis,priorKey:value.priorKey,createdAt:value.createdAt,approvedAt:value.approvedAt,
        reason:value.reason,minutes:{verification:minutes.verification,writing:minutes.writing,correction:minutes.correction,maintenance:minutes.maintenance}})
    }
    return ledger
  }catch{return []}
}
export function latestApproved(ledger:WeeklyDraft[],scope?:FactorRun):WeeklyDraft|null{
  return ledger.reduce<WeeklyDraft|null>((latest,item)=>{
    if(!item.approvedAt || (scope && !sameScope(item.run,scope)))return latest
    return !latest || item.approvedAt>=(latest.approvedAt??'')?item:latest
  },null)
}
export function proposedWeekly(run:FactorRun,previous:FactorRun|null,ledger:WeeklyDraft[],now:string):WeeklyDraft|null{
  const prior=latestApproved(ledger,run)
  const basis=prior?.run??(previous && sameScope(run,previous)?previous:null)
  if(prior && !changed(evidenceDiff(run,basis)))return null
  const matching=ledger.findLast(item=>!item.approvedAt && item.priorKey===(prior?.key??null) &&
    sameScope(run,item.run) && !changed(evidenceDiff(run,item.run)) &&
    (!prior || (basis && item.basis && !changed(evidenceDiff(basis,item.basis)))))
  if(matching)return matching
  if(!changed(evidenceDiff(run,basis)))return null
  const next=ledger.reduce((max,item)=>Math.max(max,Number(item.key.slice(7))),0)+1
  return {key:'weekly-'+next,run,basis,priorKey:prior?.key??null,createdAt:now,approvedAt:null,reason:null,minutes:{...emptyMinutes}}
}
export function saveWeekly(ledger:WeeklyDraft[],draft:WeeklyDraft,minutes:Minutes,reason:Reason|null,
  approvedAt:string|null):WeeklyDraft[]|null{
  if(!validMinutes(minutes) || (reason!==null && !reasonIs(reason)) ||
    (approvedAt!==null && (!timestamp(approvedAt) || approvedAt<draft.createdAt || (draft.basis && !reason))))return null
  const existing=ledger.find(item=>item.key===draft.key)
  if((existing && (existing.approvedAt || existing.run.id!==draft.run.id ||
    existing.priorKey!==draft.priorKey || changed(evidenceDiff(draft.run,existing.run)))) ||
    (latestApproved(ledger,draft.run)?.key??null)!==draft.priorKey)return null
  const saved={...draft,minutes:{...minutes},reason,approvedAt}
  return existing?ledger.map(item=>item===existing?saved:item):[...ledger,saved]
}
export function weeklyHref(run:FactorRun){
  return '?'+new URLSearchParams({page:'research',guide:'1',factors:'1',country:run.country,
    start:String(run.start),end:String(run.end)}).toString()
}
export function weeklyMinutes(minutes:Minutes){
  return {study:minutes.verification+minutes.writing+minutes.correction,maintenance:minutes.maintenance,
    overLimit:minutes.verification+minutes.writing+minutes.correction>120}
}

function monday(stamp:string){
  const day=new Date(stamp)
  day.setUTCHours(0,0,0,0)
  day.setUTCDate(day.getUTCDate()-(day.getUTCDay()+6)%7)
  return day.getTime()
}

export function weekEffort(ledger:WeeklyDraft[],draft:WeeklyDraft,minutes:Minutes){
  const week=monday(draft.createdAt)
  const total={...minutes}
  for(const item of ledger)if(item.key!==draft.key && monday(item.createdAt)===week){
    for(const task of tasks)total[task]+=item.minutes[task]
  }
  return weeklyMinutes(total)
}
