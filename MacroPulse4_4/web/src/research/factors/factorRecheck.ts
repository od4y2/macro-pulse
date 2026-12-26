import { compareRuns, latestConfirmed, type FactorDifference, type FactorHistory, type FactorRun } from './factorHistory.ts'
import { queryId, type Snapshot } from '../../shared/model.ts'
import { weeklyHref } from '../../workspace/weekly.ts'

export type FactorCheck={
  prior:FactorRun,current:FactorRun,extension:FactorRun|null,diff:FactorDifference,available:number|null,
  gaps:FactorGap[],appended:number[]
}
type FactorGap={year:number,reasons:Record<string,string>}
const series={growth:'gdp_real_growth',unemployment:'unemployment_rate',inflation:'cpi_inflation'}

function exclusion(run:FactorRun,year:number):FactorGap{
  const row=Array.isArray(run.excluded)&&run.excluded.find(item=>item?.year===year)
  const reasons=row?.reasons&&typeof row.reasons==='object'?
    Object.fromEntries(Object.entries(row.reasons).filter((entry):entry is [string,string]=>typeof entry[1]==='string')):{}
  return {year,reasons}
}

export function factorReviewHref(history:FactorHistory){
  return weeklyHref(history.original.run)+'&check=1'
}

function candidateEnd(snapshot:Snapshot,prior:FactorRun) {
  const economy=snapshot.economies.find(e=>e.iso===prior.country)
  if(!economy||snapshot.cached)throw Error('Batch unavailable')
  // Card dates are only an upper bound. The research service also verifies
  // provider, vintage, lagged inputs and conflicting observations for each row.
  const years=Object.entries(series).map(([field,key])=>{
    const value=economy.cards.find(c=>c.indicator_id===key)?.latest
    return {field,year:value?.frequency==='annual'?Number(value.period.slice(0,4))||0:0}
  })
  const completed=new Date(snapshot.retrieved).getUTCFullYear()-1
  const ceiling=Math.min(completed,prior.start+99,2200)
  return {target:Math.min(...years.map(item=>item.year),ceiling),ceiling,years}
}

async function loadRun(snapshot:Snapshot,prior:FactorRun,end:number,signal?:AbortSignal):Promise<FactorRun>{
  const params=new URLSearchParams({country:prior.country,start:String(prior.start),end:String(end),factors:'1'})
  const timeout=AbortSignal.timeout(45000)
  const response=await fetch('/api/research?'+params,{cache:'no-store',headers:{'X-MacroPulse-Batch':queryId(snapshot)},
    signal:signal?AbortSignal.any([signal,timeout]):timeout})
  if(!response.ok)throw Error('Factor recheck unavailable')
  const run:FactorRun=await response.json()
  if(run?.batch_id!==snapshot.batch_id||run.end!==end||compareRuns(prior,run).status==='failed'){
    throw Error('Different batch, method or study')
  }
  return run
}

// A preview never writes. A gap must stop the extension before that year, and
// every estimate must come from an actual server run at its displayed cutoff.
export async function checkFactor(history:FactorHistory,snapshot:Snapshot,signal?:AbortSignal,shown?:FactorRun):Promise<FactorCheck> {
  const prior=latestConfirmed(history).run
  const {target,ceiling,years}=candidateEnd(snapshot,prior)
  const current=shown?.id===prior.id&&shown.batch_id===snapshot.batch_id?shown:await loadRun(snapshot,prior,prior.end,signal)
  const sameCutoff=compareRuns(prior,current)
  if(sameCutoff.status==='failed')throw Error('Incompatible study')
  const gaps=sameCutoff.missingYears.map(year=>exclusion(current,year))
  let extension:FactorRun|null=null
  if(target>prior.end&&sameCutoff.status!=='missing'){
    const probe=await loadRun(snapshot,prior,target,signal)
    const included=new Set(probe.rows.map(r=>r.year))
    let end=prior.end
    while(end<target&&included.has(end+1))end++
    if(end<target)gaps.push(exclusion(probe,end+1))
    if(end>prior.end){
      extension=end===target?probe:await loadRun(snapshot,prior,end,signal)
      const overlap=compareRuns(current,extension)
      if(overlap.status==='missing'||overlap.status==='failed'||overlap.revisedYears.length||
        overlap.newYears.some(y=>y<=prior.end)||overlap.newYears.length!==end-prior.end){
        throw Error('Scope changed during recheck')
      }
    }
  }
  const newest=extension??current
  if(!gaps.length&&newest.end<ceiling){
    const year=newest.end+1
    // The card date caps the request, but cannot certify a rejected observation.
    gaps.push({year,reasons:Object.fromEntries(years.filter(item=>item.year<year).map(item=>[item.field,'coverage']))})
  }
  const appended=newest.rows.filter(row=>row.year>prior.end).map(row=>row.year)
  const available=newest.rows.length?Math.max(...newest.rows.map(row=>row.year)):null
  return {prior,current,extension,diff:compareRuns(prior,newest),available,gaps,appended}
}
