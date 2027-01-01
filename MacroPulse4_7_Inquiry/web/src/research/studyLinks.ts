import {writeAnnual} from './annualQuestion.ts'
import type { Draft, Plan } from './studyPlan.ts'

export const factorLink='?page=research&guide=1&factors=1&country=USA&start=1992&end=2025'
export const policyBase='?page=research&guide=1&policy='
export const policyLink=policyBase+'clean'

export function studyHref(country:string, plan:Plan) {
  return '?'+new URLSearchParams({page:'research',country,opt_study:JSON.stringify(plan)})
}

// Only an applied configuration is shareable. Restoring a guide URL always
// requires confirmation. No user text, sample rows or data versions in links.
export function comparisonHref(country:string,plan:Plan){
  const x=plan.tx==='pp_change',y=plan.ty==='pp_change'
  return '?'+new URLSearchParams({page:'research',guide:'1',country,pair:plan.x+','+plan.y,
    ...(plan.yCountry?{yCountry:plan.yCountry}:{}),
    ...(plan.start?{pairFrom:plan.start.slice(0,4)}:{}),...(plan.end?{pairTo:plan.end.slice(0,4)}:{}),
    ...(x||y?{pairChanges:x&&y?'1':x?'x':'y'}:{}),...(plan.annual==='1'?{pairMean:'1'}:{})})
}

export function laborHref(country:string, year:string, confirmed:boolean) {
  return '?'+new URLSearchParams({page:'research', guide:'1', country,
    ...(confirmed ? {laborYear:year,laborMethod:'1'} : {topic:'labor',draftYear:year})})
}

export function comparisonOffer(plan:Extract<Draft,{topic:'economies'}>,asOf:number){
  const {country,peer,metric,period}=plan
  const p=new URLSearchParams({page:'comparison',country,peer,metric})
  if(period){
    p.set('cmp_from',period.from)
    p.set('cmp_through',period.through??String(asOf))
  }else p.set('range','All')
  writeAnnual(p,plan)
  return {range:'All' as const,href:'?'+p}
}
