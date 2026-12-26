import { dailyTarget, fields, editionOutcomes, type EditionOutcome, type Field, type Issue } from './dailyModel.ts'

export const dailySections=['关联与猜想','政策观察','全部资料','跟踪','来源与覆盖'] as const
export type DailySection=typeof dailySections[number]
export type DailyFilters=Partial<Record<Field,string>>
export type DailyRef={edition:string,kind:'entry'|'idea',id:string}
type ReturnView={section:DailySection, text:string, filters:DailyFilters, expanded:string, rowTop?:number, series?:'closed'|'open',outcome?:EditionOutcome,
  policyWindow?:string,policyBank?:string,policyTopic?:string}

const key='macropulse.daily.return.v1'
let inMemory=''

export function rememberDailyView(ref:DailyRef, view:ReturnView){
  inMemory=JSON.stringify({ref,view})
  try{sessionStorage.setItem(key,inMemory)}catch{/* The current tab can still return through the SPA. */}
}

export function readDailyView(params:URLSearchParams, issue:Issue):ReturnView|undefined{
  const {entry,idea}=dailyTarget(params,issue)
  if(!entry&&!idea)return
  try{
    let value=inMemory
    if(!value)value=sessionStorage.getItem(key)??''
    if(!value)return
    const {ref,view}=JSON.parse(value)
    if(ref?.edition!==issue.edition || ref?.kind!==(entry?'entry':'idea') ||
      ref?.id!==(entry?.id??idea?.id) || !dailySections.includes(view?.section))return
    const filters:DailyFilters={}
    for(const field of Object.keys(fields) as Field[]){
      const candidate=view.filters?.[field]
      if(typeof candidate==='string' && candidate && issue.entries.some(row=>row[field]===candidate))
        filters[field]=candidate
    }
    const policy=entry&&view.section==='政策观察'
    if(policy&&!issue.policy)return
    return {
      section:idea?'关联与猜想':view.section,
      text:typeof view.text==='string'?view.text:'',
      filters,
      ...(entry && view.section==='全部资料' && typeof view.outcome==='string' && Object.hasOwn(editionOutcomes,view.outcome)?{outcome:view.outcome}:{}),
      ...(entry && view.section==='全部资料' && (view.series==='open'||view.series==='closed')?{series:view.series}:{}),
      ...(policy&&issue.policy?.windows.some(w=>w.fx===view.policyWindow)?{policyWindow:view.policyWindow}:{}),
      ...(policy&&issue.policy?.decisions.some(d=>d.id===view.policyBank)?{policyBank:view.policyBank}:{}),
      ...(policy&&(view.policyTopic==='all'||issue.policy?.topics?.some(t=>t.id===view.policyTopic))?{policyTopic:view.policyTopic}:{}),
      rowTop:entry && (view.section==='全部资料'||policy) && Number.isFinite(view.rowTop) && view.rowTop>=0 ? view.rowTop : undefined,
      expanded:issue.links.filter(row=>row.id===view.expanded).length===1?view.expanded:'',
    }
  }catch{/* Ignore malformed or unavailable session state. */}
}
