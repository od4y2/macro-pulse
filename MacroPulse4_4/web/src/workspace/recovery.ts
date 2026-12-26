import type { Metric } from '../shared/model.ts'

const units={
  gdp_real_level:'constant_local_currency',
  unemployment_rate:'percent',
  gdp_real_growth:'percent_per_year',
  cpi_inflation:'percent_per_year',
} as const
type Series=keyof typeof units
export type Observation={
  indicator_id:Metric, period:string, value:number|null, unit:string, frequency:string,
  source:string|null, vintage:string|null,
}
export type RecoveryOptions={
  country:string, base:number, from:number, through?:number, growth:boolean, prices:boolean,
}

export function recoveryQuery({country,growth,prices}:RecoveryOptions){
  const ids:Series[]=['gdp_real_level','unemployment_rate']
  if(growth)ids.push('gdp_real_growth')
  if(prices)ids.push('cpi_inflation')
  return '/api/country?'+new URLSearchParams({country,metric:ids[0],range:'All',indicators:ids.join(',')})
}

// The country view supplies one latest observation per series and period in a
// single batch. Compare like-for-like levels only within each series.
export function recoveryRows(history:Observation[], {base,from,through}:RecoveryOptions){
  const annual=new Map<number,Partial<Record<Series,Observation & {value:number}>>>()
  for(const point of history){
    const id=point.indicator_id as Series
    const year=Number(point.period.slice(0,4))
    if(!Object.hasOwn(units,id) || point.frequency!=='annual' || point.unit!==units[id] ||
      point.period!==year+'-01-01' || point.value===null || !Number.isFinite(point.value) ||
      (id==='gdp_real_level' && point.value<=0))continue
    if(!annual.has(year))annual.set(year,{})
    annual.get(year)![id]={...point,value:point.value}
  }
  const reference=annual.get(base)
  if(!reference?.gdp_real_level || !reference.unemployment_rate)return {error:'base'} as const
  const end=through??Math.max(...[...annual].flatMap(([y,d])=>d.gdp_real_level && d.unemployment_rate?[y]:[]))
  if(end<from)return {error:'window'} as const
  function change(year:number,id:'gdp_real_level'|'unemployment_rate'){
    const initial=reference?.[id], current=annual.get(year)?.[id]
    if(!initial || !current || !initial.vintage || initial.vintage!==current.vintage ||
      !initial.source || initial.source!==current.source)return null
    return id==='gdp_real_level' ? (current.value/initial.value-1)*100 : current.value-initial.value
  }
  const rows=[base,...Array.from({length:end-from+1},(_,i)=>from+i)].map(year=>({
    year,gdp:change(year,'gdp_real_level'),jobs:change(year,'unemployment_rate'),
    growth:annual.get(year)?.gdp_real_growth?.value??null,
    unemployment:annual.get(year)?.unemployment_rate?.value??null,
    inflation:annual.get(year)?.cpi_inflation?.value??null,
  }))
  return {rows,end}
}
