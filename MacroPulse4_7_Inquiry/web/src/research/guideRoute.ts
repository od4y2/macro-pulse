import {annualFields,readAnnual,writeAnnual} from './annualQuestion.ts'
// Public, applied controls only. Keep this module independent of the language
// parser and reference archive so the shell can check links before lazy loading.
import type { SuggestedMetric } from './questionIntent.ts'
import type { Subject } from './researchSubjects.ts'
import type { Draft } from './studyPlan.ts'
import type { Snapshot } from '../shared/model.ts'

export const validYear = (s:string)=>/^\d{4}$/.test(s) && +s>=1801 && +s<=2200
export type AppliedGuide = Extract<Draft,{topic:'indicators'|'reference'|'economies'|'shares'}> | {
  topic:'recovery',country:string,period:{from:string,through?:string},base:string,growth:boolean,prices:boolean
}
export type GuideActions = {
  applied?:AppliedGuide,
  onApply:(plan:AppliedGuide)=>void,
  onEdit:()=>void
}

const measures = new Set<SuggestedMetric>([
  'unemployment_rate','youth_unemployment_rate','cpi_inflation','gdp_real_growth','gdp_real_level',
  'health_expenditure_pct_gdp','internet_users_pct','account_ownership_pct','digital_payments_made_pct',
  'mobile_subscriptions_per100','tertiary_enrollment','neet_rate','policy_rate',
])
const japanTaxes = new Set<Subject>(['revenue','incomeTax','corporateTax','consumptionTax'])
const annual = new Set<Subject>(['revenue','taxShare','debt','births','fertility','population','perCapita','exports','imports'])
// Annual rates and counts per 100 people share a unit across countries.
// Exclude local-currency GDP and the monthly policy rate.
export const canCompareYears=(metric:string)=>measures.has(metric as SuggestedMetric)&&metric!=='gdp_real_level'&&metric!=='policy_rate'

export function annualStudyPath({country,peer,metric,period}:Extract<Draft,{topic:'economies'}>){
  const query=new URLSearchParams({country,metric,countries:country+','+peer,annual:'0'})
  if(period?.through){
    query.set('cmp_from',period.from)
    query.set('cmp_through',period.through)
  }else query.set('range','All')
  return '/api/comparison?'+query
}

// Restrict the early read to a complete public link that will mount
// EconomyStudy. Splits and in-progress editor state stay with the guide.
export function annualStartupPath(p:URLSearchParams,snapshot:Snapshot){
  if(p.get('plan')!=='economies'||p.size!==8+annualFields.filter(k=>p.has(k)).length||!p.has('from')||!p.has('through'))return
  const route=guideRoute(p,snapshot.economies.map(e=>e.iso))
  if(route.status!=='valid'||route.plan.topic!=='economies')return
  const {country,peer,metric,period}=route.plan
  if(!period?.through||period.through>snapshot.retrieved.slice(0,4))return
  const [a,b]=[country,peer].map(iso=>snapshot.economies.find(e=>e.iso===iso)?.cards.find(c=>c.indicator_id===metric)?.latest)
  if(a?.frequency==='annual'&&b?.frequency==='annual'&&a.unit===b.unit)return annualStudyPath(route.plan)
}

export function guideHref(plan:AppliedGuide){
  const p = new URLSearchParams({page:'research',guide:'1',country:plan.country,plan:plan.topic})
  if(plan.topic==='shares')p.set('share',plan.share)
  else if(plan.topic==='economies'){
    p.set('peer',plan.peer)
    p.set('measure',plan.metric)
    if(plan.split)p.set('split',plan.split)
    writeAnnual(p,plan)
  }else if(plan.topic==='indicators'){
    p.set('measures',plan.metrics.join(','))
    if(plan.missingIncome)p.set('limitation','income')
    else if(plan.broad)p.set('limitation','broad')
  }else if(plan.topic==='recovery'){
    p.set('base',plan.base)
    p.set('growth',plan.growth?'1':'0')
    p.set('prices',plan.prices?'1':'0')
  }else{
    p.set('subject',plan.subject)
    p.set('window',plan.window)
    if(plan.month)p.set('month',String(plan.month))
  }
  if(plan.period?.from)p.set('from',plan.period.from)
  if(plan.period?.through)p.set('through',plan.period.through)
  return '?'+p
}

const specific = {
  shares:['share'],
  economies:['peer','measure','split',...annualFields],
  indicators:['measures','limitation'],
  recovery:['base','growth','prices'],
  reference:['subject','window','month'],
}
const conflicts = [
  'pair','yCountry','pairFrom','pairTo','pairChanges','pairMean','laborYear','laborMethod','draftYear','topic',
  'policy','factors','opt_study','fromStory','story','daily','edition','record','idea','context','review','journal',
]
type GuideRoute = {status:'none'|'invalid'} | {status:'valid',plan:AppliedGuide,href:string}

export function guideRoute(p:URLSearchParams,countries:string[]):GuideRoute{
  if(!p.has('plan'))return {status:'none'}
  const invalid = {status:'invalid'} as const
  const topic=p.get('plan'),country=p.get('country')??''
  if(p.get('page')!=='research'||p.get('guide')!=='1'||!countries.includes(country)||
      (topic!=='shares'&&topic!=='indicators'&&topic!=='recovery'&&topic!=='reference'&&topic!=='economies')||
      new Set(p.keys()).size!==p.size||conflicts.some(k=>p.has(k)))return invalid
  for(const [kind,keys] of Object.entries(specific)){
    if(kind!==topic && keys.some(key=>p.has(key)))return invalid
  }
  const from=p.get('from')??'',through=p.get('through')??''
  if((p.has('from')&&!validYear(from))||(p.has('through')&&!validYear(through))||(through&&through<from))return invalid
  const dates=from||through?{period:{from,...(through?{through}:{})}}:{}
  let plan:AppliedGuide
  if(topic==='shares'){
    const share=p.get('share')
    if((share!=='p'&&share!=='e'&&share!=='check')||through&&!from||p.size!==5+Number(!!from)+Number(!!through))return invalid
    plan={topic,country,share,...dates}
  }else if(topic==='economies'){
    const peer=p.get('peer')??'',metric=p.get('measure') as Extract<Draft,{topic:'economies'}>['metric']
    if(!countries.includes(peer)||peer===country||!canCompareYears(metric)||!!from!==!!through||
        ['metric','opt_group','opt_peer','countries','range','cmp_from','cmp_through','opt_interval','opt_calendar','opt_mode','opt_basis'].some(k=>p.has(k)))return invalid
    const split=p.get('split')
    if(split!==null&&(!validYear(split)||split<=from||through&&split>through))return invalid
    const settings=readAnnual(p)
    if(!settings)return invalid
    plan={topic,country,peer,metric,...settings,...dates,...(split?{split}:{})}
  }else if(topic==='indicators'){
    const ids=(p.get('measures')??'').split(',')
    const limitation=p.get('limitation')
    if(ids.length>4 || new Set(ids).size!==ids.length ||
      !ids.every((id):id is SuggestedMetric=>measures.has(id as SuggestedMetric)) ||
      (ids.includes('policy_rate') && country!=='USA') ||
      (limitation!==null&&limitation!=='broad'&&limitation!=='income') ||
      (limitation==='income'&&(ids.length!==1||ids[0]!=='cpi_inflation')))return invalid
    plan={topic,country,metrics:ids,broad:limitation==='broad',...(limitation==='income'?{missingIncome:true}:{}),...dates}
  }else if(topic==='recovery'){
    const base=p.get('base')??'',growth=p.get('growth'),prices=p.get('prices')
    if(!from||!validYear(base)||base>=from||(growth!=='0'&&growth!=='1')||(prices!=='0'&&prices!=='1'))return invalid
    plan={topic,country,base,growth:growth==='1',prices:prices==='1',period:{from,...(through?{through}:{})}}
  }else{
    const subject=p.get('subject') as Subject,window=p.get('window'),month=p.get('month')
    const japan=country==='JPN'&&japanTaxes.has(subject)
    if((!japan&&!annual.has(subject))||(!from&&through)||
      (window!=='annual'&&window!=='latest'&&window!=='month'&&window!=='cumulative')||
      ((window==='month'||window==='cumulative')&&!japan)||
      (month!==null&&(!/^(?:[1-9]|1[0-2])$/.test(month)||window==='annual'||window==='latest')))return invalid
    plan={topic,country,subject,window,...(month?{month:+month}:{}),...dates}
  }
  return {status:'valid',plan,href:guideHref(plan)}
}
