export type RecordItem = {
  id:string, source:string, org:string, region:string, topic:string, day:string,
  title:string, fact:string, why:string, caveat:string, next:string, urls:string[],
  metric:string, values:Record<string,number>, trend:number[], metrics:[string,string][],
  first:string, badge:string, stale:boolean, warning?:string, provisional?:boolean,
  version?:string, prior_version?:string, published?:string, start?:string, period?:string, effective?:string,
  annual_context?:DailyAnnualContext,
}
export type DailyAnnualContext = {
  edition:string,record:string,version:string,period:string,country:'USA',annual_end:number,
}
export type Idea = {
  origin?:string[], as_of?:string, through?:string, test?:{day?:string,limit?:number}, revised?:boolean,
  id:string, title:string, state:string, relation:string, evidence:string[],
  hypothesis:string, alternative:string, support:string, weaken:string, next:string, update:string,
}
export type PolicyWindow = {
  title:string,start:string,end:string,fx:string,ust:string,bp:number,median:number,up:number,down:number,
  peers:{EUR:number,JPY:number,GBP:number},roles:Record<string,string>,ideas:string[],
  eur_per_gbp:number|null,
  supplement:Record<string,number|null>|null,
}
export type PolicyTopic = {
  id:string,label:string,title:string,idea?:string,policies:string[],observations:string[],
  figures:[string,string][],summary?:string,
}
export type PolicyView = {
  topics:PolicyTopic[],
  decisions:{id:string,status:string,ideas:string[]}[], changes:string[], upcoming:string[],
  windows:PolicyWindow[], gaps:string[], uncovered:string[],
}
type EventRow=[source:string,id:string,version:string,revised:boolean,fact?:string]
type Reading={edition:string,incomplete:boolean,changes:EventRow[]}
export type Issue = {
  readings?:Reading[]
  before?:Record<string,[string,string][]>

  policy?:PolicyView|null,
  cutoff?:string, rule_version?:number, timelines?:DailyTimeline[],
  edition:string, stamp:string, made:string, status:string, baseline:boolean, lead:string,
  entries:RecordItem[], major:string[], signals:string[], links:Idea[],
  sources:{key:string, name:string, status:string, count:number, detail:string}[],
  tracking:{title:string, state:string, detail:string}[], history:{label:string,file:string}[],
  latest:string, failed:boolean, new_count:number, revised_count:number,
  audit?:DailyAudit|null,
}

// Both directions use the same edition-local matches. An unrelated observation
// cannot acquire a policy link just by sharing its date or country.
export function policyTarget(view:PolicyView|null|undefined, record:string, ideas:string[]){
  if(!view)return
  const decision=view.decisions.find(d=>d.id===record&&d.status!=='待核对') ??
    view.decisions.find(d=>d.ideas.some(id=>ideas.includes(id)))
  const window=view.windows.find(w=>w.fx===record||w.ust===record) ??
    view.windows.find(w=>w.ideas.some(id=>ideas.includes(id))) ??
    (decision&&view.windows.find(w=>Object.hasOwn(w.roles,decision.id)))
  const topics=view.topics?.filter(t=>t.observations.includes(record)||t.policies.includes(record)||
    (t.idea&&ideas.includes(t.idea))||(t.id==='usd-yields'&&window&&!decision))
  if(decision||window||topics?.length)return {decision:decision?.id,window:window?.fx,...(topics?.length?{topics}:{})}
}
type EditorialArm='recent'|'published_rule'|'quantitative'
type DailyAudit = {
  schema:number, edition:string, cutoff:string, original_rule:number,
  rows:{
    id:string,event:string,source:string,published:string|null,first_seen:string|null,version:string|null,
    version_first_seen:string|null,outcome:string|null,selection:'major'|'signal'|'unselected',
    archived_reason:string|null,exclusions:string[],
    axes:{novelty:string|null,magnitude:string[],relevance:number,reliability:string,divergence:string[],research:string|null},
  }[],
  source_exclusions:{source:string,reason:string,count:number}[]|null,
  screen_exclusions:Record<string,number>,
  comparison:{
    limit:number,comparable_count:number,eligible:number,sources:string[],
    arms:Record<EditorialArm,string[]>,available_counts:Record<EditorialArm,number>,review_omission:string|null,
  },
  history:{edition:string,date:string,status:'independent'|'same_day'|'repeated_evidence'|'unverified'}[],
  independent_days:number,holdout_edition:string|null,
}
export const fields = {region:'地区',topic:'主题',org:'来源',day:'日期'} as const
export type Field = keyof typeof fields
export const editionOutcomes = {
  new: ['新增','New'], revised:['修订','Revised'], repeated:['再次收录','Reissued'],
  retained:['沿用存档','Retained'], provisional:['初值','Provisional'],
  pending:['待核对','Unverified'], other:['基线与补全','Baseline & additions'],
} as const
export type EditionOutcome=keyof typeof editionOutcomes
const badgeOutcomes=new Map<string,EditionOutcome>([
  ['新增','new'],['修订','revised'],['留档','repeated'],
  ['基线','other'],['补全','other'],['补收','other'],
])

function editionOutcome(entry:RecordItem,normal:Set<string>):EditionOutcome {
  if(entry.warning||!normal.has(entry.source))return 'pending'
  if(entry.stale)return 'retained'
  const outcome=badgeOutcomes.get(entry.badge)
  // New and revised readings still count when the provider flags them as provisional.
  if(entry.provisional&&outcome!=='new'&&outcome!=='revised')return 'provisional'
  return outcome??'pending'
}

export function editionGroups(d:Issue) {
  const normal=new Set(d.sources.map(s=>s.key))
  const missing=d.sources.filter(s=>s.status!=='正常')
  // A second success row cannot certify a source with conflicting coverage.
  for(const source of missing)normal.delete(source.key)
  const buckets:Record<EditionOutcome,RecordItem[]>={new:[],revised:[],repeated:[],retained:[],provisional:[],pending:[],other:[]}
  const fresh=new Set<string>()
  for(const e of d.entries) {
    if(!e.stale&&!e.warning)fresh.add(e.source)
    buckets[editionOutcome(e,normal)].push(e)
  }
  // A rolling feed may drop older observations even after a successful read.
  const complete=!d.failed&&!d.baseline&&normal.size>0&&!missing.length&&!buckets.pending.length&&
    d.sources.every(s=>s.count>0&&fresh.has(s.key))
  return {buckets,missing,complete}
}
export function requestedSofr(p:URLSearchParams){
  return p.getAll('daily').length===1&&p.get('daily')==='1'&&p.getAll('series').length===1&&p.get('series')==='SOFR'&&
    !p.has('record')&&!p.has('idea')&&p.getAll('edition').length<=1
}
export function filterEntries(entries:RecordItem[], query:string, selection:Partial<Record<Field,string>>, translate:(value:string)=>string=s=>s) {
  const terms=query.trim().toLowerCase().split(/\s+/).filter(Boolean)
  return entries.filter(e=>{
    if(!Object.entries(selection).every(([k,v])=>!v || e[k as Field]===v))return false
    if(!terms.length)return true
    const words=[e.title,e.fact,e.why,e.caveat,e.next,e.org,e.topic,e.region,e.day,e.metric,
      e.source,e.badge,e.warning,e.published,...e.metrics.flat()]
    const haystack=words.flatMap(v=>v?[v,translate(v)]:[]).join(' ').toLowerCase()
    return terms.every(term=>haystack.includes(term))
  })
}
export function readEdition() {
  const params = new URLSearchParams(location.search)
  return params.get('daily')==='1' ? params.get('edition') || '' : null
}
export const pinnedKey = 'macropulse.daily.pins.v1'
export type Pin = {key:string,title:string,edition:string}

export type DailyReview = {
  edition:string, through:string, cutoff:string, state:string, update:string, fingerprint:string,
  days:{id:string,day:string,tail:number,change:number}[], evidence:string[],
  gap?:'revision'|'source'|'expired'|'rule'|'evidence'|'conflict',
  archivedState:string,archivedUpdate:string,
}
export type DailyTimeline = Idea & {
  edition:string, editions:string[], origin:string[], test:{day?:string,limit?:number},
  reviews:DailyReview[], rule_version:number,
}

export function dailyTarget(params:URLSearchParams,issue:Issue){
  const entries=params.getAll('record'), ideas=params.getAll('idea')
  if(!entries.length&&!ideas.length)return {}
  if(entries.length+ideas.length!==1 || params.getAll('edition').length!==1 ||
    params.get('edition')!==issue.edition)return {error:'invalid'}
  if(entries.length){
    const found=issue.entries.filter(e=>e.id===entries[0])
    return found.length===1&&entries[0]?{entry:found[0]}:{error:'missing'}
  }
  const found=issue.links.filter(i=>i.id===ideas[0])
  return found.length===1&&ideas[0]?{idea:found[0]}:{error:'missing'}
}

export function dailyHref(edition:string,kind:'idea'|'entry',id:string){
  return '?'+new URLSearchParams({daily:'1',edition,[kind==='entry'?'record':'idea']:id})
}

// Work backwards so the original reporting edition wins over a later reissue.
export function sinceEvents(readings:Reading[],last:string){
  const at=readings.findIndex(r=>r.edition===last)
  const events=new Map<string,{edition:string,entry:EventRow}>()
  let partial=at<0
  for(const {edition,incomplete,changes} of readings){
    if(edition<last)break
    if(incomplete)partial=true
    for(const entry of changes){
      const key=JSON.stringify(entry.slice(0,3))
      if(edition===last)events.delete(key)
      else events.set(key,{edition,entry})
    }
    if(edition===last)break
  }
  const rows=[...events.values()]
  return {partial,rows,revised:rows.filter(r=>r.entry[3]).length}
}

export async function fetchIssue(edition:string,signal:AbortSignal){
  const response=await fetch('/api/daily?'+new URLSearchParams({edition}),{signal,cache:'no-store'})
  if(!response.ok)throw new Error('daily')
  const issue:Issue=await response.json()
  if(!issue.edition || !Array.isArray(issue.entries) || !Array.isArray(issue.links) || (edition && issue.edition!==edition))throw new Error('daily')
  return issue
}

// Share each requested edition across all candidate references in this read.
export async function fetchEditions(ids:string[],signal:AbortSignal){
  const editions=[...new Set(ids)]
  const found=new Map<string,Issue>()
  for(let start=0;start<editions.length&&!signal.aborted;start+=5){
    const batch=editions.slice(start,start+5).map(edition=>fetchIssue(edition,signal))
    for(const result of await Promise.allSettled(batch)){
      if(result.status==='fulfilled'&&!result.value.failed)found.set(result.value.edition,result.value)
    }
  }
  return found
}

export function uniqueRecord(issue:Issue|undefined,id:string){
  if(!issue||issue.failed)return
  const found=issue.entries.filter(e=>e.id===id)
  if(found.length===1&&typeof found[0].version==='string'&&found[0].version.trim())return found[0]
}

export function blindSample(d:Issue){
  const chosen=new Set([...d.major,...d.signals])
  const cutoff=d.cutoff?Date.parse(d.cutoff):NaN
  const reasons={stale:0,warning:0,retained:0,unconfirmed:0}
  const unknown:RecordItem[]=[]
  const pool:RecordItem[]=[]
  const seen=new Set<string>()
  for(const e of d.entries){
    if(seen.has(e.id))continue
    seen.add(e.id)
    if(!chosen.has(e.id)){
      if(e.stale)reasons.stale++
      else if(e.warning)reasons.warning++
      else if(e.badge==='留档'&&!d.baseline)reasons.retained++
      else reasons.unconfirmed++
    }
    // A date alone cannot order releases intraday. Never substitute the intake time.
    if(!e.published||!/(Z|[+-]\d\d:\d\d)$/.test(e.published)||!Number.isFinite(Date.parse(e.published))){
      unknown.push(e)
      continue
    }
    if(d.rule_version&&Date.parse(e.published)<=cutoff&&!e.stale&&!e.warning&&
      (d.baseline||e.badge!=='留档'))pool.push(e)
  }
  const rule=pool.filter(e=>chosen.has(e.id))
  const recent=pool.slice().sort((a,b)=>Date.parse(b.published!)-Date.parse(a.published!)||a.id.localeCompare(b.id,'en')).slice(0,rule.length)
  // Stable anonymous order. Shared picks receive one rating in both arms.
  function order(e:RecordItem){
    let hash=0
    for(const c of d.edition+e.id)hash=(Math.imul(31,hash)+c.charCodeAt(0))>>>0
    return hash
  }
  const sample=[...new Set([...rule,...recent])].sort((a,b)=>order(a)-order(b))
  return {rule,recent,sample,unknown,reasons,eligible:pool.length,selected:chosen.size,total:seen.size}
}

const readingLabels:Record<string,{label:string,zh:string,en:string}>={
  ust:{label:'十年期美国国债收益率',zh:'美国 10 年期国债收益率',en:'US 10-year Treasury yield'},
  sofr:{label:'有担保隔夜融资利率',zh:'美国有担保隔夜融资利率（SOFR）',en:'US secured overnight financing rate (SOFR)'},
  breadth:{label:'上涨占比',zh:'中国生产资料涨价占比',en:'China · Share of producer goods rising in price'},
  ppi:{label:'工业生产者出厂价格同比',zh:'工业出厂价格同比',en:'Factory-gate prices, year over year'},
  wages:{label:'平摊一次性支付 · 当年',zh:'欧元区协议工资增速（平摊一次性支付）',en:'Euro area wage agreements (smoothed one-offs)'},
  fx:{label:'美元兑样本货币变动中位数',zh:'美元兑样本货币变动中位数',en:'Median US dollar change against tracked currencies'},
  jobs:{label:'临时用工三个月变化',zh:'美国临时用工三个月变化',en:'US temporary employment, three-month change'},
}

export function archiveDate(entry:RecordItem){
  if(entry.period)return {date:entry.period,kind:'observation'}
  if(entry.published&&/^\d{4}-\d{2}-\d{2}(T|$)/.test(entry.published)&&Number.isFinite(Date.parse(entry.published))){
    return {date:entry.published.slice(0,10),kind:'publication'}
  }
  return {date:entry.day,kind:'record'}
}

// The archive labels carry the units. Never group records by title or infer a
// daily observation from a publication date, even when the two happen to match.
export function sofrSeries(matches:RecordItem[]){
  const amounts=new Map<RecordItem,string>()
  for(const e of matches){
    if(e.source!=='nyfed'||e.region!=='美国'||e.metric!=='sofr'||!e.org||
      e.provisional||e.warning||!e.period||!/^\d{4}-\d\d-\d\d$/.test(e.period)||
      e.id!=='nyfed:'+e.period||!Number.isFinite(e.values?.rate))continue
    const rate=e.metrics?.find(([key])=>key===readingLabels.sofr.label)?.[1]
    if(rate?.endsWith('%'))amounts.set(e,rate)
  }
  if(amounts.size<2)return
  const entries=[...amounts.keys()].sort((a,b)=>b.period!.localeCompare(a.period!))
  if(new Set(entries.map(e=>e.period)).size!==entries.length)return
  const latest=entries[0]
  const change=latest.metrics.find(([key])=>key==='利率变化')?.[1]
  return {entries,latest,amounts,change}
}

export function archiveCandidates(entries:RecordItem[]){
  return entries.filter(entry=>entry.id&&entry.org&&entry.day&&entry.urls?.length&&!entry.warning&&!entry.provisional)
    .sort((a,b)=>Number(!!a.stale)-Number(!!b.stale)||b.day.localeCompare(a.day))
}

// Preserve the archive's units. Prefer a mix of sources and regions.
export function recentArchiveReadings(entries:RecordItem[]){
  const readings=archiveCandidates(entries).flatMap(entry=>{
    const label=readingLabels[entry.metric]
    const quantity=label&&(entry.metrics??[]).find(([key,value])=>key===label.label&&value.trim())?.[1]
    return label&&quantity?[{entry,quantity,zh:label.zh,en:label.en}]:[]
  })
  const chosen:typeof readings=[]
  for(const reading of readings){
    if(chosen.every(prior=>prior.entry.org!==reading.entry.org&&prior.entry.region!==reading.entry.region)){
      chosen.push(reading)
      if(chosen.length===3)return chosen
    }
  }
  for(const reading of readings){
    if(chosen.every(prior=>prior.entry.org!==reading.entry.org)){
      chosen.push(reading)
      if(chosen.length===3)break
    }
  }
  return chosen
}
