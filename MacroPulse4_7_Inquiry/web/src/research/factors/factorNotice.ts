import { checkFactor, type FactorCheck } from './factorRecheck.ts'
import { latestConfirmed, type FactorHistory, type FactorRow } from './factorHistory.ts'
import type { Snapshot } from '../../shared/model.ts'

const keys=['unemployment','growth','inflation','lag_growth','previous','delta'] as const
const values=(row?:FactorRow)=>row&&keys.map(k=>row[k])

export function factorNotice(id:string,check:FactorCheck){
  const {diff,prior,current,extension}=check
  const latest=extension??current
  const years=[...diff.revisedYears,...diff.missingYears,...diff.newYears]
  if(!years.length)return null
  const changed=years.map(year=>{
    const before=prior.rows.find(row=>row.year===year)
    const after=latest.rows.find(row=>row.year===year)
    return {year,before,after}
  })
  const first=changed[0]
  const metric=keys.find(k=>first.before?.[k]!==first.after?.[k])??'unemployment'
  // A re-fetch, a new presentation or a rules update alone does not produce an alert.
  const key=JSON.stringify(['factor',id,changed.map(c=>[c.year,values(c.before),values(c.after)])])
  return {key,metric,year:first.year,before:first.before?.[metric],after:first.after?.[metric]}
}

const cached=new WeakMap<Snapshot,WeakMap<FactorHistory,Promise<FactorCheck>>>()
function checkOnce(history:FactorHistory,snapshot:Snapshot){
  const entries=cached.get(snapshot)??new WeakMap<FactorHistory,Promise<FactorCheck>>()
  cached.set(snapshot,entries)
  let task=entries.get(history)
  if(!task){
    task=checkFactor(history,snapshot).catch(error=>{entries.delete(history);throw error})
    entries.set(history,task)
  }
  return task
}

export async function selectFactor(records:FactorHistory[],snapshot:Snapshot,signal:AbortSignal,seen=new Set<string>()){
  const byDate=(row:FactorHistory)=>Date.parse(latestConfirmed(row).savedAt)
  let recent,failed
  for(const history of [...records].sort((a,b)=>byDate(b)-byDate(a))){
    if(signal.aborted)return
    try{
      const check=await checkOnce(history,snapshot)
      const notice=factorNotice(history.id,check)
      const item={history,check,notice}
      if(notice&&!seen.has(notice.key))return item
      recent??=item
    }catch{failed??={history,check:null,notice:null}}
  }
  return failed??recent
}
