import type { Economy } from '../../shared/model.ts'
import { fedFundsCard, isFedFundsPoint } from '../guideCoverage.ts'
import type { Plan, Preset } from '../studyPlan.ts'

function verifiedMonths(economy?:Economy){
  const points=fedFundsCard(economy)?.points
  // A background note may list individual months. A pair uses the series as
  // a whole, so a mixed source or a history of only missing values fails.
  return !!points?.some(p=>Number.isFinite(p.value)) && points.every(isFedFundsPoint)
}

// Resolve the exact cards shown in both editors before checking their units
// and frequency. Cross sections can use metadata from selected peers only.
export function inspectPair(economies:Economy[], country:string, plan:Plan, topic:Preset|'comparison'){
  const byIso=new Map(economies.map(e=>[e.iso,e]))
  const all=[...byIso.keys()]
  const cross=plan.mode==='cross_section'
  const dual=plan.yCountry!==undefined
  const second=plan.yCountry??country
  const economy=byIso.get(country)
  const other=byIso.get(second)
  const selected=cross ? plan.peers?.split(',').filter(Boolean)??all : [country]
  const peers=cross ? selected.map(iso=>byIso.get(iso)) : []
  function metadata(id:string,owner?:Economy){
    for(const e of cross?peers:[owner]){
      const row=e?.cards.find(c=>c.indicator_id===id)?.latest
      if(row)return row
    }
  }
  const x=metadata(plan.x,economy), y=metadata(plan.y,other)
  const ids=[plan.x,plan.y]
  const rate=ids.includes('policy_rate')
  const rateOK=!rate || (!cross && verifiedMonths(plan.x==='policy_rate'?economy:other))
  const mixed=!!x && !!y && x.frequency!==y.frequency
  const annual=x?.frequency==='annual' || y?.frequency==='annual'
  const compatible=!mixed || (annual && plan.annual==='1')
  const percentX=!!x?.unit.startsWith('percent'), percentY=!!y?.unit.startsWith('percent')
  const rates=percentX && percentY && annual && compatible

  // Keep the first actionable reason stable across languages and re-renders.
  // Only the comparison editor promises yearly changes on both axes. Preset
  // studies can request a one-step transform on a single monthly series.
  const problems=[
    ['country',!cross && !economy],
    ['second',dual && (!other || country===second)],
    ['missing',!plan.y],
    ['same',topic==='comparison' && plan.x===plan.y],
    ['peers',cross && selected.length<2],
    ['source',!rateOK],
    ['unavailable',!x || !y],
    ['currency',(cross || dual) && ids.includes('gdp_real_level')],
    ['units',(plan.tx==='pp_change' && !percentX) || (plan.ty==='pp_change' && !percentY)],
    ['frequency',!compatible],
    ['yearly',topic==='comparison' && [plan.tx,plan.ty].includes('pp_change') && !annual],
    ['order',plan.start && plan.end && plan.start>plan.end],
  ] as const
  const issue=problems.find(([,failed])=>failed)?.[0]
  return {all,cross,dual,second,economy,other,selected,x,y,rate,rateOK,mixed,rates,issue}
}

export type PairIssue=NonNullable<ReturnType<typeof inspectPair>['issue']>
