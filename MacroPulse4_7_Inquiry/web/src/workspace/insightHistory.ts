import { insightSnapshot, insightSummary, type InsightSnapshot } from './insights.ts'

export type InsightArchive={
  snapshot:InsightSnapshot
  // Freeze both original readings. Later translations must not rewrite history.
  summary:[string,string]
}

function bound(s:InsightSnapshot) {
  const first=s.start-(s.finding==='factors'?1:0)
  return s.start<=s.end&&s.start>=1800&&s.end<=2200&&s.end-s.start<100&&
    s.years.every(y=>y>=s.start&&y<=s.end)&&Object.keys(s.facts).every(key=>
      /^[upeygc]\.\d{4}$/.test(key)&&+key.slice(2)>=first&&+key.slice(2)<=s.end)
}

export function archiveInsights(data:unknown):InsightArchive|undefined {
  const snapshot=insightSnapshot(data)
  if(!snapshot||!bound(snapshot))return
  return {snapshot:structuredClone(snapshot),summary:[insightSummary(snapshot,true),insightSummary(snapshot,false)]}
}

export function readLaborArchive(input:unknown,country:string,year:number,batch?:string):InsightArchive|null {
  if(!input||typeof input!=='object'||!('summary' in input)||!('snapshot' in input)||!batch)return null
  const snapshot=insightSnapshot({insights:input.snapshot,country,year,batch_id:batch})
  const {summary}=input
  if(!snapshot||!bound(snapshot)||snapshot.start!==year-1||!Array.isArray(summary)||
    summary.length!==2||!summary.every(v=>typeof v==='string'&&v.length<=2048))return null
  return {snapshot,summary:[summary[0],summary[1]]}
}

// Include rule and source versions for archiving. Exclude presentation and
// collection times. Economic notifications use compareInsights, never this key.
export function insightVersion(archive?:InsightArchive) {
  if(!archive)return null
  const s=archive.snapshot
  return [s.definition,s.rules,s.source,s.issue,Object.keys(s.facts).sort().map(k=>[k,s.facts[k]])]
}

export function compareInsights(original:InsightArchive,current:InsightArchive) {
  const a=original.snapshot,b=current.snapshot
  const comparable=a.country===b.country&&a.start===b.start&&a.finding===b.finding&&a.definition===b.definition
  const changes={revised:[] as string[],added:[] as string[],missing:[] as string[]}
  if(comparable)for(const key of [...new Set([...Object.keys(a.facts),...Object.keys(b.facts)])].sort()){
    if(!Object.hasOwn(a.facts,key))changes.added.push(key)
    else if(!Object.hasOwn(b.facts,key))changes.missing.push(key)
    else if(a.facts[key]!==b.facts[key])changes.revised.push(key)
  }
  const economics=changes.revised.length+changes.added.length>0
  const ruleChange=a.rules!==b.rules
  const textChange=original.summary.some((s,i)=>s!==current.summary[i])
  // Pick one headline, retaining all simultaneous changes for the evidence list.
  const priority=[
    ['definition',!comparable],
    ['missing',changes.missing.length>0],
    ['revision',changes.revised.length>0],
    ['new',changes.added.length>0],
    ['rules',ruleChange],
    ['coverage',a.issue!==b.issue],
    ['wording',textChange],
  ] as const
  const kind=priority.find(([,applies])=>applies)?.[0]??'same'
  return {...changes,kind,economics,ruleChange} as const
}
