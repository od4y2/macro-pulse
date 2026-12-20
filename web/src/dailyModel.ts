export type RecordItem = {
  id:string, source:string, org:string, region:string, topic:string, day:string,
  title:string, fact:string, why:string, caveat:string, next:string, urls:string[],
  metric:string, values:Record<string,number>, trend:number[], metrics:[string,string][],
  first:string, badge:string, stale:boolean, warning?:string, provisional?:boolean,
  version?:string, prior_version?:string, published?:string, start?:string, period?:string, effective?:string,
}
export type Idea = {
  origin?:string[], as_of?:string, through?:string, test?:{day?:string,limit?:number}, revised?:boolean,
  id:string, title:string, state:string, relation:string, evidence:string[],
  hypothesis:string, alternative:string, support:string, weaken:string, next:string, update:string,
}
export type Issue = {
  cutoff?:string, rule_version?:number, timelines?:DailyTimeline[],
  edition:string, stamp:string, made:string, status:string, baseline:boolean, lead:string,
  entries:RecordItem[], major:string[], signals:string[], links:Idea[],
  sources:{key:string, name:string, status:string, count:number, detail:string}[],
  tracking:{title:string, state:string, detail:string}[], history:{label:string,file:string}[],
  latest:string, failed:boolean, new_count:number, revised_count:number,
}
export const fields = {region:'地区',topic:'主题',org:'来源',day:'日期'} as const
export type Field = keyof typeof fields
export function filterEntries(entries:RecordItem[], query:string, selection:Partial<Record<Field,string>>, translate:(value:string)=>string=s=>s) {
  const q=query.trim().toLowerCase()
  return entries.filter(e=>Object.entries(selection).every(([k,v])=>!v || e[k as Field]===v) &&
    (!q || [e.title,e.fact,e.why,e.caveat,e.next,e.org,e.topic,e.region,e.day,e.metric,
      e.source,e.badge,e.warning,e.published,...e.metrics.flat()].flatMap(v=>v?[v,translate(v)]:[]).join(' ').toLowerCase().includes(q)))
}
export function readEdition() {
  const params = new URLSearchParams(location.search)
  return params.get('daily')==='1' ? params.get('edition') || '' : null
}
export const pinnedKey = 'macropulse.daily.pins.v1'
export type Pin = {key:string,title:string,edition:string}
export function readPins():Pin[] {
  try {
    const saved=JSON.parse(localStorage.getItem(pinnedKey) ?? '[]')
    if(Array.isArray(saved)) return saved.filter(p=>p && ['key','title','edition'].every(k=>typeof p[k]==='string'))
  } catch { /* local storage is optional */ }
  return []
}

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
